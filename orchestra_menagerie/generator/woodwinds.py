"""Passive woodwind key stacks and swept hollow profiles. Layout dimensions in mm."""
import math
import xml.etree.ElementTree as ET

from ..keywork import KEYWORK
from .keywork import lever
from .mjcf import add, marker, shell, solid
from .visuals import EBONY, GOLD, RIM, surface

SILVER = ".78 .81 .82"
PEARL = ".98 .94 .83"
CANE = ".87 .62 .31"
MAPLE = ".41 .108 .038"
FLUTES = {"flute", "piccolo"}
OBOES = {"oboe", "cor_anglais"}
BASSOONS = {"bassoon", "contrabassoon"}
BASSES = {"bass_clarinet", "contrabass_clarinet"}
# Neck and bell of the instruments that fold front to back. Straight runs in mm
# and (radius, degrees) bends, both leading away from the stock. The last run is
# the beak or the flare. Shapes follow the photographs cited in docs/modeling/woodwinds.md.
NECKS = {
    "saxophone": (14, (65,82), 30, 82),
    "bass_clarinet": (8, (28,150), 33, (27,-110), 92),
    "contrabass_clarinet": (25, (47.5,180), 400, (45,-120), 115),
}
BELLS = {
    "saxophone": ((59,165), 201),
    "bass_clarinet": ((32,180), 45, (80,-35), 70),
    "contrabass_clarinet": ((50,180), 340, (200,-30), 105),
}
# Bassoon bocals in the same notation. The last run is the reed.
BOCALS = {
    "bassoon": (18, (30,67), (126,64), 76.4, (60,-5), 65),
    "contrabassoon": (18, (28,72), (141,75), 14.3, (150,-22), 75),
}
# Planes of the neck and the bell, in degrees about the stock from +Y to +Z. The
# neck reaches back past the thumb and the bell opens in front of the fingers,
# on the saxophone to the player's left of them. The cor anglais only bends at the
# neck. Other models stay in the XY plane.
PLANES = {"saxophone": (90,60), "bass_clarinet": (90,90), "contrabass_clarinet": (90,90),
          "cor_anglais": (90,90)}


def si(values):
    return tuple(v*.001 for v in values)


def along(a, b, fraction):
    return tuple(x+(y-x)*fraction for x,y in zip(a,b))


def distance(points):
    return sum(math.dist(a,b) for a,b in zip(points,points[1:]))


def turn(x, y, r, forward, side):
    """Twelve chords between parallel runs. Exclude the start point."""
    return [(x+forward*r*math.sin(t), y+side*r*(1-math.cos(t)))
            for t in (math.pi*i/12 for i in range(1,13))]


def trace(moves, heading):
    """Follow runs and bends from the origin. Exclude the start point."""
    x = y = 0.
    points = []
    for move in moves:
        radius,bend = move if isinstance(move,tuple) else (0,0)
        n = math.ceil(abs(bend)/15) or 1
        half = math.radians(bend/n/2)
        step = 2*radius*math.sin(abs(half)) if radius else move
        for _ in range(n):
            heading += half
            x,y = x+step*math.cos(heading), y+step*math.sin(heading)
            heading += half
            points.append((x,y))
    return points


def plane(name,station):
    """Angle of the plane that holds this part of the tube."""
    neck,bell = PLANES.get(name,(0,0))
    return neck if station[1]<0 or station[0]<0 else bell


def turned(angle,point):
    """Rotate a point of the flat layout about the stock."""
    x,y,z = point
    c,s = [round(f(math.radians(angle)),15) for f in (math.cos,math.sin)]
    return x, y*c-z*s, y*s+z*c


def route(name,p):
    """Inlet, stock length and outlet. The straight stock begins at (0,0)."""
    length = p["tube_mm"]
    lead = {
        "clarinet": [(-89,0)], "eb_clarinet": [(-76,0)],
        "oboe": [(-65,0)], "cor_anglais": [(-119,-49),(-68,-27),(-25,-8)],
    }.get(name, []) + [(0,0)]
    moves = NECKS.get(name) or BOCALS.get(name)
    if moves:
        lead = trace(moves,math.pi)[::-1]+[(0,0)]
    available = length-distance(lead)
    # Set one free length by closing the unfolded path budget including bends.
    if name in BELLS:
        tail = trace(BELLS[name],0.)
        run = available-distance([(0,0)]+tail)
        tail = [(run+x,y) for x,y in tail]
    elif name == "bassoon":
        bow = turn(0,0,26,1,1)
        run = (available-distance([(0,0)]+bow)-450)/2
        tail = [(run+x,y) for x,y in bow] + [(-450,52)]
    elif name == "contrabassoon":
        # Four main runs, then a larger return bend to a down-facing bell.
        bends = distance([(0,0)]+turn(0,0,1,1,1))*(3*42+72)
        run = (available-bends-3*275-299)/4
        tail = (turn(run,0,42,1,1)+[(-275,84)]+turn(-275,84,42,-1,1)+
                [(run,168)]+turn(run,168,42,1,1)+[(-275,252)]+
                turn(-275,252,72,-1,1)+[(24,396)])
    else:
        flare = {"clarinet":111, "eb_clarinet":76, "cor_anglais":150,
                 "oboe":112, "piccolo":18, "flute":30}[name]
        run = available-flare
        tail = [(available,0)]
    return lead,run,tail


def outline(name,p):
    """Stations (x,y,inner radius,outer radius), all dimensions in mm."""
    lead,run,tail = route(name,p)
    r,entry,exit_r = p["stock_radius_mm"],p["bore_mm"]/2,p["bell_mm"]/2
    if run <= p["stations_mm"][-1]+p["pad_mm"]/2:
        raise ValueError("Key stack extends into the bell or bow")
    flute = name in FLUTES
    bassoon = name in BASSOONS
    sax = name == "saxophone"
    middle = {"piccolo":4, "flute":9.5, "oboe":8.5, "cor_anglais":9.05,
              "bassoon":12, "contrabassoon":11, "saxophone":25,
              "clarinet":8}.get(name,entry)
    head = []
    if not flute:
        # First segment is the reed or beak. Bore entries for double reeds
        # describe the joint, with a representative narrower staple upstream.
        double = bassoon or name in OBOES
        a,b = lead[:2]
        for t in (0,.18,.62):
            bore = entry*(.36+.5*t) if double else entry*(.42+.55*t)
            outer = bore+(1.4 if double else (1+min(1,t*2)*2.6))
            head.append((*along(a,b,t),bore,outer))
        for j,pt in enumerate(lead[1:-1]):
            bore = entry*(.76+.24*j/(len(lead)-1)) if double else entry
            # The outside of a saxophone neck widens steadily into the body.
            t = distance(lead[1:j+2])/distance(lead[1:]) if sax else 0
            head.append((*pt,bore,bore+1.2+(r-entry-1.2)*t))
    shaft = [(0,0,entry,r)]
    if flute:
        shaft.append((.24*run,0,middle,r))
    endwall = radius_at(name,p,run,run)-middle
    shaft.append((run,0,middle,middle+endwall))
    for i,point in enumerate(tail[:-1]):
        # Expansion on the return runs. Leave the last segment for the bell.
        t = distance([(run,0)]+tail[:i+1])/distance([(run,0)]+tail) if bassoon else 0
        bore = middle+(min(exit_r,29)-middle)*t
        if name in BASSES and i>=12:
            # The bell joint is half as wide again where the flare begins.
            bore *= 1+.5*distance(tail[11:i+1])/distance(tail[11:-1])
        outer = bore+(1.2 if name in BASSES else endwall)
        shaft.append((*point,bore,outer))
    last = shaft[-1]
    for t in (.32,.65,.85,1):
        if name=="cor_anglais":
            bore = { .32:17, .65:24, .85:20, 1:exit_r }[t]
        else:
            exponent = 1 if bassoon or flute else 2.8
            bore = last[2]+(exit_r-last[2])*t**exponent
        wall = {"flute":.6, "piccolo":4.5, "oboe":5, "cor_anglais":6,
                "clarinet":5, "eb_clarinet":4, "bassoon":6}.get(name,1.3)
        shaft.append((*along(last[:2],tail[-1],t),bore,bore+wall))
    return head+shaft,run


def radius_at(name,p,x,run):
    """Linear stock contour between the two main shaft stations."""
    r = p["stock_radius_mm"]
    outer = {"saxophone":26, "oboe":r+7, "cor_anglais":r+6.3,
             "bassoon":20, "contrabassoon":21, "clarinet":r+1}.get(name,r)
    return r+(outer-r)*x/run


def ring(pt,axis,radius,n=24,angle=0):
    # Start at the same side of the stock in every plane so that strips never twist.
    x,y = pt
    u,v = axis
    # A ring on the straight stock already lies in the YZ plane. Avoid
    # rotating it twice, which leaves platform-dependent residuals at zero.
    if angle and y == 0 and u == 1 and abs(v) < 1e-15:
        angle = v = 0
    return [turned(angle,(x-v*radius*math.cos(a), y+u*radius*math.cos(a),radius*math.sin(a)))
            for a in (math.tau*i/n-math.radians(angle) for i in range(n))]


def axis_between(a,b):
    x,y = b[0]-a[0], b[1]-a[1]
    d = math.hypot(x,y)
    return x/d,y/d


def trim(body,kind,size,color,**kwargs):
    add(body,"geom",type=kind,size=size,contype=0,conaffinity=0,group=2,
        mass=0,rgba=color+" 1",**kwargs)


def fitting(body,name,kind,size,color,**kwargs):
    """Fixed hardware that a hand can touch, in plain mode too."""
    solid(body,name,kind,size,mass=0,rgba=color+" 1",**kwargs)


def surface_mesh(asset,body,name,rows,color):
    text,geom = surface(name,[[si(pt) for pt in row] for row in rows],color,True)
    asset.append(ET.fromstring(text))
    element = ET.fromstring(geom)
    element.attrib.pop("class")
    element.attrib.update(contype="0",conaffinity="0",mass="0",group="2")
    body.append(element)


def material(name,station,index):
    """Outside color and nominal density in g/cm^3 for inertia weighting."""
    x,y = station[:2]
    if name in NECKS and index<3:
        return EBONY,1.1  # Hard rubber mouthpiece.
    if name=="saxophone":
        return GOLD,8.5
    if name in BASSOONS:
        if y<0 or x<0 and y<1 or name=="contrabassoon" and y>252:
            return SILVER,8.5
        return MAPLE,.65
    if name in BASSES and (x<0 or y) or name in OBOES and x<0 or name=="flute":
        return SILVER,8.5
    return EBONY,1.1


def tube(asset,body,name,points,decorated):
    """A hollow render mesh, solid stock proxies, open collidable final flare."""
    tangents = [axis_between(a,b) for a,b in zip(points,points[1:])]
    axes = [tangents[0]]+[axis_between((0,0),along(a,b,.5))
                         for a,b in zip(tangents,tangents[1:])]+[tangents[-1]]
    planes = [plane(name,pt) for pt in points]
    for label,i in (("bell",-1),("bore",-5)):
        marker(body,label,si(turned(planes[i],(*points[i][:2],0))))
    metal = GOLD if name=="saxophone" else SILVER
    for i,(a,b) in enumerate(zip(points,points[1:])):
        if i >= len(points)-5:
            # Wedges preserve access from the rim to the throat. A convex
            # contact mesh of the entire flare would block the bell.
            rows = [ring(c[:2],axes[j],radius,12,planes[j]) for j,c in ((i,a),(i+1,b))
                    for radius in c[2:]]
            for k in range(12):
                label = f"flare{i}_{k}"
                vertices = [si(row[j]) for row in rows for j in (k,(k+1)%12)]
                add(asset,"mesh",name=label,vertex=vertices)
                add(body,"geom",name=label,type="mesh",mesh=label,mass=0,
                    contype=2,conaffinity=1,group=3 if decorated else 0,
                    rgba="0 0 0 0" if decorated else metal+" 1")
        else:
            shell(body,f"stock{i}","cylinder",(a[3]+b[3])*.0005,
                  fromto=si(turned(planes[i],(*a[:2],0))+turned(planes[i+1],(*b[:2],0))),mass=0)
    outer,inner = [[ring(a[:2],axis,a[j],angle=angle) for a,axis,angle in zip(points,axes,planes)]
                   for j in (3,2)]
    row = outer[-1]
    for i,(a,b) in enumerate(zip(row,row[1:]+row[:1])):
        fitting(body,f"bell_ring{i}","capsule",min(.002,.00014*points[-1][3]),metal,fromto=si(a+b))
    if not decorated:
        return
    colors = [material(name,along(a,b,.5),i)[0] for i,(a,b) in enumerate(zip(points,points[1:]))]
    start = 0
    for i,color in enumerate(colors):
        if i==len(colors)-1 or color!=colors[i+1]:
            surface_mesh(asset,body,f"tube{i}",outer[start:i+2],color)
            start = i+1
    surface_mesh(asset,body,"inside",inner[::-1],".17 .10 .058")
    surface_mesh(asset,body,"rim",[outer[-1],inner[-1]],RIM if name=="saxophone" else metal)

def head(body,name,p,points,decorated):
    """Reed/staple, beak/ligature or transverse head with raised lip plate."""
    if name in FLUTES:
        r = p["stock_radius_mm"]
        small = name=="piccolo"
        metal = EBONY if small else SILVER
        length = 44 if small else 66
        solid(body,"head","cylinder",r*.001,fromto=si((-length,0,0,0,0,0)),rgba=metal+" 1")
        solid(body,"crown","cylinder",(r+1.4)*.001,
              fromto=si((-length-4,0,0,-length,0,0)),rgba=SILVER+" 1")
        xr,yr = (4.6,3.8) if small else (6.1,4.8)
        marker(body,"mouthpiece",si((0,0,r+2.5)))
        for j in range(16):
            def edge(k):
                t = math.tau*k/16
                return xr*math.cos(t),yr*math.sin(t),r+1.3
            solid(body,f"lip{j}","capsule",.0012,
                  fromto=si(edge(j)+edge(j+1)),rgba=SILVER+" 1")
        for j,sign in enumerate((-1,1)):
            fitting(body,f"lip_plate{j}","ellipsoid",si((xr*1.5,7,1.65)),metal,pos=si((sign*2*xr,0,r-.45)))
        if decorated:
            trim(body,"ellipsoid",si((xr,yr,.6)),".05 .04 .04",pos=si((0,0,r)))
        return
    a = points[0][:2]
    b = route(name,p)[0][1]
    u,v = axis_between(a,b)
    angle = plane(name,a)
    marker(body,"mouthpiece",si(turned(angle,(*a,0))))
    double = name in BASSOONS or name in OBOES
    width = {"oboe":7, "cor_anglais":8.7, "bassoon":15.5, "contrabassoon":19,
             "saxophone":15, "clarinet":12.5, "eb_clarinet":11}.get(name,21)
    for s in ((-1,1) if double else (-1,)):
        length = (.40 if double else .68)*math.dist(a,b)
        z = s*(.85 if double else .58*p["bore_mm"])
        pos = (a[0]+u*length/2,a[1]+v*length/2,z)
        orient = dict(euler=(0,0,math.atan2(v,u)))
        if name in PLANES:
            # A single reed lies on the lower lip, the side of the beak toward the bell.
            pos = (pos[0]-z*v,pos[1]+z*u,0)
            orient = dict(xyaxes=turned(angle,(u,v,0))+turned(angle,(0,0,1)))
        solid(body,"reed" if s==-1 else "reed_top","box",si((length/2,width/2,.53)),
              pos=si(turned(angle,pos)),**orient,rgba=CANE+" 1")
    for i in range(2):
        start = along(a,b,.45+.13*i)
        end = along(a,b,.5+.13*i)
        r = p["bore_mm"]*.5+(1.2 if double else 3.4)
        solid(body,f"binding{i}","cylinder",r*.001,
              fromto=si(turned(angle,(*start,0))+turned(angle,(*end,0))),
              rgba=(".47 .105 .087" if double else RIM)+" 1")


def stroke(name,p,i,radius=None):
    """Pad radius, arm, hole radius (mm) and angular travel (rad) of a key."""
    if radius is None:
        x = p["stations_mm"][i%6]-(9 if i==6 else 0)
        radius = radius_at(name,p,x,outline(name,p)[1])
    r = p["pad_mm"]*(.36 if i==6 and name not in FLUTES else .5)
    arm = max(r*1.42,radius*.86,8.5)
    hole = .76*r
    return r,arm,hole,math.atan(p["key_lift_mm"][i]/(arm+hole))


def key(body,name,p,i,x,radius,decorated):
    """Seven positive hinges. A rocker opens the rear vent on reed instruments."""
    rear = i==6
    vent = rear and name not in FLUTES
    metal_color = GOLD if name=="saxophone" else SILVER
    side = -1 if rear else 1
    lift = p["key_lift_mm"][i]
    r,arm,hole,angle = stroke(name,p,i,radius)
    height = radius+2.1
    center = (x-arm,0,-height) if vent else (x,side*arm,side*height)
    orient = dict(xyaxes=(0,-1,0,-1,0,0)) if vent else dict(
        euler=((math.pi if rear else 0)-angle,0,0))
    rock = add(body,"body",name=f"lever{i}",pos=si(center),**orient)
    # All moving inertia is inferred from explicit component masses. Compute
    # the same axial inertia here to parameterize equivalent viscous damping.
    z = 3.1+lift if vent else 2.5
    lever_end = arm if vent else -arm
    touch = min(r*.89,7.5)
    spans = ((lever_end,r,1.25,2.5,.47 if not vent else .38),
             (-arm,touch,z+.8,1.6,.28))
    moving = moment = 0.
    for j,(y,rad,depth,t,metal) in enumerate(spans):
        # Equivalent thickness of nickel silver sheet, remainder pad and pearl.
        mass = math.pi*rad**2*(metal*8600+(t-metal)*(2400 if j else 500))*1e-9
        moving += mass
        moment += mass*(rad**2/4+t*t/12+y*y+depth*depth)*1e-6
        part = solid(rock,("cap" if j else "pad")+str(i),"cylinder",si((rad,t/2)),
                     pos=si((0,y,depth)),mass=mass,priority=1,
                     rgba=(PEARL if j and name not in FLUTES else metal_color)+" 1")
        # Keep a guided fingertip from sinking through the 1.6 mm touch.
        part.attrib.update(solref=".001 1",solimp=".99 .999 .0001")
    # Slim stamped arm, offset rear touch and pad on opposite sides of the pin.
    length = arm*(2 if vent else 1)
    middle = 0 if vent else -arm/2
    thickness = 2.
    mass = length*2.4*thickness*8600e-9
    moving += mass
    moment += mass*((length**2+thickness**2)/12+middle**2+1.5**2)*1e-6
    solid(rock,f"arm{i}","box",si((1.2,length/2,1)),
          pos=si((0,middle,1.5)),mass=mass,rgba=metal_color+" 1")
    if decorated:
        if vent:
            trim(rock,"cylinder",si((1.6,(z-2)/2)),metal_color,pos=si((0,-arm,1+z/2)))
        elif name in ("clarinet","eb_clarinet","bassoon"):
            # Ring inlay on the solid proxy touch.
            trim(rock,"cylinder",si((touch*.74,.05)),EBONY,pos=si((0,-arm,z+1.6)))
        elif name in FLUTES:
            trim(rock,"cylinder",si((touch*.74,.09)),PEARL,pos=si((0,-arm,z+1.6)))
    marker(rock,f"button{i}",si((0,-arm,z+1.6)))
    marker(rock,f"seat{i}",si((0,lever_end,0)))
    # Load acts normal to the stock, through the cap center at mid-stroke.
    offset = angle*.5*(1 if vent else -1)
    effective = arm*math.cos(offset)+(z+1.6)*math.sin(offset)
    preload = p["preload_ratio"]*angle
    stiffness = .00000980665*p["key_force_gf"][i]*effective/(preload+angle/2)
    add(rock,"joint",name=f"key{i}",type="hinge",axis=(1,0,0),range=(0,angle),
        limited="true",springref=-preload,stiffness=stiffness,
        damping=2*p["damping_ratio"]*math.sqrt(stiffness*moment),
        solreflimit=".0005 1.35",solimplimit=".99 .999 .001")
    hx = x-2*arm if vent else x
    marker(body,f"hole{i}",si((hx,0,side*height)))
    solid(body,f"chimney{i}","cylinder",si((hole,1.45)),
          pos=si((hx,0,side*(height-1.45))),rgba=SILVER+" 1")
    if decorated:
        trim(body,"cylinder",si((.88*hole,.03)),EBONY,pos=si((hx,0,side*height)))
    for j,sign in enumerate((-1,1)):
        py = sign*3.8 if vent else center[1]
        px = center[0] if vent else x+sign*(r+1.1)
        fitting(body,f"post{i}_{j}","capsule",.0012,SILVER,
                fromto=si((px,py,center[2],px,.52*py,side*.65*radius)))
    a,b,c = center
    ends = (a,b-5,c,a,b+5,c) if vent else (a-r-1.5,b,c,a+r+1.5,b,c)
    fitting(body,f"pin{i}","cylinder",.0015,metal_color,fromto=si(ends))
    return moving


def hardware(body,name,p,points,run,levers=False):
    """Fixed ferrules, bridges, side touches and support points."""
    xs = p["stations_mm"]
    r = radius_at(name,p,xs[4],run)
    side = -1 if name in BASSOONS else 1
    marker(body,"grip",si((xs[4],side*r,0)))
    marker(body,"thumb",si((xs[4],0,-r-4)))
    solid(body,"thumb_rest","box",si((5,.7*r,1.9)),rgba=SILVER+" 1",
          pos=si((xs[4],0,-r-2.1)))
    if name in BASSES or name=="contrabassoon":
        tip = (run+244,0,0)
        solid(body,"peg","capsule",.0038,fromto=si((run,0,0,*tip)),rgba=SILVER+" 1")
        solid(body,"peg_foot","sphere",.009,pos=si(tip),rgba=EBONY+" 1")
        marker(body,"endpin_tip",si(tip))
    metal = GOLD if name=="saxophone" else SILVER
    for i,x in enumerate((6,.63*xs[0],(xs[2]+xs[3])/2,run-8)):
        rad = radius_at(name,p,x,run)
        fitting(body,f"ferrule{i}","cylinder",si((rad+1,2.8)),metal,pos=si((x,0,0)),euler=(0,math.pi/2,0))
    # Long hinge rods follow the stock taper. Auxiliary levers are fixed trim.
    for hand in (0,3):
        first,last = xs[hand],xs[hand+2]
        overhang = min((xs[3]-xs[2])*.3,23)
        for i,sign in enumerate((-1,1)):
            label = f"{hand//3}_{i}"
            start,end = first-overhang,last+overhang
            rods = []
            for j,x in enumerate((start,end)):
                rad = radius_at(name,p,x,run)
                rods.extend((x,sign*rad*.88,rad*.86))
                fitting(body,f"rod_foot{label}_{j}","capsule",.00135,metal,
                        fromto=si((*rods[-3:],x,sign*rad*.61,rad*.53)))
            fitting(body,f"rod{label}","cylinder",.0013,metal,fromto=si(rods))
            if levers:
                continue  # The full keywork replaces the fixed side levers.
            x = first+.33*(last-first) if sign>0 else last+overhang
            r = radius_at(name,p,x,run)
            fitting(body,f"side_key{label}","ellipsoid",si((.72*r,.28*r,.46*r)),metal,pos=si((x,sign*(r+2),2)))
            fitting(body,f"side_arm{label}","capsule",.00135,metal,fromto=si((x,sign*r,1,x,sign*.88*r,.86*r)))
    # Bell keys and bridge rods. The low stack is beyond the played touches.
    start = xs[-1]+p["pad_mm"]
    n = min(7,int((run-start)/max(p["pad_mm"]*1.55,15)))
    if n and not levers:
        rad = p["pad_mm"]*.5
        xys = [(a,radius_at(name,p,a,run)) for a in (start-rad,run-5)]
        fitting(body,"low_rod","capsule",.0015,metal,
                fromto=si(tuple(v for x,r in xys for v in (x,-.82*r,.88*r))))
        for k in range(n):
            x = start+k*(run-start)/n
            r = radius_at(name,p,x,run)
            fitting(body,f"low_pad{k}","cylinder",si((rad,2)),metal,pos=si((x,0,r+1)))
            fitting(body,f"low_pearl{k}","cylinder",si((rad*.66,.7)),PEARL,pos=si((x,0,r+3)))
            fitting(body,f"low_arm{k}","capsule",.0015,metal,fromto=si((x,-.82*r,.88*r,x,0,r+2)))
    if name in BASSES or name=="saxophone":
        # Lower key guard and a longitudinal reinforcing rib on the bow.
        r = radius_at(name,p,run,run)
        for i,sign in enumerate((-1,1)):
            a,b,c = (run-94,-.6*r,sign*r),(run-42,-.6*r,sign*1.6*r),(run-12,0,sign*r)
            for j,(u,v) in enumerate(((a,b),(b,c))):
                fitting(body,f"guard{i}_{j}","capsule",.0024,metal,fromto=si(u+v))
        first = [pt[:2] for pt in points].index((run,0))
        bow = [turned(plane(name,pt),(*pt[:2],pt[3])) for pt in points[first:first+12]]
        for i,(a,b) in enumerate(zip(bow,bow[1:])):
            fitting(body,f"rib{i}","capsule",.0024,metal,fromto=si(a+b))
    if name in BASSOONS or name in BASSES or name=="saxophone":
        # Bridge the adjacent stocks near the fold and continue keywork.
        offset = {"bassoon":52, "contrabassoon":84}.get(name) or 2*BELLS[name][0][0]
        x = run-58
        angle = plane(name,(x,offset))
        # On the bassoon it ends in the wall of the open long joint.
        reach = offset-20 if name=="bassoon" else offset
        fitting(body,"bridge","capsule",.003,metal,fromto=si((x,0,0)+turned(angle,(x,reach,0))))
        if name=="contrabass_clarinet":
            # The long neck run is braced to the stock as well.
            offset = 2*NECKS[name][1][0]
            fitting(body,"neck_brace","capsule",.003,metal,fromto=si((200,0,0)+turned(90,(200,-offset,0))))
        if name in BASSOONS:
            for branch in range(1,4 if name=="contrabassoon" else 2):
                y = branch*offset
                r = 23 if name=="bassoon" else 21+4*branch
                for i,x in enumerate((-152,run*.44,run-42)):
                    if name=="bassoon":
                        # The long joint is open from the bell on, so its collars have to be rings.
                        rim = [(x,y+(r-1)*math.cos(a),(r-1)*math.sin(a))
                               for a in (math.tau*k/12 for k in range(13))]
                        for k,(a,b) in enumerate(zip(rim,rim[1:])):
                            fitting(body,f"collar{branch}_{i}_{k}","capsule",.003,metal,fromto=si(a+b))
                        continue
                    fitting(body,f"collar{branch}_{i}","cylinder",si((r+2,3)),metal,
                            pos=si((x,y,0)),euler=(0,math.pi/2,0))
                fitting(body,f"long_rod{branch}","capsule",.0021,metal,
                        fromto=si((-130,y+r*.63,r,run-63,y+r*.63,r)))
                for k in range(6):
                    x = -116+k*run/5
                    fitting(body,f"long_arm{branch}_{k}","capsule",.0017,metal,fromto=si((x,y+r*.63,r,x,y,r)))
                    fitting(body,f"long_pad{branch}_{k}","cylinder",si((12,3)),metal,pos=si((x,y,r)))
            # Common foot links the wing and long joint over the U-tube.
            fitting(body,"boot","box",si((21,reach/2,18)),MAPLE,pos=si((run-25,reach/2,0)))
    elif name not in FLUTES and not levers:
        for i,sign in enumerate((-1,1)):
            r = radius_at(name,p,run,run)
            fitting(body,f"low_rod{i}","capsule",.0014,metal,fromto=si((xs[5],sign*r,.4*r,run,sign*r,.4*r)))
            for j,t in enumerate((.21,.56,.86)):
                x = xs[5]+t*(run-xs[5])
                fitting(body,f"low_key{i}_{j}","ellipsoid",si((7,3,7)),metal,pos=si((x,sign*r,.38*r)))


def stock_inertia(body,name,mass,points):
    """Distribute the fixed mass over tapered, annular tube segments."""
    sections = points
    if name in FLUTES:
        sections = [((-44 if name=="piccolo" else -66),*points[0][1:])]+points
    # Three-point Gauss integration is exact through degree five. Each slice
    # has radial second moment (r_outer^2 + r_inner^2) / 4 about a diameter.
    offset = math.sqrt(.6)/2
    pieces = []
    for i,(a,b) in enumerate(zip(sections,sections[1:])):
        angle = plane(name,along(a,b,.5))
        axis = turned(angle,(*axis_between(a,b),0))
        rho = material(name,along(a,b,.5),i)[1]
        length = math.dist(a[:2],b[:2])
        for t,w in ((.5-offset,5),(.5,8),(.5+offset,5)):
            x,y,r,R = along(a,b,t)
            weight = w*rho*(R*R-r*r)*length
            pieces.append((weight,turned(angle,(x,y,0)),axis,(R*R+r*r)/4))
    total = sum(piece[0] for piece in pieces)
    center = [sum(weight*pos[i] for weight,pos,_,_ in pieces)/total for i in range(3)]
    moments = [0.]*6
    for weight,pos,axis,s in pieces:
        dm = mass*weight/total*1e-6
        arm = [a-b for a,b in zip(pos,center)]
        for k,(i,j) in enumerate(((0,0),(1,1),(2,2),(0,1),(0,2),(1,2))):
            term = s*axis[i]*axis[j]-arm[i]*arm[j]
            if i==j:
                term += sum(a*a for a in arm)+s
            moments[k] += dm*term
    add(body,"inertial",pos=si(center),mass=mass,fullinertia=moments)


def generate(root,body,p,decoration,full_keys=False):
    name = body.get("name")
    levers = KEYWORK[name]["keys"] if full_keys else ()
    asset = add(root,"asset")
    points,run = outline(name,p)
    tube(asset,body,name,points,decoration)
    head(body,name,p,points,decoration)
    xs = p["stations_mm"]+[p["stations_mm"][0]-9]
    moving = sum(key(body,name,p,i,x,radius_at(name,p,x,run),decoration)
                 for i,x in enumerate(xs))
    moving += sum(lever(body,p,i,k,radius_at(name,p,k["x_mm"],run),SILVER,
                        SILVER if name in FLUTES else PEARL)
                  for i,k in enumerate(levers,7))
    hardware(body,name,p,points,run,bool(levers))
    stock_inertia(body,name,p["mass_g"]*.001-moving,points)
