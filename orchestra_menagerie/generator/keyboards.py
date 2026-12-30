"""Passive harp pluck modes and coupled keyboard actions. See docs/modeling/keyboards.md."""
from dataclasses import dataclass
import math

from .mjcf import add, inertia, marker, solid


GOLD = ".85 .52 .15 1"
DARK = ".13 .115 .125 1"
MAHOGANY = ".33 .095 .055 1"
SPRUCE = ".84 .56 .29 1"
IVORY = ".97 .95 .88 1"
STEEL = ".68 .70 .74 1"
WOUND = ".82 .38 .16 1"
RED = ".70 .055 .045 1"
BLUE = ".085 .15 .55 1"
NATURALS = (0, 2, 4, 5, 7, 9, 11)
PLUCK_FRACTION = (1/3+2/5)/2  # From soundboard toward neck, Chadefaux et al. Fig. 7.
LIMIT = dict(limited="true", solreflimit=".002 1.25", solimplimit=".99 .999 .001")


def box(node, name, pos, dims, color, **kwargs):
    solid(node, name, "box", [v/2 for v in dims], pos=pos, mass=0, rgba=color, **kwargs)


def trim(node, name, shape, size, color, **kwargs):
    add(node, "geom", name=name, type=shape, size=size, rgba=color, mass=0,
        group=2, contype=0, conaffinity=0, **kwargs)


def plank(asset, node, name, end_a, end_b, color):
    """Convex hull between rectangular ends, each given by four corners."""
    add(asset, "mesh", name=name, vertex=end_a+end_b)
    solid(node, name, "mesh", 1, mesh=name, mass=0, rgba=color)


def pedals(parent, labels, origin, spacing, *, harp=False):
    """Spring-return foot levers, with no linkage to the modeled actions."""
    mass = .085
    for i, label in enumerate(labels):
        x, y, z = origin
        offset = (i-(len(labels)-1)/2)*spacing
        if harp:
            # Base faces +X. A right-handed player sits facing -X.
            axis, pos, arm, dims = (0,1,0), (x,y+offset,z), (.12,0,0), (.15,.033,.012)
        else:
            axis, pos, arm, dims = (1,0,0), (x+offset,y,z), (0,-.12,0), (.033,.15,.012)
        name = "pedal_"+label
        lever = add(parent, "body", name=name, pos=pos)
        center = tuple(a/2 for a in arm)
        inertia(lever, mass, center, dims)
        add(lever, "joint", name=name, type="hinge", axis=axis, range=(0,.18),
            stiffness=6, springref=-.04, damping=.075, **LIMIT)
        box(lever, name, center, dims, GOLD)
        marker(lever, name+"_touch", (arm[0],arm[1],.006))
    return mass*len(labels)


@dataclass(frozen=True)
class HarpCourse:
    midi: int
    length: float
    tension: float
    radius: float

    @property
    def hz(self):
        return 440*2**((self.midi-69)/12)

    @property
    def density(self):
        return self.tension/(2*self.length*self.hz)**2

    @property
    def stiffness(self):
        return self.tension/(self.length*PLUCK_FRACTION*(1-PLUCK_FRACTION))

    @property
    def mass(self):
        # Match static point compliance AND fundamental with one coordinate.
        return self.stiffness/(2*math.pi*self.hz)**2


def harp_courses(p):
    """Low C first. Scale the published flat references to natural positions."""
    refs = p["reference_midi"]

    def interpolate(key, m, power):
        values = p[key]
        for i, upper in enumerate(refs[1:]):
            if refs[i] <= m <= upper:
                frac = (m-refs[i])/(upper-refs[i])
                return values[i]*(values[i+1]/values[i])**frac
        end = 0 if m < refs[0] else -1
        return values[end]*2**(power*(m-refs[end])/12)

    split = p["bass_count"]
    result = []
    for i in range(p["strings"]):
        midi = p["first_midi"]+12*(i//7)+NATURALS[i%7]
        if i < split:
            u = i/(split-1)
            lo, hi = p["bass_N"]
            tension = lo+u*(hi-lo)
            lo, hi = p["bass_diameter_mm"]
            diameter = lo+u*(hi-lo)
            # Join to the extrapolated first gut string with a continuous scale.
            first_gut = p["first_midi"]+12*(split//7)+NATURALS[split%7]
            end = interpolate("reference_mm", first_gut-1, p["length_power"])*2**(-1/12)
            length = p["longest_mm"]+(end-p["longest_mm"])*i/split
        else:
            length = interpolate("reference_mm", midi-1, p["length_power"])*2**(-1/12)
            tension = interpolate("reference_N", midi-1, p["tension_power"])
            diameter = interpolate("diameter_mm", midi-1, -.5)
        result.append(HarpCourse(midi, .001*length, tension, .0005*diameter))
    return result


def harp(root, asset, body, p, decoration):
    width, height, board = [.001*p[k] for k in ("width_mm","height_mm","board_mm")]
    mass = pedals(body, ("D","C","B","E","F","G","A"), (.36,0,.071), .062, harp=True)
    box(body,"pedestal",(.198,0,.076),(.37,.49,.152),MAHOGANY)
    solid(body,"column","cylinder",.042, fromto=(.058,0,.144,.058,0,height-.048),
          rgba=MAHOGANY)
    solid(body,"crown","cylinder",(.058,.038),pos=(.058,0,height-.038),rgba=GOLD)
    if decoration:
        for i,z in enumerate((.17,.192,.217,height-.14,height-.12,height-.096)):
            trim(body,f"collar{i}","cylinder",(.049,.007),GOLD,pos=(.058,0,z))
        for i in range(12):
            a = 2*math.pi*i/12
            x, y = .043*math.cos(a)+.058, .043*math.sin(a)
            trim(body,f"flute{i}","capsule",.0026,GOLD,fromto=(x,y,.22,x,y,height-.14))

    def section(x,z,span,depth):
        return [(x+u*depth,y*span/2,z-u*depth*.65) for u in (0,1) for y in (-1,1)]

    base, peak = (.118,.155), (width-.103,height-.51)
    plank(asset,body,"soundbox",section(*base,board,.21),
          section(*peak,.112,.10),MAHOGANY)
    plank(asset,body,"soundboard",section(*base,board,-.009),
          section(*peak,.112,-.009),SPRUCE)
    if decoration:
        def on_board(u, side):
            return (base[0]+u*(peak[0]-base[0])-.01,
                    side*((1-u)*board+u*.112)/2, base[1]+u*(peak[1]-base[1])+.007)

        for i,side in enumerate((-.94,-.86,0,.86,.94)):
            trim(body,f"purfling{i}","capsule",.002,MAHOGANY if i%2 else GOLD,
                 fromto=on_board(.006,side)+on_board(.994,side))
        for i in range(47):
            u = .025+.975*i/46
            trim(body,f"eye{i}","sphere",.005,GOLD,pos=on_board(u,0))
        for i,sign in enumerate((-1,1)):
            trim(body,f"edge{i}","capsule",.004,GOLD,
                 fromto=(base[0]+.21,sign*board/2,base[1]-.1365,
                         peak[0]+.1,sign*.056,peak[1]-.065))
    tendon = add(root,"tendon")
    last = (.058,0,height-.08)
    courses = harp_courses(p)
    for i, course in enumerate(courses):
        u = .025+.975*i/(len(courses)-1)
        x = base[0]+(peak[0]-base[0])*u
        z = base[1]+(peak[1]-base[1])*u+.021
        nut = z+course.length
        name = f"string{course.midi}"
        marker(body,name+"_bridge",(x,0,z))
        marker(body,name+"_nut",(x,0,nut))
        # The outside of the neck rises above the line of tuning pins.
        top = (x,.05,nut+.022)
        solid(body,f"neck{i}","capsule",.044,fromto=last+top,rgba=MAHOGANY)
        if decoration:
            trim(body,f"bead{i}","capsule",.005,GOLD,
                 fromto=(last[0],last[1]+.042,last[2],x,.092,top[2]))
            trim(body,f"pin{i}","cylinder",.0055,GOLD,
                 fromto=(x,-.012,nut,x,.101,nut))
        last = top
        color = {0: RED, 5: BLUE}.get(course.midi%12, STEEL if i<p["bass_count"] else IVORY)
        point = add(body,"body",name=name,pos=(x,0,z+course.length*PLUCK_FRACTION))
        inertia(point,course.mass,(0,0,0),(2*course.radius,2*course.radius,.015))
        mass += course.mass
        add(point,"joint",name=f"pluck{course.midi}",type="slide",axis=(0,1,0),
            stiffness=course.stiffness,damping=2*p["loss_per_s"]*course.mass)
        contact = solid(point,name,"capsule",(course.radius,.008),priority=1,rgba=color)
        contact.set("solref",".0001 1")
        contact.set("solimp",".999 .9999 .00001")
        marker(point,name+"_touch",(0,0,0))
        line = add(tendon,"spatial",name=name,width=course.radius,rgba=color)
        for end in ("bridge","touch","nut"):
            add(line,"site",site=name+"_"+end)

    solid(body,"shoulder","capsule",.04,
          fromto=last+(peak[0]+.047,.05,peak[1]-.02),rgba=MAHOGANY)
    inertia(body,p["mass_g"]*.001-mass,(.32,0,.82),(width,board,height))


def piano_length(p, midi):
    """Composite scale in m, running from wound A0 to plain C8."""
    if midi < 42:
        return .001*p["longest_mm"]*(1560/p["longest_mm"])**((midi-21)/21)
    return 1.56*(p["shortest_mm"]/1560)**((midi-42)/66)


def unisons(midi):
    return 1 if midi < 29 else 2 if midi < 34 else 3


def strike_fraction(midi):
    return 1/8-max(0,midi-48)/60*(1/8-1/24)


def keyboard_action(body, equality, p, decoration):
    """A gravity-balanced action with separate reflected and material inertia."""
    grand = "longest_mm" in p
    notes = range(p["first_midi"],p["first_midi"]+p["keys"])
    naturals = sum(note%12 in NATURALS for note in notes)
    pitch = .001*p["key_pitch_mm"]
    black = .001*p["black_width_mm"]
    head = .001*p["head_mm"]
    front = .019
    pivot = .001*p["pivot_mm"]
    span = pitch*naturals
    mass, hammer_mass = p["key_g"]*.001, p["hammer_g"]*.001
    hammer_arm, hammer_height = .15, .015
    # The crown of the hammer rises by the full nominal blow distance.
    lift = math.asin((p["blow_mm"]*.001+hammer_height)/math.hypot(hammer_arm,hammer_height))
    lift -= math.atan2(hammer_height,hammer_arm)
    hammer_end = hammer_arm*math.cos(lift)-hammer_height*math.sin(lift)
    hammer_i = hammer_mass*(hammer_arm**2+.009**2)
    white_index = 0
    for i,midi in enumerate(notes):
        sharp = midi%12 not in NATURALS
        note = f"key{midi}"
        x = pitch*(white_index+.5*(not sharp))-span/2
        z = .012 if not sharp else .024
        start = head if sharp else 0
        arm = pivot-start-.001*p["touch_mm"]
        def depression(mm):
            return math.asin((mm*.001-z)/math.hypot(arm,z))+math.atan2(z,arm)

        angle = depression(p["dip_mm"])
        ratio = lift/angle
        # Choose the key CG to realize the downweight at the standard touch site.
        region = i*len(p["downweight_g"])//len(notes)
        balance = .001*p["downweight_g"][region]
        weigh = depression(p["weigh_mm"])
        moment_arm = arm*math.cos(weigh)+z*math.sin(weigh)
        reflected = hammer_mass*hammer_arm*ratio*math.cos(ratio*weigh)
        cg = (balance*moment_arm-reflected)/(mass*math.cos(weigh))
        key_i = .001*p["effective_g"]*arm**2-ratio**2*hammer_i-mass*cg**2
        if key_i <= 0:
            raise ValueError("Hammer inertia exceeds the reflected touch budget")
        key = add(body,"body",name=note,pos=(x,front+pivot,.728))
        add(key,"inertial",mass=mass,pos=(0,cg,0),diaginertia=(key_i, mass*.007**2, key_i))
        add(key,"joint",name=note,type="hinge",axis=(1,0,0),range=(0,angle),
            damping=p["drag_Ns_m"]*arm**2,**LIMIT)
        marker(key,note+"_touch",(0,-arm,z))
        if sharp:
            length = .001*p["black_mm"]
            box(key,note,(0,head+length/2-pivot,.006),(black,length,.036),DARK,priority=1)
            shaft = 0
        else:
            box(key,note,(0,head/2-pivot,0),(pitch-.001,head-.001,.024),IVORY,priority=1)
            # Cut only the sides adjacent to sharps. Keep a continuous level top.
            left = midi-1 in notes and (midi-1)%12 not in NATURALS
            right = midi+1 in notes and (midi+1)%12 not in NATURALS
            recess = black/2+.0005
            shaft = (left-right)*recess/2
            width = pitch-.001-(left+right)*recess
            box(key,note+"_tail",(shaft,head+.05-pivot,0),(width,.10,.024),IVORY)
            white_index += 1
        if decoration:
            trim(key,note+"_lever","box",(.0048,.155,.009),SPRUCE,pos=(shaft,.30-pivot,0))
            trim(key,note+"_pin","cylinder",(.0016,.015),GOLD,pos=(shaft,0,0))

        # Nominal impact points are uniformly spaced across the damper rail.
        x_hit = span*((i+.5)/len(notes)-.5)
        y_hit = .515
        z_hit = .858 if grand and midi<42 else .832
        name = f"hammer{midi}"
        hammer = add(body,"body",name=name,
                     pos=(x_hit,y_hit-hammer_end,z_hit-hammer_height-.001*p["blow_mm"]))
        add(hammer,"inertial",pos=(0,hammer_arm,0),mass=hammer_mass,
            diaginertia=(hammer_mass*.009**2,hammer_mass*.008**2,hammer_mass*.009**2))
        add(hammer,"joint",name=name,type="hinge",axis=(1,0,0))
        solid(hammer,name,"ellipsoid",(.0047,.010,hammer_height),
              pos=(0,hammer_arm,0),rgba=IVORY)
        if decoration:
            trim(hammer,name+"_shank","capsule",.002,SPRUCE,
                 fromto=(0,0,0,0,hammer_arm,0))
        marker(hammer,name+"_crown",(0,hammer_arm,hammer_height))
        add(equality,"joint",joint1=name,joint2=note,polycoef=(0,ratio,0,0,0),
            solref=".002 1",solimp=".999 .9999 .00001")

        marker(body,f"strike{midi}",(x_hit,y_hit,z_hit))
        if grand:
            length = piano_length(p,midi)
            beta = strike_fraction(midi)
            dx = .255 if midi<42 else -.105
            dy = math.sqrt(1-dx*dx)
            nut = (x_hit-length*beta*dx,y_hit-length*beta*dy,z_hit)
            bridge = (x_hit+length*(1-beta)*dx,y_hit+length*(1-beta)*dy,z_hit)
            marker(body,f"string{midi}_nut",nut)
            marker(body,f"string{midi}_bridge",bridge)
            color = WOUND if midi<42 else STEEL
            for wire in range(unisons(midi)):
                offset = .0033*(wire-(unisons(midi)-1)/2)
                a, b = (x+offset for x in (nut[0],bridge[0]))
                solid(body,f"string{midi}_{wire}","capsule",.001 if midi<42 else .00045,
                      fromto=(a,nut[1],z_hit,b,bridge[1],z_hit),rgba=color)
            if decoration:
                trim(body,f"pin{midi}","cylinder",(.003,.011),STEEL,pos=nut)
                trim(body,f"bridge{midi}","box",(.008,.007,.013),SPRUCE,
                     pos=(bridge[0],bridge[1],z_hit-.014))
        else:
            length = .235*2**(-i/24)
            box(body,f"plate{midi}",(x_hit,y_hit,z_hit+.0025),(.011,length,.005),STEEL)
            if decoration:
                trim(body,f"resonator{midi}","box",(.005,length/2,.053),SPRUCE,
                     pos=(x_hit,y_hit,z_hit+.066))
    return (mass+hammer_mass)*len(notes), span


def grand_case(asset, body, width, depth, decoration):
    # Full convex strips preserve the concavity at the treble bend.
    stations = [(0.0,0,1),(.19,0,1),(.30,0,.987),(.35,0,.94),(.397,0,.841),
                (.46,0,.763),(.54,0,.723),(.66,0,.693),(.83,0,.68),
                (.90,0,.64),(.946,.02,.57),(.983,.074,.46),(1,.18,.34)]
    tilt = .43

    def edge(row, elem):
        t, left, right = row
        y = .235+(depth-.235)*t
        xl,xr = width*(left-.5), width*(right-.5)
        if elem == "lid":
            return [(xl+(x-xl)*math.cos(tilt),y,.946+(x-xl)*math.sin(tilt)+z)
                    for x in (xl,xr) for z in (0,.027)]
        lo,hi,z,dz = {"rimL": (xl,xl+.052,.636,.296), "rimR": (xr-.052,xr,.636,.296),
                      "board": (xl+.05,xr-.05,.67,.016)}[elem]
        return [(x,y,h) for x in (lo,hi) for h in (z,z+dz)]

    for i,(a,b) in enumerate(zip(stations,stations[1:])):
        for label in ("rimL","rimR","board","lid"):
            color = SPRUCE if label=="board" else DARK
            plank(asset,body,f"{label}{i}",edge(a,label),edge(b,label),color)
        if decoration:
            for side in ("rimL","rimR"):
                trim(body,f"{side}_band{i}","capsule",.004,GOLD,
                     fromto=edge(a,side)[1]+edge(b,side)[1])
            trim(body,f"lid_band{i}","capsule",.003,GOLD,
                 fromto=edge(a,"lid")[2]+edge(b,"lid")[2])
    box(body,"tail",(-.24*width,depth-.024,.784),(.16*width,.048,.296),DARK)
    box(body,"pinblock",(0,.292,.793),(width-.104,.109,.051),GOLD)
    box(body,"lyre",(0,.185,.101),(.209,.076,.088),DARK)
    for i,x in enumerate((-.087,.087)):
        solid(body,f"lyre_post{i}","cylinder",.019,fromto=(x,.185,.138,x,.185,.627),rgba=DARK)
    prop_x = width*.27
    prop_z = .946+math.tan(tilt)*(prop_x+width/2)
    solid(body,"prop","capsule",.013,fromto=(width*.459,.839,.901,prop_x,.839,prop_z),rgba=DARK)
    if decoration:
        trim(body,"lid_lip","capsule",.003,GOLD,
             fromto=edge(stations[0],"lid")[0]+edge(stations[0],"lid")[2])
        for i,(a,b,c,d) in enumerate(((-.69,.32,-.56,2.48),(-.29,.32,.085,2.37),
                                       (.167,.32,.242,1.76),(.525,.32,.428,1.07))):
            trim(body,f"brace{i}","capsule",.021,GOLD,fromto=(a,b,.894,c,d,.894))
        trim(body,"plate","box",(width*.46,.072,.012),GOLD,pos=(0,.328,.716))
        trim(body,"damper_rail","box",(.61,.008,.009),DARK,pos=(0,.574,.893))
        for i in range(66):
            trim(body,f"damper{i}","box",(.005,.025,.008),DARK,
                 pos=((i-43.5)*.0139,.574,.87 if i<21 else .844))
    return ((-.42*width,.207),(.42*width,.207),(-.272*width,depth-.30))


def celesta_case(body, width, depth, height, decoration):
    back = depth-.02
    box(body,"back",(0,back,.667),(width,.04,.79),MAHOGANY)
    box(body,"roof",(0,.417,height-.017),(width,depth-.184,.034),MAHOGANY)
    box(body,"footbar",(0,.39,.095),(width-.1,.067,.053),MAHOGANY)
    box(body,"lower_sill",(0,.449,.294),(width,.38,.065),MAHOGANY)
    for i,x in enumerate((-.5*width+.026,.5*width-.026)):
        box(body,f"side{i}",(x,.425,.666),(.052,.42,.765),MAHOGANY)
    if decoration:
        for i in range(23):
            x = (i-11)*.041
            trim(body,f"grille{i}","box",(.009,.009,.133),MAHOGANY,pos=(x,.207,.912))
            trim(body,f"louver{i}","box",(.008,.009,.132),SPRUCE,pos=(x,.276,.458))
        for i,z in enumerate((.838,1.031,.33,.586)):
            trim(body,f"bead{i}","box",(width/2-.043,.008,.003),GOLD,
                 pos=(0,.195 if i<2 else .267,z))
    return [(x,y) for x in (-width/2+.058,width/2-.058) for y in (.168,depth-.063)]


def keyboard(root, asset, body, p, decoration):
    grand = "longest_mm" in p
    width, depth = .001*p["width_mm"], .001*p["length_mm"]
    moving, span = keyboard_action(body,add(root,"equality"),p,decoration)
    color = DARK if grand else MAHOGANY
    box(body,"keybed",(0,.294,.635),(width,.588,.108),color)
    box(body,"keyslip",(0,.008,.695),(width,.016,.07),color)
    box(body,"fallboard",(0,.192,.802),(width,.036,.09),color)
    for i,sign in enumerate((-1,1)):
        w = (width-span)/2-.003
        box(body,f"cheek{i}",(sign*(width-w)/2,.125,.71),(w,.25,.081),color)
    if decoration:
        trim(body,"rail_felt","box",(span/2,.004,.0025),RED,pos=(0,.17,.751))
        trim(body,"inlay","box",(span/2+.02,.001,.0015),GOLD,pos=(0,.173,.775))
        trim(body,"lip","box",(width/2,.001,.0017),GOLD,pos=(0,0,.63))
        for i,u in enumerate((-.022,-.011,0,.011,.022)):
            trim(body,f"badge{i}","box",(.002,.0009,.012-abs(u)/4),GOLD,
                 pos=(u,.173,.808))
    if grand:
        feet = grand_case(asset,body,width,depth,decoration)
        moving += pedals(body,("soft","sostenuto","sustain"),(0,.151,.06),.064)
        center = (0,1.057,.741)
    else:
        feet = celesta_case(body,width,depth,p["height_mm"]*.001,decoration)
        moving += pedals(body,("soft",),(0,.359,.066),.065)
        center = (0,.352,.69)
    for i,(x,y) in enumerate(feet):
        solid(body,f"castor{i}","cylinder",.039,fromto=(x-.019,y,.039,x+.019,y,.039),rgba=GOLD)
        box(body,f"leg{i}",(x,y,.328),(.107,.107,.537),color)
        if grand:
            box(body,f"capital{i}",(x,y,.596),(.136,.136,.105),color)
        if decoration:
            trim(body,f"shoe{i}","box",(.056,.056,.018),GOLD,pos=(x,y,.093))
    inertia(body,.001*p["mass_g"]-moving,center,(width,depth,.6))


def generate(root, body, p, decoration):
    asset = add(root,"asset")
    if p["family"] == "harp":
        harp(root,asset,body,p,decoration)
    elif p["family"] == "keyboard":
        keyboard(root,asset,body,p,decoration)
    else:
        raise ValueError("Expected harp or keyboard")
