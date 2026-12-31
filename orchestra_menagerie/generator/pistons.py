"""Trumpet and tuba. Dimensions and sources in docs/modeling/piston_valves.md."""
import math

from . import visuals
from .mjcf import add, inertia, marker, plug, solid, wall

# Gravitational acceleration projected onto the positive (press) axis, m/s².
GRAVITY = {"down": 9.81, "side": 0., "up": -9.81}
SILVER = ".82 .82 .8 1"


class Valve:
    def __init__(self, p):
        self.mass = p["piston_g"] / 1000
        self.stroke = p["travel_mm"] / 1000
        self.preload = p["preload_mm"] / 1000
        self.damping = p["damping_Ns_m"]
        wire = p["wire_mm"] / 1000
        diameter = p["coil_outer_mm"] / 1000 - wire
        turns = p["active_turns"]
        if not (0 < wire < diameter and 0 < turns <= p["turns"]):
            raise ValueError("Invalid spring wire, mean diameter or winding")
        self.rate = p["shear_GPa"] * 1e9 * wire**4 / (8 * diameter**3 * turns)
        self.solid = (p["turns"] + 1) * wire
        self.compressed = p["spring_free_mm"] / 1000 - self.stroke - self.preload
        if not all(math.isfinite(x) and x > 0 for x in vars(self).values()):
            raise ValueError("Valve parameters must be finite and positive")
        if self.compressed <= self.solid:
            raise ValueError("Estimated coil bind before the bottom stop")
        if self.hold(0) <= 0:
            raise ValueError("Insufficient preload to return against gravity")

    def hold(self, q, gravity=9.81):
        """Button force (N) at an interior position (m), excluding stops."""
        return self.rate * (q + self.preload) - self.mass * gravity

    def _oscillator(self):
        decay = self.damping / (2*self.mass)
        omega2 = self.rate/self.mass - decay**2
        if omega2 <= 0:
            raise ValueError("Release reference requires an underdamped spring")
        return decay, math.sqrt(omega2)

    def release(self, t, gravity=9.81):
        """Exact travel (m) from rest at full stroke, up to first stop contact."""
        eq = -self.hold(0, gravity) / self.rate
        decay, w = self._oscillator()
        return eq + (self.stroke-eq)*math.exp(-decay*t)*(
            math.cos(w*t) + decay/w*math.sin(w*t))

    def t90(self, gravity=9.81):
        """First 90% return time (s), bracketed before the free solution's first minimum."""
        _, w = self._oscillator()
        lo = 0.
        hi = math.pi / w
        for _ in range(45):
            t = .5*(lo+hi)
            if self.release(t, gravity) > .1*self.stroke:
                lo = t
            else:
                hi = t
        return hi


class Brass:
    def __init__(self, p):
        self.tuba = p["valves"] == 4
        self.buttons = [((1-i)*p["spacing_mm"]*.001,0,0) for i in range(p["valves"])]
        if self.tuba:
            self.buttons[3] = (p["fourth_x_mm"]*.001,p["fourth_y_mm"]*.001,0)
        for i, center in enumerate(self.buttons):
            for other in self.buttons[:i]:
                if math.dist(center,other) <= max(p["case_diameter_mm"],2*p["radius_mm"])*.001:
                    raise ValueError("Overlapping cases or buttons")
        self.mouth = tuple(p[f"mouth_{axis}_mm"]*.001 for axis in "xyz")
        # Fit both the outside of each vertex and the inside of each facet.
        outer = p["mouth_radius_mm"]*.001
        inner = p["mouth_inner_mm"]*.0005
        center = (outer+inner)/(1+math.cos(math.pi/32))
        self.bead = outer-center
        if self.bead <= 0:
            raise ValueError("Mouthpiece rim has no thickness")
        self.cup = [self._circle(depth,r) for depth,r in (
            (self.bead,center), (outer*.65,outer*.90), (outer*1.7,outer*.50))]
        self.lip = .004 if self.tuba else .00125
        self.opening = p["bell_mm"]*.0005-self.lip
        self.contacts = []
        x = p["bell_x_mm"]*.001
        if self.tuba:
            self.radius = p["bow_radius_mm"]*.001
            bottom = -p["bottom_mm"]*.001
            self.rim = (x,0,bottom+p["height_mm"]*.001-self.lip)
            self.start = (x,0,-.45)
            self._tuba(bottom+self.radius)
        else:
            self.radius = .007
            self.rim = (x,p["bell_y_mm"]*.001,p["bell_z_mm"]*.001)
            self.start = (-.092,*self.rim[1:])
            self._trumpet()
        for i,(x,y,_) in enumerate(self.buttons):
            self._loop(i,x,y)

    def _circle(self, depth, radius):
        x,y,z = self.mouth
        row = []
        for i in range(32):
            a = radius*math.cos(i*math.tau/32)
            b = radius*math.sin(i*math.tau/32)
            row.append((x+a,y-depth,z+b) if self.tuba else (x-depth,y+a,z+b))
        return row

    def _pipe(self, name, points, radius):
        for i,(a,b) in enumerate(zip(points,points[1:])):
            self.contacts.append((name if i==0 else f"{name}_{i}",a,b,radius))

    def _loop(self, i, x, y):
        """Tubing that valve i adds. It starts and ends inside the case."""
        if self.tuba:
            depth = (-.37,-.21,-.40,-.45)[i]
            offset = -.055-.012*i
            path = [(x,y,-.08),(x,offset,-.09),(x,offset,depth),(x-.012,offset,depth-.012),
                    (x-.024,offset,depth),(x-.024,offset,-.135),(x,y,-.13)]
        elif i < 2:
            side = 1 if i == 0 else -1
            tip = x+side*(.073,.024)[i]
            path = [(x,0,-.072),(tip,0,-.072),(tip+side*.011,0,-.083),(tip,0,-.094),(x,0,-.094)]
        else:
            return  # The third valve has a movable slide.
        self._pipe(f"loop{i}",path,.009 if self.tuba else .0065)

    def _tuba(self, base):
        # Two quarter bends joined by a short flat at the lowest contact.
        x = self.start[0]
        left, bend = -.135, .150
        right_end, left_end = x-bend, left+bend
        self._pipe("bottom_bow", [(right_end,0,base),(left_end,0,base)], self.radius)
        for side,center,label in ((1,right_end,"right"),(-1,left_end,"left")):
            arc = [(center+side*bend*math.sin(i*math.pi/16),0,
                    base+bend*(1-math.cos(i*math.pi/16))) for i in range(9)]
            self._pipe("bend_"+label,arc,self.radius)
        self._pipe("branch",[(x,0,base+bend),(x,0,.04)],self.radius)
        self._pipe("return",[(left,0,base+bend),(left,0,.080)],.038)
        arch = [(-.015-.12*math.cos(i*math.pi/16),0,.08+.12*math.sin(i*math.pi/16)) for i in range(17)]
        self._pipe("arch",arch+[(.105,0,-.40)],.03)
        self._pipe("inner",[(.105,0,-.40),(.095,0,-.49),(.06,0,-.545),(.01,0,-.565),
                            (-.05,0,-.55),(-.085,0,-.50),(-.085,0,.045),(-.06,0,.10),
                            (0,0,.115),(.060,0,.095),(.080,0,.045),(.080,0,-.10),(.034,0,-.10)],.019)
        # Leadpipe runs in front of the wide bell branch.
        mx,_,mz = self.mouth
        neck = self.cup[-1][0][1]
        self._pipe("leadpipe",[(self.buttons[0][0],0,mz),(.075,neck,mz),
                               (mx-.02,neck,mz),(mx,neck,mz)],.009)

    def _trumpet(self):
        _,by,bz = self.start
        mx,_,_ = self.cup[-1][0]
        _,my,mz = self.mouth
        self._pipe("branch",[self.start,(.130,by,bz),(.150,by,-.040),(.163,by,-.060),
                             (.159,by,-.084),(.140,by,-.101),(.120,by,-.105),
                             (self.buttons[0][0],by,-.105),(self.buttons[0][0],0,-.105)],self.radius)
        self._pipe("leadpipe",[(mx,my,mz),(-.172,my,mz),(-.189,my,-.041),(-.197,my,-.061),
                               (-.193,my,-.081),(-.175,my,-.095),
                               (self.buttons[2][0],my,-.095),(self.buttons[2][0],0,-.095)],.0065)


class Slide:
    """The outer part of the trumpet's third valve loop, pushed in. Dimensions in metres."""
    upper, lower = -.072, -.094  # height of the two legs
    near, far, crook = -.037, -.159, -.170  # along X, the case of the valve ends at -0.035
    outer, inner, end = .0065, .0060, -.134  # radii of the nested tubes, end of the inner ones
    wire, stem = .0015, .0285  # radius of the ring's wire, half the length of its stem

    def __init__(self, p):
        self.mass = p["slide_g"]*.001
        self.travel = p["slide_mm"]*.001
        self.ring = tuple(p[f"ring_{axis}_mm"]*.001 for axis in "xz")
        self.opening = p["ring_inner_mm"]*.0005
        if not all(map(math.isfinite, (*self.ring, self.opening))) or self.opening <= 0:
            raise ValueError("Expected finite ring coordinates and a positive inner width")
        # Equivalent box over the legs, crook, ring and stem.
        self.com, self.box = (-.100,0,-.080), (.135,.013,.035)
        if self.end > self.near-self.travel-.03:
            raise ValueError("The slide leaves its inner tubes")
        x, z = self.ring
        self.side = 1 if z > (self.upper+self.lower)/2 else -1
        self.leg = (self.upper if self.side > 0 else self.lower)+self.side*self.outer
        if self.side*(z-self.leg) < self.opening+.0005 or not self.far < x < self.near:
            raise ValueError("The ring would cut into the slide")


def third_slide(body, p):
    """The ring moves the slide away from the player, along the tubes of the loop."""
    s = Slide(p)
    gold = visuals.GOLD+" 1"
    for i,z in enumerate((s.upper,s.lower)):
        solid(body,f"loop2_{i}","cylinder",s.inner,fromto=(-.024,0,z,s.end,0,z),mass=0,rgba=SILVER)
    slide = add(body,"body",name="third_slide")
    inertia(slide,s.mass,s.com,s.box)
    add(slide,"joint",name="slide",type="slide",axis=(-1,0,0),limited="true",range=(0,s.travel),
        damping=p["slide_Ns_m"],frictionloss=p["slide_N"],
        solreffriction=".0005 1",solimpfriction=".99 .999 .001",
        solreflimit=".0005 1.5",solimplimit=".99 .999 .001")
    for i,z in enumerate((s.upper,s.lower)):
        solid(slide,f"slide_leg{i}","cylinder",s.outer,fromto=(s.near,0,z,s.far,0,z),mass=0,rgba=gold)
    bend = [(s.far,0,s.upper),(s.crook,0,(s.upper+s.lower)/2),(s.far,0,s.lower)]
    for i,(a,b) in enumerate(zip(bend,bend[1:])):
        solid(slide,f"slide_crook{i}","capsule",s.outer,fromto=a+b,mass=0,rgba=gold)
    # The ring stands on a stem along the nearer leg.
    x,z = s.ring
    middle = min(s.near-s.stem,max(x,s.far+s.stem))
    solid(slide,"ring_stem","box",(s.stem,.002,.002),pos=(middle,0,s.leg-s.side*.0015),mass=0,rgba=SILVER)
    radius = (s.opening+s.wire)/math.cos(math.pi/16)
    foot = z-s.side*radius
    if s.side*(foot-s.leg) > 0:
        solid(slide,"ring_post","capsule",s.wire,fromto=(x,0,s.leg,x,0,foot),mass=0,rgba=SILVER)
    hoop = [(x+radius*math.cos(i*math.pi/8),0,z+radius*math.sin(i*math.pi/8)) for i in range(17)]
    for i,(a,b) in enumerate(zip(hoop,hoop[1:])):
        solid(slide,f"ring{i}","capsule",s.wire,fromto=a+b,mass=0,rgba=SILVER)
    marker(slide,"ring",(x,0,z))


def saddle(body, layout):
    """Fixed support for the left thumb on the first valve's tubing, open to the top."""
    x = layout.buttons[0][0]+.025
    r = .012
    z = Slide.upper+Slide.outer+.001+r
    path = [(x-r,0,z+.010)]+[(x-r*math.cos(i*math.pi/8),0,z-r*math.sin(i*math.pi/8)) for i in range(9)]
    path.append((x+r,0,z+.010))
    for i,(a,b) in enumerate(zip(path,path[1:])):
        solid(body,f"saddle{i}","capsule",.0015,fromto=a+b,mass=0,rgba=SILVER)
    marker(body,"saddle",(x,0,z))


def remainder(body, mass, center, box, part):
    """Inertia of the fixed parts. With the slide in, the whole keeps the mass budget and balance."""
    fixed = mass-part.mass
    middle = [(mass*a-part.mass*b)/fixed for a,b in zip(center,part.com)]
    moments = []
    for i,j in ((0,0),(1,1),(2,2),(0,1),(0,2),(1,2)):
        moment = 0.
        for m,at,dims in ((mass,center,box),(-part.mass,part.com,part.box),(-fixed,middle,(0,0,0))):
            d = [a-b for a,b in zip(at,center)]
            if i == j:
                moment += m*(sum(v*v for v in d)+(sum(v*v for v in dims)-dims[i]**2)/12)
            moment -= m*d[i]*d[j]
        moments.append(moment)
    add(body,"inertial",pos=middle,mass=fixed,fullinertia=moments)


def bell_contact(asset, body, layout):
    """The bell is filled up to where a finger fits in. From there on it is a hollow wall."""
    stations = (0,.2,.4,.62,.78,.89,.955,1) if layout.tuba else (0,.25,.5,.7,.86,.95,1)
    hollow,count = (.4,16) if layout.tuba else (.7,12)
    scale = visuals.straddle(count)
    for i,ends in enumerate(zip(stations,stations[1:])):
        outer = [visuals.bell_ring(layout,u,count,scale) for u in ends]
        if ends[0] < hollow:
            plug(asset,body,f"bell{i}",outer)
        else:
            inner = [visuals.bell_ring(layout,u,count,scale,.002) for u in ends]
            wall(asset,body,f"bell{i}",inner,outer)


def pistons(asset, body, p, layout, rim):
    valve = Valve(p)
    case_r = p["case_diameter_mm"]*.0005
    length = p["case_length_mm"]*.001
    stem = p["stem_mm"]*.001
    thickness = .004
    # Leave 2 mm for the compressed pad between the button and case.
    top = -(thickness + valve.stroke + .002)
    end = -thickness-stem
    # The low brass return spring sits below the piston. The trumpet has a top spring.
    tuba = layout.tuba
    reserve = .006 + (valve.compressed if tuba else 0)
    h = end - (top-length+valve.stroke+reserve)
    if h <= 0 or end >= top:
        raise ValueError("Check valve stem engagement and piston length")
    if tuba:
        inertia(body, p["body_kg"], (0,0,-.12), (.40,.19,.68))
    else:
        remainder(body, p["body_kg"], (0,0,-.065), (.48,.08,.12), Slide(p))
    marker(body, "mouthpiece", layout.mouth)
    ring = layout.cup[0]
    for i,a in enumerate(ring):
        solid(body, "mouthpiece" if not i else f"mouthpiece{i}", "capsule", layout.bead,
              fromto=a+ring[(i+1)%len(ring)],mass=0,rgba=".82 .82 .8 1")
    for name,a,b,radius in layout.contacts:
        solid(body,name,"capsule",radius,fromto=a+b,mass=0,rgba=visuals.GOLD+" 1")
    bell_contact(asset,body,layout)
    # The cup is filled behind the space that the lips need.
    plug(asset,body,"cup_contact",layout.cup[1:])
    if not tuba:
        saddle(body,layout)
    # One open ring. A convex hull of the bell would also close its mouth.
    for i, a in enumerate(rim):
        solid(body, f"rim{i}", "capsule", layout.lip, fromto=a+rim[(i+1)%len(rim)],
              mass=0, rgba=visuals.RIM+" 1")
    for i,(x,y,z) in enumerate(layout.buttons):
        solid(body, f"case{i}", "cylinder", (case_r,length/2), pos=(x,y,top-length/2),
              rgba=".75 .50 .18 1")
        piston = add(body, "body", name=f"piston{i}", pos=(x,y,z))
        # Equivalent cylinder between the end of the stem and the lower reserve.
        r = .8*case_r
        transverse = valve.mass*(3*r*r+h*h)/12
        add(piston, "inertial", mass=valve.mass, pos=(0,0,end-h/2),
            diaginertia=(transverse,transverse,valve.mass*r*r/2))
        add(piston, "joint", name=f"valve{i}", type="slide", axis="0 0 -1", stiffness=valve.rate,
            springref=-valve.preload, damping=valve.damping, limited="true", range=(0,valve.stroke),
            solreflimit=".0005 1.5", solimplimit=".99 .999 .001")
        solid(piston, f"cap{i}", "cylinder", (p["radius_mm"]*.001,thickness/2),
              pos=(0,0,-thickness/2), priority=1, mass=0, rgba=".92 .86 .74 1")
        solid(piston, f"stem{i}", "cylinder", (.003,stem/2), pos=(0,0,end+stem/2),
              rgba=".75 .50 .18 1", mass=0)
        marker(piston, f"button{i}", (0,0,0))
    if not tuba:
        third_slide(body, p)
