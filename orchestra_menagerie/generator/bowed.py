"""Bowed strings and bows. Dimensions and sources in docs/modeling/bowed_strings.md."""
import math
from statistics import fmean, linear_regression

from .mjcf import add, inertia, marker, plug, shell, solid


# A longitudinal section through two bouts, waist and corners. Station and half width.
OUTLINE = ((.41,.01),(.42,.09),(.45,.16),(.50,.211),(.56,.238),(.61,.24),
           (.68,.226),(.74,.192),(.77,.193),(.78,.208),(.80,.171),(.83,.153),
           (.87,.148),(.91,.153),(.95,.17),(.97,.21),(.98,.192),(1.02,.227),
           (1.09,.271),(1.16,.294),(1.23,.3),(1.29,.29),(1.35,.256),
           (1.40,.195),(1.43,.118),(1.44,.01))
EDGE = .004  # radius of the drawn edge, relative to the scale


def lerp(a, b, t):
    return a + t*(b-a)


def slices(outline, tolerance):
    """Split an outline into runs that one convex shape covers, up to the tolerance."""
    def convex(run):
        return all(y >= lerp(a[1],b[1],(x-a[0])/(b[0]-a[0]))-tolerance
                   for i,a in enumerate(run) for j,b in enumerate(run[i+2:],i+2) for x,y in run[i+1:j])
    start, runs = 0, []
    while start < len(outline)-1:
        end = start+1
        while end < len(outline)-1 and convex(outline[start:end+2]):
            end += 1
        runs.append(outline[start:end+1])
        start = end
    return runs


class Layout:
    outline = OUTLINE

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

    def peg(self, i):
        return (-(.04+.037*i)*self.scale,0,self.neck_z)

    def gap(self, i, u):
        """Clearance in metres under string i at fraction u of the board."""
        p = self.p
        action = lerp(*p["action_mm"],i/3)
        return .001*(lerp(p["nut_gap_mm"],action,u) + 4*u*(1-u)*p["scoop_mm"])

    def section(self, u):
        """Six points on the top of the fingerboard, including the two edges."""
        p = self.p
        x = self.board*u
        row = []
        for i, ((_,yn,zn),(xb,yb,zb)) in enumerate(self.lines):
            z = lerp(zn,zb,x/xb)-self.strings[i].radius-self.gap(i,u)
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
STRING_COLOR = ".94 .78 .46 1"
DT = .00000625  # transverse-only comparison
STRING_STEP = {"violin": 1.e-6, "viola": 2.5e-6, "cello": 6.25e-6, "double_bass": 5.e-6}
TRAINING_DT = .001
INTERMEDIATE_DT = .0002
HAIR_HALF = .0004  # half the thickness of the ribbon, m
HAIR_ROUND = .0003  # radius of its edges, m
# Keep stations near quarter scale and bracket the middle of the bowing area.
INTERMEDIATE_GRID = tuple(GRID[j] for j in (0, 1, 4, 6, 8, 9, 10, 12, 14, 19, 24, 25, 28))


def transverse(nut, bridge):
    """Unit vectors across a string, toward the board and sideways."""
    direction = [b-a for a,b in zip(nut,bridge)]
    length = math.hypot(*direction)
    tx, ty, tz = (x/length for x in direction)
    xy = math.hypot(tx,ty)
    return {"down": (tx*tz/xy,ty*tz/xy,-xy), "side": (-ty/xy,tx/xy,0)}


def training_string(body, layout, i):
    """Two straight pieces on damped springs. See docs/training_strings.md.

    The stopped piece covers the fingerboard. It moves parallel to the board and a joint limit
    halts it at board height. The bowed piece spans the rest, up to the bridge. Both touch
    hands and bows only.
    """
    course, (nut, bridge) = layout.strings[i], layout.lines[i]
    split = layout.board/bridge[0]
    middle = [lerp(a,b,split) for a,b in zip(nut,bridge)]

    # The force that closes the gap hardly changes along the board, so one spring serves all
    # stops. Average over those a player needs before the next open string takes over.
    octave = [1-2**(-n/12) for n in range(1,13)]
    gaps = [layout.gap(i,u/split) for u in octave]
    interval = layout.strings[1].midi-layout.strings[0].midi
    travel = fmean(gaps[:interval])
    closing = fmean(course.stiffness(u)*gap for u,gap in zip(octave[:interval],gaps))
    slope, offset = linear_regression(octave, gaps)

    def above_board(point, u):
        return (*point[:2], point[2]-(offset+slope*u)+travel)

    for part, start, end, share, stiffness in (
            ("stopped", above_board(nut,0), above_board(middle,split), split, closing/travel),
            ("bowed", middle, bridge, 1-split, course.stiffness(.5*(split+1)))):
        name = f"string{i}_{part}"
        mass = share*course.mass
        # Raise the inertia until a step resolves the spring.
        inertia = max(mass, stiffness*(2*TRAINING_DT)**2)
        piece = add(body, "body", name=name, pos=start)
        for axis, vector in transverse(nut,bridge).items():
            stop = dict(range=(-1,travel), solreflimit=(3*TRAINING_DT,1),
                        solimplimit=(.95,.99,.0001)) if (part,axis) == ("stopped","down") else {}
            add(piece, "joint", name=f"{name}_{axis}", type="slide", axis=vector,
                stiffness=stiffness, damping=2*math.sqrt(stiffness*inertia),
                armature=inertia-mass, **stop)
        reach = [b-a for a,b in zip(start,end)]
        add(piece, "geom", name=f"{name}_look", type="capsule", size=course.radius, mass=mass,
            fromto=(0,0,0,*reach), contype=0, conaffinity=0, rgba=STRING_COLOR)
        # At this time step a hard stroke pushes the thin hair through a thin string. A thicker
        # surface with its crest in the same place stops it and clears the neighbouring strings.
        radius, crest = course.radius, (0,0,0)
        if part == "bowed":
            radius = .25*(layout.lines[1][1][1]-layout.lines[0][1][1])
            lean = bridge[1]/(.001*layout.p["crown_radii_mm"][1])
            crest = [(course.radius-radius)*n for n in (0,lean,math.sqrt(1-lean*lean))]
        add(piece, "geom", name=name, type="capsule", size=radius, mass=0, group=3, rgba="0 0 0 0",
            fromto=(*crest,*(a+b for a,b in zip(crest,reach))), contype=0, conaffinity=1,
            priority=4, friction=".35 .001 .0001", solref=(4*TRAINING_DT,1),
            solimp=".99 .999 .001")


def string(body, net, i, course, nut, bridge, longitudinal, intermediate=False):
    """A pinned string with bending, pre-tension and optional longitudinal strain."""
    label = f"string{i}"
    if net is None:
        solid(body, label, "capsule", course.radius, fromto=nut+bridge,
              mass=course.mass, priority=1, friction=".35 .001 .0001", rgba=STRING_COLOR)
        return

    grid = INTERMEDIATE_GRID if intermediate else GRID
    segments = len(grid)-1
    deformable, tendons = net
    direction = [b-a for a,b in zip(nut,bridge)]
    length = math.hypot(*direction)
    if abs(length - course.length) > 1e-9:
        raise ValueError("Speaking length differs from the tuning model")
    axes = transverse(nut, bridge)
    slides = dict(axes)
    if longitudinal:
        slides["along"] = [x/length for x in direction]
    nodes = []
    for j,u in enumerate(grid):
        pos = [a+u*b for a,b in zip(nut,direction)]
        key = f"{label}_{j}"
        point = add(body, "body", name=key, pos=[repr(x) for x in pos])
        if longitudinal:
            add(point, "site", name=key+"_point", size=.00001, group=4, rgba="0 0 0 0")
        nodes.append(key)
        # Endpoints carry half the nodal mass and are rigid to the instrument.
        interior = 0 < j < segments
        mass = .5*course.mass*(grid[min(segments,j+1)]-grid[max(0,j-1)])
        add(point, "inertial", pos=(0,0,0), mass=mass,
            diaginertia=(mass*course.radius**2*.4,)*3)
        if interior:
            for axis, vector in slides.items():
                extra = {}
                if intermediate:
                    # Diagonal of the straight string's stiffness matrix.
                    # Slow the fast modes without changing gravitational mass
                    # or static stiffness. The two stations under the hair
                    # need extra inertia to keep the bow above the thin E.
                    inv = (1/(u-grid[j-1]) + 1/(grid[j+1]-u))/length
                    k = inv*(course.rigidity if axis == "along" else course.tension)
                    factor = 2 if u >= .9 and axis != "along" else 1
                    extra["armature"] = max(0., factor*INTERMEDIATE_DT**2*k - mass)
                add(point, "joint", name=key+"_"+axis, type="slide",
                    axis=[repr(x) for x in vector], **extra)

    if longitudinal:
        # The stretched spatial spring already supplies the linear T/h
        # transverse restoring force. The slack range keeps it tension-only.
        for j in range(segments):
            h = length*(grid[j+1]-grid[j])
            free = h*(1-course.tension/course.rigidity)
            # A nonzero lower bound keeps viscous drag independent of spring
            # tension across MuJoCo versions. See the cable change in 4.2.
            span = add(tendons, "spatial", name=f"{label}_span_{j}",
                       stiffness=repr(course.rigidity/h), springlength=[1.e-12, repr(free)],
                       damping=.25*INTERMEDIATE_DT*course.rigidity/h if intermediate else .025,
                       width=.00001, rgba="0 0 0 0")
            for node in nodes[j:j+2]:
                add(span, "site", site=node+"_point")

    # Retain transverse difference damping for both models.
    for j in range(segments):
        h = length*(grid[j+1]-grid[j])
        for axis in axes:
            spring = add(tendons, "fixed", name=f"{label}_{axis}_{j}", springlength=0,
                         stiffness=0 if longitudinal else course.tension/h,
                         damping=.25*INTERMEDIATE_DT*course.tension/h if intermediate else .02)
            if j > 0:
                add(spring, "joint", joint=nodes[j]+"_"+axis, coef=-1)
            if j+1 < segments:
                add(spring, "joint", joint=nodes[j+1]+"_"+axis, coef=1)
    # Pinned ends. Each interior station penalizes the change of slope
    # across its adjoining spans. The core carries bending, the wrap adds mass.
    for j in range(1, segments):
        left = length*(grid[j]-grid[j-1])
        right = length*(grid[j+1]-grid[j])
        for axis in axes:
            bend = add(tendons, "fixed", name=f"{label}_bend_{axis}_{j}", springlength=0,
                       stiffness=2*course.bending/(left+right))
            for k,coef in ((j-1,1/left),(j,-1/left-1/right),(j+1,1/right)):
                if 0 < k < segments:
                    add(bend,"joint",joint=nodes[k]+"_"+axis,coef=coef)
    elements = [v for j in range(segments) for v in (j, j+1)]
    line = add(deformable, "flex", name=label, dim=1, radius=course.radius, rgba=STRING_COLOR,
               body=nodes, element=elements)
    add(line, "edge", damping=.01)
    # Resolve the contact over 2.5 steps on the reduced grid. A harder
    # contact made the hair bounce off between successive updates.
    tau, impedance = (2.5*INTERMEDIATE_DT, .994) if intermediate else (.0001, .9999)
    add(line, "contact", priority=4, contype=2, conaffinity=1, selfcollide="none",
        solref=(tau,1), solimp=(impedance,impedance,.00001), friction=(.35,.001,.0001))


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


def bowed(asset, body, net, p, layout, longitudinal, training=False, intermediate=False):
    L = layout.scale
    mid = layout.mid
    x = layout.x
    inertia(body, p["body_kg"], (x(.82),0,mid), (1.20*L,.48*L,layout.depth))
    for i, (course, ends) in enumerate(zip(layout.strings,layout.lines)):
        for end, pos in zip(("nut","bridge"), ends):
            marker(body, f"string{i}_{end}", pos)
        if training:
            training_string(body, layout, i)
        else:
            string(body, net, i, course, *ends, longitudinal, intermediate)
    fittings(asset,body,layout)
    shell(body, "neck", "capsule", layout.neck_r, fromto=layout.neck_start+layout.neck_end)
    solid(body, "heel", "capsule", layout.neck_r,
          fromto=layout.neck_end+(x(.47),0,mid), rgba=".57 .195 .052 1")
    marker(body, "thumb", (.22*L,0,layout.neck_z-layout.neck_r))
    # Convex slices of the drawn body, grown by the radius of its edges.
    edge = EDGE*L
    low, high = layout.top-layout.depth-edge, layout.top-.012*layout.length+edge
    around = ((edge,0),(-edge,0),(0,edge))
    for i,run in enumerate(slices(layout.outline,EDGE)):
        rows = [[(x(u)+dx,s*(b*L+dy),z) for dx,dy in around for s in (-1,1) for z in (low,high)]
                +[(x(u),0,layout.top+edge)] for u,b in run]
        plug(asset, body, f"body{i}", rows)
    w = layout.neck_r
    ebony = ".09 .073 .069 1"
    solid(body, "scroll", "capsule", 1.6*w, mass=0, rgba=".86 .49 .17 1",
          fromto=(-.215*L,0,layout.neck_z,-.19*L,0,layout.neck_z))
    for i in range(4):
        px,_,pz = layout.peg(i)
        solid(body, f"peg{i}", "capsule", .32*w, fromto=(px,0,pz,px,(-1)**i*3.6*w,pz), mass=0, rgba=ebony)
    tail, plate = x(1.425), layout.top-.012*layout.length
    solid(body, "tailpiece", "capsule", w, mass=0, rgba=ebony,
          fromto=(tail-.001*p["tailpiece_mm"]+w,0,plate+1.6*w,tail-w,0,plate+w))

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
    # Tilted, the ribbon plays on one edge. A thin string that sinks into a sharp box by more than
    # its own radius can leave through the narrow side, which knocks the bow along the string.
    # A smaller box with a margin has the same outside and round edges.
    core = [half-HAIR_ROUND for half in (p["hair_width_mm"]*.0005,(pivot-tip)/2,HAIR_HALF)]
    add(body, "geom", name="hair", type="box", size=core, margin=HAIR_ROUND,
        pos=(0,(tip+pivot)/2,hair_z), mass=0, priority=2,
        friction=".09 .0001 .0001", solref=".012 1", solimp=".8 .99 .001", rgba=".93 .88 .74 1")
    marker(body, "grip", (0,0,0))
    marker(body, "hair_start", (0,pivot,hair_z))
    marker(body, "hair_end", (0,tip,hair_z))
    marker(body, "stick_origin", (0,back,stick_z))
    marker(body, "balance", (0,pivot-balance,0))
