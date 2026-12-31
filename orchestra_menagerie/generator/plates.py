"""Decorative carving for the bowed family. No contact or inertial geometry.

The f apertures are cuts in the plate triangulation. Cross sections split at
the eyes and wings so the complete geometry can be built with Python alone.
Dimensions for carving are expressed on a 356 mm long reference instrument.
"""
from math import cos, exp, hypot, pi, sin


def curve(points, a, b, end, count):
    start = points[-1]
    for i in range(1, count + 1):
        t = i / count
        s = 1 - t
        points.append(tuple(s**3*u + 3*s*s*t*v + 3*s*t*t*w + t**3*z
                            for u, v, w, z in zip(start, a, b, end)))


def outline(layout):
    """One side in longitudinal mm and half-width relative to the string scale.

    The curve follows the contact outline in bowed.py. The four corners sit on
    the same points, so that a finger on a drawn edge meets something solid.
    """
    bass = layout.length > 1
    p = [(0., 0.)]
    curve(p, (0, .125 if bass else .146), (27, .239), (66, .24), 16)
    curve(p, (91, .241), (109, .178), (123.5, .1925), 10)
    curve(p, (125, .195), (126, .206), (127.6, .2065), 3)
    curve(p, (132, .177), (139, .1475), (159, .147), 10)
    curve(p, (175, .146), (189, .16), (193.2, .2085), 9)
    curve(p, (194.6, .2085), (195.6, .1965), (198, .1935), 3)
    curve(p, (212, .196), (232, .2985), (275, .299), 16)
    curve(p, (325, .298), (356, .202), (356, 0), 19)
    return [(x, y * layout.scale * 356 / layout.length) for x, y in p]


def aperture(bridge):
    """One f-hole, from inner nick around upper eye and back to outer nick."""
    p = [(28.05, 0), (31.2, -1.35)]
    curve(p, (27.4, -10), (27.7, -20.6), (25.65, -28.1), 13)
    p.append((22.95, -24.5))
    curve(p, (24, -27.6), (24.65, -29.5), (24.61, -31.7), 5)
    for i in range(27):
        a = (16 + i * 293 / 26) * pi / 180
        p.append((21 + 3.75*cos(a), -33 + 3.75*sin(a)))
    curve(p, (25.5, -37.8), (28.3, -36.6), (28.95, -31.3), 10)
    curve(p, (29.7, -23.1), (32.25, -9.5), (36.05, -1.55), 11)
    p.append((39.1, -2.48))
    # A larger lower eye, with fluted wing, faces away from the bridge.
    q = [(67.3-y+(33.65-y)*.09*min(1.,abs(x)/25), -1.075*x) for y,x in p]
    q[0] = (36.55, .05)
    q[-1] = (31.53, .1)
    return [(bridge+x, y) for y, x in p + q]


def plate(outside, holes, height, depth, back=False):
    """Join adjacent sections of a half plate with a monotone triangle strip.

    Each slit contributes two additional endpoints per crossing. Retaining
    the extremum of each eye on both adjoining strips avoids T-junctions.
    The boundary loops then define the vertical walls of the carved wood.
    """
    lines = list(zip(outside, outside[1:]))
    cuts = list(zip(holes, holes[1:]+holes[:1]))
    stations = sorted({x for x, _ in outside+holes})

    def at(edge, x):
        (a, y), (b, z) = edge
        return y+(z-y)*(x-a)/(b-a)

    points, index, faces = [], {}, []
    rows = {}
    for x in stations:
        w = at(next(e for e in lines if e[0][0] <= x <= e[1][0]), x)
        n = max(2, round(w/9))
        row = [w*i/n for i in range(n+1)]
        for e in cuts:
            a, b = sorted((e[0][0], e[1][0]))
            if a <= x <= b and a < b:
                row.append(at(e, x))
        rows[x] = sorted(set(round(y, 7) for y in row))

    def strip(x, low, high, side):
        ids = []
        for y in rows[x]:
            if low-1e-6 <= y <= high+1e-6:
                key = x, side*y
                if key not in index:
                    index[key] = len(points)
                    points.append((x, side*y, height(x, y)))
                ids.append(index[key])
        return ids

    for a, b in zip(stations, stations[1:]):
        mid = (a+b)/2
        crossing = [e for e in cuts if (e[0][0] < mid) != (e[1][0] < mid)]
        crossing.sort(key=lambda e: at(e, mid))
        for left, right in zip([None]+crossing[1::2], crossing[::2]+[None]):
            def bounds(x):
                return (at(left,x) if left else 0., at(right,x) if right else rows[x][-1])
            for sign in (-1, 1):
                u = strip(a, *bounds(a), sign)
                v = strip(b, *bounds(b), sign)
                i = j = 0
                while i+1 < len(u) or j+1 < len(v):
                    if j+1 == len(v) or (i+1 < len(u) and
                            abs(points[u[i+1]][1]-points[v[j]][1]) <
                            abs(points[v[j+1]][1]-points[u[i]][1])):
                        tri = (u[i], v[j], u[i+1])
                        i += 1
                    else:
                        tri = (u[i], v[j], v[j+1])
                        j += 1
                    faces.append(tri if sign > 0 else tri[::-1])
    boundary = set()
    for i, j, k in faces:
        for edge in ((i,j), (j,k), (k,i)):
            if edge[::-1] in boundary:
                boundary.remove(edge[::-1])
            else:
                boundary.add(edge)
    n = len(points)
    points += [(x, y, z-depth) for x,y,z in points]
    faces += [(k+n, j+n, i+n) for i,j,k in faces]
    for i, j in sorted(boundary):
        faces.extend([(j,i,i+n), (j,i+n,j+n)])
    if back:
        faces = [f[::-1] for f in faces]
    return points, faces


def sweep(outline, profile):
    """Sweep a closed section around the perimeter. Distances increase inward."""
    path = outline + [(x,-y) for x,y in outline[-2:0:-1]]
    n, m = len(path), len(profile)
    # Soften the purfling mitres just inside the four pointed corners.
    # Their radius is smaller than the distance from the edge to the inlay.
    if min(a for a,_ in profile) > 1.5:
        for _ in range(3):
            path = [tuple(.24*a+.52*b+.24*c for a,b,c in zip(path[i-1],p,path[(i+1)%n]))
                    for i,p in enumerate(path)]
    points, faces = [], []
    for i, (x,y) in enumerate(path):
        a,b = path[i-1]
        c,d = path[(i+1)%n]
        length = hypot(c-a,d-b)
        nx,ny = (d-b)/length,(a-c)/length
        points.extend((x+r*nx,y+r*ny,z) for r,z in profile)
        for j in range(m):
            a,b = i*m+j, i*m+(j+1)%m
            c,d = (a+m)%(m*n),(b+m)%(m*n)
            faces.extend([(a,b,c),(b,d,c)])
    return points, faces


def carve(layout):
    """Produce each named, independently shaded piece in body coordinates."""
    length = layout.length
    mm = length / 356.
    start = layout.x(.41)
    stop = (layout.scale-start)/mm
    edge = outline(layout)
    holes = aperture(stop)

    def arch(x, y):
        # A continuous arch runs past the pointed corners. The narrow
        # waist blends into the wider lower bout over the bridge region.
        w = (43 + 29*exp(-((x-67)/50)**2) + 49*exp(-((x-280)/68)**2))
        w *= layout.scale/length * 356/325
        cross = max(0., 1-(y/w)**2)
        long = max(0., 1-((x-stop)/(stop if x<stop else 356-stop))**2)
        return long**1.65*cross**1.9

    def top(x, y):
        flute = exp(-((x-stop-29)/9)**2-((y-36)/6)**2)
        return -9.5*(1-arch(x,y))-.85*flute

    def bottom(x, y):
        return -30.5-5.1*arch(x,y)

    def piece(name, shape):
        pts, faces = shape
        return name, [(start+mm*x,mm*y,layout.top+mm*z) for x,y,z in pts], faces

    yield piece("belly",plate(edge, holes, top, 2.85))
    yield piece("back",plate(edge, [], bottom, -2.8, True))
    yield piece("ribs",sweep(edge,[(1.65,-30),(1.65,-10),(3.15,-10),(3.15,-30)]))
    # The shadowed inner surface of the back is visible through the sound holes.
    inner = [(x, y*.944) for x,y in edge]
    yield piece("lining",plate(inner, [], lambda x,y: bottom(x,y)+3.1, .45))
    for side,z,direction in (("front",-9.5,1), ("rear",-30.5,-1)):
        def band(part, profile):
            if direction < 0:
                profile = profile[::-1]
            return piece(side+"_"+part,sweep(edge,[(d,z+h*direction) for d,h in profile]))
        yield band("rolled_edge", [(.8,-3.05),(-.25,-2.95),(-.93,-2.25),(-1.13,-1.1),
                                   (-.84,-.18),(-.22,.35),(.65,.54),(1.3,.3),(1.75,-.6),(1.7,-2.9)])
        yield band("purfling", [(2.85,-.1),(2.85,.37),(4.6,.37),(4.6,-.1)])
        yield band("inlay", [(3.38,.31),(3.38,.42),(4.04,.42),(4.04,.31)])
