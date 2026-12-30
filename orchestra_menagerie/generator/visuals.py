"""Non-colliding decoration for the bowed and piston models."""
import math

MAPLE, EDGE, EBONY = ".57 .195 .052", ".86 .49 .17", ".09 .073 .069"
GOLD, RIM = ".8 .48 .1", ".99 .76 .36"


def vec(x):
    return " ".join(f"{n:.7g}" for n in x)


def rod(a, b, radius, color):
    return (f'<geom class="trim" type="capsule" fromto="{vec((*a, *b))}" '
            f'size="{radius}" rgba="{color} 1"/>')


def pipe(points, radius, color):
    return "".join(rod(a, b, radius, color) for a, b in zip(points, points[1:]))


def surface(name, rows, color, loop=False):
    """Triangulated strips with vertex rows of equal width."""
    width = len(rows[0])
    faces = []
    for i in range(len(rows)-1):
        for j in range(width if loop else width-1):
            a = i*width + j
            b = i*width + (j+1) % width
            faces.extend([a, b, a+width, b, b+width, a+width])
    vertices = [c for row in rows for point in row for c in point]
    asset = (f'<mesh name="{name}" inertia="shell" vertex="{vec(vertices)}" '
             f'face="{vec(faces)}"/>')
    geom = f'<geom type="mesh" mesh="{name}" class="trim" rgba="{color} 1"/>'
    return asset, geom


def strings(layout):
    L = layout.scale
    w = layout.neck_r
    z = layout.top-.012*layout.length
    # A longitudinal section through two bouts, waist and corners.
    outline = [(.41,.01),(.42,.09),(.45,.16),(.50,.211),(.56,.238),(.61,.24),
               (.68,.226),(.74,.192),(.77,.193),(.78,.208),(.80,.171),(.83,.153),
               (.87,.148),(.91,.153),(.95,.17),(.97,.21),(.98,.192),(1.02,.227),
               (1.09,.271),(1.16,.294),(1.23,.3),(1.29,.29),(1.35,.256),
               (1.40,.195),(1.43,.118),(1.44,.01)]
    rows = []
    for x, y in outline:
        r = y*L
        a = layout.x(x)
        back = layout.top-layout.depth
        rows.append([(a, -r, back), (a, r, back), (a, r, z),
                     (a, 0, layout.top), (a, -r, z)])
    asset, trim = surface("body", rows, MAPLE, True)
    for sign in (-1, 1):
        for height in (z, back):
            trim += pipe([(layout.x(x), sign*y*L, height) for x,y in outline], .004*L, EDGE)
        soundhole = [(.856,.096),(.864,.084),(.875,.084),(.907,.103),
                     (.999,.118),(1.05,.146),(1.05,.16),(1.042,.164)]
        trim += pipe([(layout.x(x), sign*y*L, z+.007*L) for x,y in soundhole], .006*L, EBONY)
    trim += rod(layout.neck_start,layout.neck_end,w,MAPLE)
    trim += rod((-.215*L,0,layout.neck_z),(-.19*L,0,layout.neck_z),1.6*w,EDGE)
    tail = layout.x(1.425)
    head = tail - .001*layout.p["tailpiece_mm"]
    trim += rod((head+w,0,z+1.6*w),(tail-w,0,z+w),w,EBONY)
    for i,(nut,bridge) in enumerate(layout.lines):
        x = -(.04+.037*i)*L
        peg = (x,0,layout.neck_z)
        trim += rod(peg,(x,(-1)**i*3.6*w,layout.neck_z),.32*w,EBONY)
        trim += rod(nut,peg,layout.strings[i].radius,RIM)
        trim += rod(bridge,(head+w,bridge[1]*.38,z+2.35*w),layout.strings[i].radius,RIM)
    return asset, trim


def bell(layout):
    """The last row is also the physical lip centerline."""
    rows = []
    for i in range(31):
        u = i/30
        shape = .46*u**2+.54*u**13 if layout.tuba else .18*u**2+.82*u**8
        radius = layout.radius + (layout.opening-layout.radius)*shape
        x,y,z = [a+u*(b-a) for a,b in zip(layout.start,layout.rim)]
        row = []
        for j in range(48):
            angle = j*math.tau/48
            a,b = radius*math.cos(angle),radius*math.sin(angle)
            row.append((x+a,y+b,z) if layout.tuba else (x,y-a,z+b))
        rows.append(row)
    return rows


def brass(layout, rows):
    # Folded outlines for context only. The contact-bearing branches, leadpipe
    # and mouthpiece are drawn by the generator, including in plain mode.
    trim = ""
    if layout.tuba:
        arch = [(-.015-.12*math.cos(i*math.pi/16),0,.08+.12*math.sin(i*math.pi/16))
                for i in range(17)]
        trim += pipe(arch+[(.105,0,-.40)],.03,GOLD)
        trim += pipe([(.105,0,-.40),(.095,0,-.49),(.06,0,-.545),(.01,0,-.565),
                      (-.05,0,-.55),(-.085,0,-.50),(-.085,0,.045),(-.06,0,.10),
                      (0,0,.115),(.060,0,.095),(.080,0,.045),(.080,0,-.10),
                      (.034,0,-.10)],.019,GOLD)
    for i,(x,y,_) in enumerate(layout.buttons):
        if layout.tuba:
            depth = (-.37,-.21,-.40,-.45)[i]
            offset = -.055-.012*i
            trim += pipe([(x,y,-.08),(x,offset,-.09),(x,offset,depth),
                          (x-.012,offset,depth-.012),(x-.024,offset,depth),
                          (x-.024,offset,-.135),(x,y,-.13)],.009,GOLD)
        else:
            direction = 1 if i == 0 else -1
            tip = x+direction*(.073,.024,.135)[i]
            trim += pipe([(x,0,-.072),(tip,0,-.072),(tip+direction*.011,0,-.083),
                          (tip,0,-.094),(x,0,-.094)],.0065,GOLD)
    outside, face = surface("bell", rows, GOLD, True)
    inside, lining = surface("inside", rows[::-1], ".55 .31 .073", True)
    cup, silver = surface("cup",layout.cup[::-1],".82 .82 .8",True)
    return outside+inside+cup, trim+face+lining+silver
