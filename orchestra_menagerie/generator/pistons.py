"""Trumpet and tuba. Dimensions and sources in docs/modeling/piston_valves.md."""
import math

from . import visuals
from .mjcf import add, inertia, marker, solid

# Gravitational acceleration projected onto the positive (press) axis, m/s².
GRAVITY = {"down": 9.81, "side": 0., "up": -9.81}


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

    def _circle(self, depth, radius):
        x,y,z = self.mouth
        row = []
        for i in range(32):
            a = radius*math.cos(i*math.tau/32)
            b = radius*math.sin(i*math.tau/32)
            row.append((x+a,y+depth,z+b) if self.tuba else (x-depth,y+a,z+b))
        return row

    def _pipe(self, name, points, radius):
        for i,(a,b) in enumerate(zip(points,points[1:])):
            self.contacts.append((name if i==0 else f"{name}_{i}",a,b,radius))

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


def pistons(body, p, layout, rim):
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
    inertia(body, p["body_kg"], (0,0,-.12 if tuba else -.065),
            (.40,.19,.68) if tuba else (.48,.08,.12))
    marker(body, "mouthpiece", layout.mouth)
    ring = layout.cup[0]
    for i,a in enumerate(ring):
        solid(body, "mouthpiece" if not i else f"mouthpiece{i}", "capsule", layout.bead,
              fromto=a+ring[(i+1)%len(ring)],mass=0,rgba=".82 .82 .8 1")
    for name,a,b,radius in layout.contacts:
        solid(body,name,"capsule",radius,fromto=a+b,mass=0,rgba=visuals.GOLD+" 1")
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
