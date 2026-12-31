"""Levers that turn a seven-key woodwind into the full-key variant. Layout in mm."""
import math

from .._data import MODELS
from ..keywork import KEYWORK
from .mjcf import add, marker, solid

FACES = {"front": 1, "rear": -1}
AXES = {"+x": (1,0), "-x": (-1,0), "+y": (0,1), "-y": (0,-1)}
TOUCH, REACH, ROCKER = 6., 15., (11.,9.)


def catalog(name):
    """Catalog parameters, with the few that differ in the variant."""
    if name not in KEYWORK:
        raise ValueError(f"No full-key model for {name!r}")
    p = MODELS[name].copy()
    p.update((key,value) for key,value in KEYWORK[name].items() if key in p)
    return p


def arms(key):
    """Distance from the hinge to the touch and, signed, to the pad."""
    if key["stands"]=="closed":
        # A rocker lifts its pad on the far side of the hinge.
        return ROCKER[0],-ROCKER[1]
    x,y = AXES[key["hinge"]]
    assert not x, "Closing levers cross the tube"
    # The hinge clears the crown of the tube and the pad sits on the crown.
    hinge = max(10.,y*key["y_mm"]+REACH)
    return hinge-y*key["y_mm"],hinge


def travel(key):
    return math.atan(key["travel_mm"]/arms(key)[0])


def travels(name):
    """Upper limit of every key joint in rad, key0 first."""
    from .woodwinds import stroke
    p = catalog(name)
    return [stroke(name,p,i)[-1] for i in range(7)]+[travel(key) for key in KEYWORK[name]["keys"]]


def lever(body,p,i,key,radius,color,pearl):
    """One added key. Its touch is level with the finger keys when fully down.

    The arm and pad stand for a longer linkage. In a real instrument it passes under
    the neighboring keys. A pad that would stop the finger on its neighbor is only drawn.
    """
    side = FACES[key["face"]]
    ux,uy = AXES[key["hinge"]]
    reach,seat = arms(key)
    angle = travel(key)
    height = radius+2.1
    x,y = key["x_mm"],key["y_mm"]
    hinge = (x+ux*reach,y+uy*reach,side*height)
    # Local Y runs from the touch to the hinge and local Z away from the tube.
    ex = (uy*side,-ux*side,0)
    c,s = math.cos(angle),math.sin(angle)
    ey = (ux*c,uy*c,-side*s)
    rock = add(body,"body",name=f"lever{i}",pos=[v*.001 for v in hinge],xyaxes=(*ex,*ey))
    pad = .36*p["pad_mm"]
    hole = .76*pad
    depth = 3.3
    # Same sheet, pearl and pad densities as the finger keys.
    parts = (("pad",-seat,pad,1.25,2.5,.38,500), ("cap",-reach,TOUCH,depth,1.6,.28,2400))
    moving = moment = 0.
    for label,py,r,pz,t,metal,fill in parts:
        mass = math.pi*r**2*(metal*8600+(t-metal)*fill)*1e-9
        moving += mass
        moment += mass*(r**2/4+t*t/12+py*py+pz*pz)*1e-6
        geom = solid(rock,f"{label}{i}","cylinder",[r*.001,t*.0005],pos=(0,py*.001,pz*.001),
                     mass=mass,priority=1,rgba=(pearl if label=="cap" else color)+" 1")
        geom.attrib.update(solref=".001 1",solimp=".99 .999 .0001")
        if label=="pad" and key.get("pad")=="drawn":
            geom.attrib.update(contype="0",conaffinity="0")
    start,end = -max(reach,seat),max(0.,-seat)
    length,middle = end-start,(start+end)/2
    mass = length*2.4*2*8600e-9
    moving += mass
    moment += mass*((length**2+4)/12+middle**2+1.5**2)*1e-6
    solid(rock,f"arm{i}","box",(.0012,length*.0005,.001),pos=(0,middle*.001,.0015),mass=mass,rgba=color+" 1")
    marker(rock,f"button{i}",(0,-reach*.001,(depth+.8)*.001))
    marker(rock,f"seat{i}",(0,-seat*.001,0))
    # The load acts along the normal of the tube, at half stroke.
    half = angle/2
    effective = reach*math.cos(half)-(depth+.8)*math.sin(half)
    preload = p["preload_ratio"]*angle
    stiffness = .00000980665*key["force_gf"]*effective/(preload+half)
    add(rock,"joint",name=f"key{i}",type="hinge",axis=(1,0,0),range=(0,angle),limited="true",
        springref=-preload,stiffness=stiffness,damping=2*p["damping_ratio"]*math.sqrt(stiffness*moment),
        solreflimit=".0005 1.35",solimplimit=".99 .999 .001")
    # Seat of the pad where it closes, level or tilted with the released rocker.
    tilt = angle if seat<0 else 0.
    along = -seat*math.cos(tilt)
    at = (hinge[0]+ux*along,hinge[1]+uy*along,hinge[2]-side*-seat*math.sin(tilt))
    marker(body,f"hole{i}",[v*.001 for v in at])
    solid(body,f"chimney{i}","cylinder",(hole*.001,.0012),mass=0,rgba=color+" 1",
          pos=(at[0]*.001,at[1]*.001,(at[2]-side*1.4)*.001))
    ends = [hinge[k]-6*v for k,v in enumerate(ex)]+[hinge[k]+6*v for k,v in enumerate(ex)]
    solid(body,f"pin{i}","cylinder",.0015,fromto=[v*.001 for v in ends],mass=0,rgba=color+" 1")
    return moving
