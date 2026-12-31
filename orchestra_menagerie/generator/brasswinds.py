"""Double horn and tenor and bass trombones. Layouts below use millimetres."""
import math
import xml.etree.ElementTree as ET

from .mjcf import add, inertia, marker, plug, solid, wall
from .handslide import Handslide
from .rotary import mechanism
from .visuals import GOLD, RIM, straddle, surface

SILVER = ".82 .80 .73"


def metres(v):
    return tuple(x*.001 for x in v)


def pipe(body, label, path, radius, color=GOLD):
    for i,(a,b) in enumerate(zip(path,path[1:])):
        solid(body,label if not i else f"{label}_{i}","capsule",.001*radius,
              fromto=metres(a+b),mass=0,rgba=color+" 1")


def arc(x,y,r,start,end,n,z=0):
    return [(x+r*math.cos(a), y+r*math.sin(a),z)
            for a in (math.radians(start+(end-start)*i/n) for i in range(n+1))]


def ring(center, axis, distance, radius, count):
    """Orthonormal radial basis for an axis in the XY or YZ plane."""
    x,y,z = axis
    u = (-y,x,0) if z == 0 else (1,0,0)
    v = (0,0,1) if z == 0 else (0,z,-y)
    return [tuple(c+d*distance+radius*(a*math.cos(t)+b*math.sin(t))
                  for c,d,a,b in zip(center,axis,u,v))
            for t in (i*math.tau/count for i in range(count))]


def lip(body,name,row,radius,color):
    for i,(a,b) in enumerate(zip(row,row[1:]+row[:1])):
        key = name if i==0 and name=="mouthpiece" else f"{name}{i}"
        solid(body,key,"capsule",radius*.001,fromto=metres(a+b),mass=0,rgba=color+" 1")


def mouth(body,assets,p,center,axis):
    # Center of playing face. Axis points into the cup.
    marker(body,"mouthpiece",metres(center))
    outer,inner = p["mouth_outer_mm"]/2,p["mouth_inner_mm"]/2
    r = (outer+inner)/(1+math.cos(math.pi/32))
    if not outer > r > inner > 0:
        raise ValueError("Invalid rim diameters")
    rows = [ring(center,axis,s,a,32) for s,a in
            ((outer-r,r),(.7*outer,.86*outer),(1.9*outer,.4*outer))]
    lip(body,"mouthpiece",rows[0],outer-r,SILVER)
    # The cup is filled behind the space that the lips need.
    plug(assets,body,"cup_contact",[[metres(pt) for pt in row] for row in rows[1:]])
    return [("cup",rows,SILVER)]


def bell(body,assets,p,center,axis,profile,hand=False):
    """Segment the horn wall so a hand can enter the flared bell."""
    marker(body,"bell",metres(center))
    sections = profile+[(0,p["bell_mm"]/2-1.5)]
    rows = [ring(center,axis,s,r,48) for s,r in sections]
    lip(body,"rim",rows[-1],1.5,RIM)
    if hand:
        # Each annular sector is convexified individually. A single convex
        # hull over all sections would block access through the mouth.
        for j,((a,r),(b,t)) in enumerate(zip(sections,sections[1:])):
            edge = [ring(center,axis,s,w,24) for s,w in
                    ((a,r),(a,r+1.2),(b,t),(b,t+1.2))]
            for k in range(24):
                label = f"wall{j}_{k}"
                points = [x*.001 for row in edge for i in (k,(k+1)%24) for x in row[i]]
                add(assets,"mesh",name=label,vertex=points)
                add(body,"geom",name=label,type="mesh",mesh=label,contype=2,conaffinity=1,
                    group=3,rgba="0 0 0 0",mass=0)
    else:
        # The hand on the slide passes the bell, which is filled up to where a finger fits in.
        scale = straddle(12)
        for j,ends in enumerate(zip(sections,sections[1:])):
            inner,outer = [[[metres(pt) for pt in ring(center,axis,s,scale*r-t,12)] for s,r in ends]
                           for t in (2,0)]
            if ends[1][1] < 16:
                plug(assets,body,f"bell{j}",outer)
            else:
                wall(assets,body,f"bell{j}",inner,outer)
    return [("flare",rows,GOLD),("inside",rows[::-1],".58 .33 .08")]


def horn(body,assets,equality,p):
    c = math.sqrt(3)/2
    direction = (-.5,c)
    moving = 0.
    for i in range(4):
        spacing = i*p["rotor_pitch_mm"]
        center = (-70+c*spacing,21+.5*spacing,0)
        if i < 3:
            distance = i*p["spacing_mm"]
            pivot = (-73+c*distance,54+.5*distance,48)
            arm = direction
            # Pairs of tuning loops behind each valve.
            for j in range(2):
                length = (101,70,132)[i]-j*22
                path = [(center[0]+c*u+v*.5,center[1]+.5*u-c*v,10-20*j)
                        for u,v,_ in [(-12,0,0)]+arc(0,length,12,180,0,12)+[(12,0,0)]]
                pipe(body,f"loop{i}_{j}",path,p["bore_mm"]/2+.55)
        else:
            pivot,arm = (-59,101,-45),(-c,-.5)
        moving += mechanism(body,equality,p,i,metres(pivot),arm,i<3,metres(center))
    inertia(body,p["mass_g"]*.001-moving,(.055,-.060,-.012),(.36,.38,.17))
    pipe(body,"bridge",[(-82,49,48),(-28,80,48)],2.8,SILVER)
    for j,(x,y,z) in enumerate([(-82,49,48),(-28,80,48),(-59,101,-45)]):
        pipe(body,f"post{j}",[(x,y,z),(x+12,y-21,0)],2.5,SILVER)

    radius = p["wrap_mm"]/2-10
    path = arc(0,0,radius,0,332,68)
    pipe(body,"wrap",path+[(137,-47,0),(141,-35,0)],10)
    pipe(body,"branch",[(radius,0,0),(150,-40,-8),(158,-88,-18)],17)
    pipe(body,"return",[(center[0],center[1],0),(62,105,0)]+arc(0,0,124,55,-138,40)+
         arc(-70,-62,28,220,165,5)+[(-120,7,0),(-117,28,0),(-101,35,0),(-70,21,0)],7)
    pipe(body,"leadpipe",[(-232,-16,-22),(-114,79,-22),(-85,97,-22),(-50,111,-22),
                         (0,122,-22),(41,117,-22),(67,94,-22),(66,73,-22),(21,73,-16)],6)
    pipe(body,"tuning",[(21,73,-16)]+arc(65,47,31,150,-70,18)+
         arc(78,-34,29,75,-190,22)+[(36,5,0),(19,41,0),(-70,21,0)],6.6)
    pipe(body,"finger_hook",[(-65,129,5)]+arc(-46,140,12,210,-18,14,18),3.1,SILVER)
    marker(body,"hook",metres((-46,140,18)))
    shells = mouth(body,assets,p,(-250,-31,-22),(.8,.6,0))
    # The bell tilts away from the valve face.
    axis = (0,-math.sqrt(1-.21**2),-.21)
    shells += bell(body,assets,p,(158,-266,-56),axis,
                   [(-182,20),(-130,30),(-82,43),(-45,64),(-16,99)],hand=True)
    return shells


def trombone(body,assets,equality,p):
    s = Handslide(p)
    moving = mechanism(body,equality,p,0,metres((38,29,-53)),(-1,0),True,
                       metres((-45,0,-106)))
    if len(p["rotors_mm"]) == 2:
        moving += mechanism(body,equality,p,1,metres((38,57,-53)),(-1,0),True,
                            metres((-82,0,-106)))
        pipe(body,"second_post",[(38,57,-53),(38,57,-106)],3,SILVER)
        loop = [(-82,0,-106),(-82,24,-66)]
        loop += arc(-200,60,36,-90,-270,18,-66)
        loop += arc(-112,76,20,90,-90,10,-66)+[(-162,56,-66),(-82,0,-106)]
        pipe(body,"gb_attachment",loop,7.8)
    inertia(body,p["mass_g"]*.001-s.mass-moving,(.035,.064,-.084),(.62,.16,.14))
    cup = add(body,"body",name="mouthpiece_body")
    inertia(cup,p["mouth_mass_g"]*.001,(.022,0,0),(.06,.033,.033))
    shells = mouth(cup,assets,p,(0,0,0),(1,0,0))
    x = p["grip_mm"]-1000*s.handle
    length = p["tube_mm"]
    r = p["pitch_mm"]/2
    # Body-fixed rails remain inside the traveling sleeves. The contact
    # masks deliberately exclude contact between the nested tube pairs.
    for i,z in enumerate((0,-2*r)):
        pipe(body,f"receiver{i}",[(37 if i==0 else -45,0,z),(x-18,0,z)],9,SILVER)
        stock = x+length-p["stocking_mm"]
        pipe(body,f"inner{i}",[(x-19,0,z),(stock,0,z)],s.shaft*1000,SILVER)
        pipe(body,f"stocking{i}",[(stock,0,z),(x+length,0,z)],s.inner*1000,SILVER)
    pipe(body,"brace",[(65,0,0),(65,0,-2*r)],5.5,SILVER)
    marker(body,"support",metres((65,0,-r)))
    pipe(body,"trigger_post",[(38,29,-53),(38,29,-106),(38,0,-106)],3,SILVER)
    # Tuning bow behind the head. The bell is to the player's left.
    tip = x+length+r+13
    rear = tip-p["length_mm"]+9+66
    crook = arc(rear,66,66,-90,-270,24,-106)
    pipe(body,"tuning",[(-45,0,-106)]+crook+[(95,132,-106)],9)
    pipe(body,"stay",[(rear,0,-106),(rear,132,-106)],4,SILVER)
    pipe(body,"stay_front",[(38,0,-106),(38,132,-106)],4,SILVER)
    # Traditional closed wrap of the F attachment.
    path = [(-45,0,-106)]+arc(-89,60,44,0,90,8,-106)
    path += arc(-216,81,23,90,270,12,-128)+arc(-99,41,17,90,-90,10,-128)
    path += arc(-176,58,34,-90,-270,12,-96)+arc(-99,63,29,90,0,8,-92)
    pipe(body,"attachment",path+[(-70,20,-106),(-45,0,-106)],7.5)
    end = p["bell_x_mm"]
    shells += bell(body,assets,p,(end,132,-106),(1,0,0),
                   [(95-end,9),(-122,15),(-64,24),(-31,39),(-10,68)],hand=False)

    slide = add(body,"body",name="handslide",pos=metres((x,0,-r)))
    add(slide,"inertial",pos=(s.com,0,0),mass=s.mass,diaginertia=s.inertia)
    add(slide,"joint",name="slide",type="slide",axis=(1,0,0),limited="true",
        range=(0,s.travel),damping=s.damping,frictionloss=s.loss,
        solreffriction=".0005 1",solimpfriction=".99 .999 .001",
        solreflimit=".0005 1.5",solimplimit=".99 .999 .001")
    for i,z in enumerate((r,-r)):
        pipe(slide,f"outer{i}",[(0,0,z),(length,0,z)],s.outer*1000)
        pipe(slide,f"sleeve{i}",[(0,0,z),(60,0,z)],8.4,SILVER)
    grip = s.handle*1000
    pipe(slide,"handle",[(grip,0,-r),(grip,0,r)],5.5,SILVER)
    marker(slide,"grip",(s.handle,0,0))
    bow = [(u,0,v) for u,v,_ in arc(length,0,r,-90,90,24)]
    pipe(slide,"crook",bow,s.outer*1000)
    pipe(slide,"bumper",[(length+r,0,0),(length+r+7,0,0)],6,".12 .10 .08")
    marker(slide,"tip",metres((length+r+13,0,0)))
    return shells


def generate(root,body,p,decoration):
    assets = add(root,"asset")
    equality = add(root,"equality")
    build = horn if p["family"]=="rotary" else trombone
    shells = build(body,assets,equality,p)
    if decoration:
        for label,rows,color in shells:
            mesh,trim = surface(label,[[metres(pt) for pt in row] for row in rows],color,True)
            assets.append(ET.fromstring(mesh))
            geom = ET.fromstring(trim)
            geom.attrib.pop("class")
            geom.attrib.update(contype="0",conaffinity="0",density="0",group="2")
            body.append(geom)
