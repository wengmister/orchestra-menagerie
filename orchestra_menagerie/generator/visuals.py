"""Non-colliding decoration for the bowed and piston models."""
import math

MAPLE, EDGE, EBONY = ".57 .195 .052", ".86 .49 .17", ".09 .073 .069"
GOLD, RIM = ".8 .48 .1", ".99 .76 .36"


def vec(x):
    return " ".join(f"{n:.7g}" for n in x)


def rod(a, b, radius, color, name=""):
    label = f'name="{name}" ' if name else ""
    return (f'<geom {label}class="trim" type="capsule" fromto="{vec((*a, *b))}" '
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
    """Skin, edges and string ends. The generator draws the scroll, pegs and tailpiece."""
    L = layout.scale
    w = layout.neck_r
    z = layout.top-.012*layout.length
    outline = layout.outline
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
        # Inlay the line into the arched top, within the body's contact surface.
        hole = [(layout.x(x), sign*y*L, z+.003*L) for x,y in soundhole]
        for i,(a,b) in enumerate(zip(hole,hole[1:])):
            trim += rod(a, b, .005*L, EBONY, f"soundhole{(sign+1)//2}_{i}")
    trim += rod(layout.neck_start,layout.neck_end,w,MAPLE)
    head = layout.x(1.425) - .001*layout.p["tailpiece_mm"]
    for i,(nut,bridge) in enumerate(layout.lines):
        trim += rod(nut,layout.peg(i),layout.strings[i].radius,RIM,f"nut_end{i}")
        trim += rod(bridge,(head+w,bridge[1]*.38,z+2.35*w),layout.strings[i].radius,RIM,f"tail_end{i}")
    return asset, trim


def straddle(count):
    """Factor on the radius of a polygon that lets it cross the circle halfway along each side."""
    return (1+1/math.cos(math.pi/count))/2


def bell_ring(layout, u, count=48, scale=1., depth=0.):
    """Points around the bell at fraction u of its length, `depth` metres inside its surface."""
    shape = .46*u**2+.54*u**13 if layout.tuba else .18*u**2+.82*u**8
    radius = scale*(layout.radius + (layout.opening-layout.radius)*shape) - depth
    x,y,z = [a+u*(b-a) for a,b in zip(layout.start,layout.rim)]
    row = []
    for j in range(count):
        angle = j*math.tau/count
        a,b = radius*math.cos(angle),radius*math.sin(angle)
        row.append((x+a,y+b,z) if layout.tuba else (x,y-a,z+b))
    return row


def bell(layout):
    """The last row is also the physical lip centerline."""
    return [bell_ring(layout,i/30) for i in range(31)]


def brass(layout, rows):
    # Smooth skins over the hidden contact parts of the bell and the cup. The generator
    # draws the tubes and the rim of the mouthpiece, including in plain mode.
    outside, face = surface("bell", rows, GOLD, True)
    inside, lining = surface("inside", rows[::-1], ".55 .31 .073", True)
    cup, silver = surface("cup",layout.cup[::-1],".82 .82 .8",True)
    if layout.tuba:
        # The audience sees the back of the cup.
        back, shine = surface("cup_back",layout.cup,".82 .82 .8",True)
        cup, silver = cup+back, silver+shine
    return outside+inside+cup, face+lining+silver
