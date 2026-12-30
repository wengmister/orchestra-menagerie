"""Bowed strings and bows. Dimensions and sources in docs/modeling/bowed_strings.md."""
import math

from .mjcf import add, inertia, marker, shell, solid


def lerp(a, b, t):
    return a + t*(b-a)


class Layout:
    def __init__(self, p, strings):
        self.p = p
        self.scale = p["scale_mm"]*.001
        self.length = p["body_mm"]*.001
        self.board = p["board_mm"]*.001
        self.strings = strings
        self.lines = []
        for i in range(4):
            ends = []
            for span, r in zip(p["span_mm"], p["crown_radii_mm"]):
                y = (i-1.5)*span/3
                ends.append((y*.001, (math.sqrt(r*r-y*y)-r)*.001))
            (y0,z0), (y1,z1) = ends
            x1 = math.sqrt(self.scale**2 - (y1-y0)**2 - (z1-z0)**2)
            self.lines.append(((0,y0,z0),(x1,y1,z1)))

        # Extrapolate the straight centre chord, ignoring relief.
        def center(u):
            row = self.section(u)
            return .5*(row[2][2]+row[3][2])
        self.top = lerp(center(0), center(1), self.scale/self.board) - .001*p["projection_mm"]
        self.depth = self.length*.10
        self.mid = self.top - self.depth*.5
        self.neck_r = .00042*p["width_mm"][0]
        self.neck_z = self.section(.25)[0][2] - .001*p["edge_mm"] - .48*self.neck_r
        self.neck_start = (-.17*self.scale,0,self.neck_z)
        self.neck_end = (self.x(.47),0,self.neck_z)

    def x(self, station):
        # Preserve the two endpoints and bridge station of the procedural outline.
        return self.scale + (station-1)*self.length/1.03

    def section(self, u):
        """Six points on the top of the fingerboard, including the two edges."""
        p = self.p
        x = self.board*u
        row = []
        for i, ((_,yn,zn),(xb,yb,zb)) in enumerate(self.lines):
            action = lerp(*p["action_mm"],i/3)
            gap = lerp(p["nut_gap_mm"],action,u) + 4*u*(1-u)*p["scoop_mm"]
            z = lerp(zn,zb,x/xb)-self.strings[i].radius-gap*.001
            row.append((x, lerp(yn,yb,x/xb), z))
        width = .0005*lerp(*p["width_mm"],u)
        return self.edges(row,width)

    @staticmethod
    def edges(row, half_width):
        def extend(a,b,y):
            t = (y-a[1])/(b[1]-a[1])
            return (a[0],y,lerp(a[2],b[2],t))
        return [extend(*row[:2],-half_width), *row, extend(*row[-2:],half_width)]

    def anchor(self, bridge):
        row = []
        for (_,y,z),s in zip((ends[int(bridge)] for ends in self.lines),self.strings):
            row.append((self.scale if bridge else 0, y, z-s.radius))
        return self.edges(row,.0005*self.p["width_mm"][int(bridge)])


def string_grid():
    """Bound the relative point-load error where fingers and bows normally contact."""
    # Relative interpolation error scales as du/[u(1-u)]. Uniform log odds
    # give short spans at the ends. Keep quarter and half scale as exact nodes.
    half = [0.] + [1/(1+19*(3/19)**(j/8)) for j in range(8)]
    half.extend(1/(1+3**(j/5)) for j in range(5,-1,-1))
    return tuple(half+[1-u for u in reversed(half[:-1])])


GRID = string_grid()
SEGMENTS = len(GRID)-1
DT = .00000625


def string(body, net, i, course, nut, bridge):
    """A pinned stiff string discretized in two transverse directions."""
    label = f"string{i}"
    marker(body, label+"_nut", nut)
    marker(body, label+"_bridge", bridge)
    color = ".94 .78 .46 1"
    if net is None:
        solid(body, label, "capsule", course.radius, fromto=nut+bridge,
              mass=course.mass, priority=1, friction=".35 .001 .0001", rgba=color)
        return

    deformable, tendons = net
    direction = [b-a for a,b in zip(nut,bridge)]
    length = math.hypot(*direction)
    if abs(length - course.length) > 1e-9:
        raise ValueError("Speaking length differs from the tuning model")
    tx, ty, tz = (x/length for x in direction)
    xy = math.hypot(tx,ty)
    axes = {"down": (tx*tz/xy,ty*tz/xy,-xy), "side": (-ty/xy,tx/xy,0)}
    nodes = []
    for j,u in enumerate(GRID):
        pos = [a+u*b for a,b in zip(nut,direction)]
        key = f"{label}_{j}"
        point = add(body, "body", name=key, pos=pos)
        nodes.append(key)
        # Endpoints carry half the nodal mass and are rigid to the instrument.
        interior = 0 < j < SEGMENTS
        mass = .5*course.mass*(GRID[min(SEGMENTS,j+1)]-GRID[max(0,j-1)])
        add(point, "inertial", pos=(0,0,0), mass=mass,
            diaginertia=(mass*course.radius**2*.4,)*3)
        if interior:
            for axis, vector in axes.items():
                add(point, "joint", name=key+"_"+axis, type="slide", axis=vector)

    # Elastic energy per span is T |delta u|^2 / (2 h). Fixed tendons express
    # differences of slide coordinates. They have no actuator or setpoint.
    for j in range(SEGMENTS):
        h = length*(GRID[j+1]-GRID[j])
        for axis in axes:
            spring = add(tendons, "fixed", name=f"{label}_{axis}_{j}", springlength=0,
                         stiffness=course.tension/h, damping=.02)
            if j > 0:
                add(spring, "joint", joint=nodes[j]+"_"+axis, coef=-1)
            if j+1 < SEGMENTS:
                add(spring, "joint", joint=nodes[j+1]+"_"+axis, coef=1)
    # Pinned ends. Each interior station penalizes the change of slope
    # across its adjoining spans. The core carries bending, the wrap adds mass.
    for j in range(1, SEGMENTS):
        left = length*(GRID[j]-GRID[j-1])
        right = length*(GRID[j+1]-GRID[j])
        for axis in axes:
            bend = add(tendons, "fixed", name=f"{label}_bend_{axis}_{j}", springlength=0,
                       stiffness=2*course.bending/(left+right))
            for k,coef in ((j-1,1/left),(j,-1/left-1/right),(j+1,1/right)):
                if 0 < k < SEGMENTS:
                    add(bend,"joint",joint=nodes[k]+"_"+axis,coef=coef)
    elements = [v for j in range(SEGMENTS) for v in (j, j+1)]
    line = add(deformable, "flex", name=label, dim=1, radius=course.radius, rgba=color,
               body=nodes, element=elements)
    add(line, "edge", damping=.01)
    add(line, "contact", priority=4, contype=2, conaffinity=1, selfcollide="none",
        solref=(.0001,1), solimp=(.9999,.9999,.00001), friction=(.35,.001,.0001))


def fittings(asset, body, layout):
    """Piecewise convex solids let the flex strings stop on a scooped board."""
    p = layout.p

    def strip(name, rows, bases, color, board=False):
        # One convex cross-section avoids placing a collision seam under each string.
        bottom = [(x,y,base) for base,row in zip(bases,rows) for x,y,_ in (row[0],row[-1])]
        add(asset,"mesh",name=name,vertex=rows[0]+rows[1]+bottom)
        add(body,"geom",name=name,type="mesh",mesh=name,rgba=color,group=1 if board else 0,
            contype=4 if board else 2,conaffinity=3 if board else 1,
            solref=".002 1",solimp=".99 .999 .0001",mass=0)
    ebony = ".14 .095 .08 1"
    count = 6
    rows = [layout.section(k/count) for k in range(count+1)]
    for k,(row,other) in enumerate(zip(rows,rows[1:])):
        # Give each end a common underside across the whole board.
        bottoms = [min(v[2] for v in end)-p["edge_mm"]*.001 for end in (row,other)]
        strip(f"fingerboard{k}", (row,other), bottoms, ebony, True)
    for bridge in (False,True):
        row = layout.anchor(bridge)
        name = "bridge" if bridge else "nut"
        dx = .004 if bridge else -.005
        base = layout.top-.012*layout.length if bridge else layout.neck_z
        if bridge:
            for side,y in ((0,-1),(1,1)):
                width = p["feet_mm"]*.001
                solid(body,"foot"+str(side),"box",(.003,.15*width,.003),
                      pos=(layout.scale+.002,.35*width*y,base),rgba=".84 .59 .3 1")
        start = [(x-.001 if bridge else x,y,z) for x,y,z in row]
        end = [(x+dx,y,z) for x,y,z in start]
        strip(name,(start,end),(base,base),".84 .59 .3 1" if bridge else ebony)


def bowed(asset, body, net, p, layout):
    L = layout.scale
    mid = layout.mid
    x = layout.x
    inertia(body, p["body_kg"], (x(.82),0,mid), (1.20*L,.48*L,layout.depth))
    for i, (course, ends) in enumerate(zip(layout.strings,layout.lines)):
        string(body, net, i, course, *ends)
    fittings(asset,body,layout)
    shell(body, "neck", "capsule", layout.neck_r, fromto=layout.neck_start+layout.neck_end)
    solid(body, "heel", "capsule", layout.neck_r,
          fromto=layout.neck_end+(x(.47),0,mid), rgba=".57 .195 .052 1")
    marker(body, "thumb", (.22*L,0,layout.neck_z-layout.neck_r))
    for name, u, a, b in (("upper",.61,.20,.238), ("waist",.89,.20,.144), ("lower",1.2,.24,.30)):
        shell(body, name, "ellipsoid", (a*layout.length/1.03,b*L,layout.depth*.5), pos=(x(u),0,mid))

    if p["support"] == "shoulder":
        for name, sign, y in (("chinrest",1,-.13*L), ("shoulder_rest",-1,0)):
            center = (x(1.26),y,mid+sign*(layout.depth*.5+.006))
            solid(body, name, "ellipsoid", (.105*L,.115*L,.010), pos=center,
                  friction=".8 .004 .0001", rgba=".14 .105 .09 1")
            marker(body, name, (center[0],y,center[2]+sign*.010))
    else:
        end = x(1.44) + p["endpin_mm"]/1000
        solid(body, "endpin", "capsule", .006, fromto=(x(1.41),0,mid,end-.006,0,mid),
              friction=".9 .005 .0001", rgba=".25 .26 .28 1")
        marker(body, "endpin_tip", (end,0,mid))
        marker(body, "chest", (x(.61),0,mid-layout.depth*.5))
        for sign, side in ((-1,"negative"),(1,"positive")):
            marker(body, "knee_"+side, (x(1.2),sign*.30*L,mid))


def bow(root, body, p):
    """A rigid bow. The frog end of the hair is the pivot of its swing weight."""
    ferrule, frog_half = p["ferrule_mm"]*.001, p["frog_mm"]*.0005
    radius = p["stick_mm"]*.0005
    pivot = -frog_half
    tip = pivot-p["hair_mm"]*.001
    head = tip-p["head_mm"]*.001  # The head reaches beyond the hair.
    back = head+p["length_mm"]*.001
    stick_z = .008
    top = stick_z+radius
    hair_z = stick_z-radius-p["gap_mm"]*.001
    mass = p["mass_g"]*.001
    balance = p["balance_mm"]*.001
    # Swing weight is measured in the plane of the stick and hair.
    transverse = p["pivot_inertia_g_m2"]*.001-mass*(balance**2+hair_z**2)
    axial = p["gap_mm"]*.001/3
    add(body, "inertial", pos=(0,pivot-balance,0), mass=mass,
        diaginertia=(transverse,mass*axial**2,transverse))
    surface = dict(priority=3, friction="1.25 .005 .001", condim=6, mass=0,
                   solref=".004 1", solimp=".97 .997 .0008")

    def block(name, half_width, ends, heights, rgba):
        (y0,y1), (z0,z1) = ends, heights
        center = (0,(y0+y1)/2,(z0+z1)/2)
        place = dict(pos=center) if max(map(abs,center)) > 1e-12 else {}
        add(body, "geom", name=name, type="box", size=(half_width,(y1-y0)/2,(z1-z0)/2),
            **place, rgba=rgba, **surface)

    block("frog", ferrule/2+.0005, (pivot,frog_half), (hair_z+.002,top), ".15 .12 .10 1")
    block("ferrule", ferrule/2-.0005, (pivot,pivot+.008), (hair_z-.0005,hair_z+.0055), ".76 .76 .74 1")
    slope = .45*(tip-head)  # The nose reaches past the end of the stick.
    add(body, "geom", name="stick", type="capsule", size=radius,
        fromto=(0,head+slope+radius,stick_z,0,back-radius,stick_z), rgba=".5 .21 .08 1", **surface)
    if head < tip:
        # A wedge, wide at the plate that holds the hair and narrow at the stick.
        plate, neck = ferrule/2-.0015, .6*radius
        profile = ((tip,hair_z,plate), (head,hair_z,plate),
                   (head+slope,stick_z,neck), (tip-.25*(tip-head),stick_z,neck))
        add(add(root, "asset"), "mesh", name="tip",
            vertex=[(side*half,y,z) for y,z,half in profile for side in (-1,1)])
        add(body, "geom", name="tip", type="mesh", mesh="tip", rgba=".5 .21 .08 1", **surface)
    else:
        block("tip", ferrule/2-.0015, (head,tip+.006), (hair_z,stick_z), ".65 .36 .14 1")
    add(body, "geom", name="hair", type="box", size=(p["hair_width_mm"]*.0005,(pivot-tip)/2,.0004),
        pos=(0,(tip+pivot)/2,hair_z), mass=0, priority=2,
        friction=".09 .0001 .0001", solref=".012 1", solimp=".8 .99 .001", rgba=".93 .88 .74 1")
    marker(body, "grip", (0,0,0))
    marker(body, "hair_start", (0,pivot,hair_z))
    marker(body, "hair_end", (0,tip,hair_z))
    marker(body, "stick_origin", (0,back,stick_z))
    marker(body, "balance", (0,pivot-balance,0))
