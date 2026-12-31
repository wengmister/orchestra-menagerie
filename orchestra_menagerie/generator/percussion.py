"""Passive normal impact coordinates for orchestral percussion. See docs/modeling/percussion.md."""
import math

from .mjcf import add, inertia, marker, solid

STEEL = ".68 .72 .75 1"
IRON = ".135 .15 .17 1"
COPPER = ".73 .32 .17 1"
BRONZE = ".83 .58 .23 1"
SKIN = ".92 .88 .78 1"
MAPLE = ".55 .24 .10 1"


def polar(r, a, z):
    return r*math.cos(a), r*math.sin(a), z


def trim(body, kind, size, color, **kw):
    add(body, "geom", type=kind, size=size, group=2, mass=0,
        contype=0, conaffinity=0, rgba=color, **kw)


def ring(body, name, radius, z, thickness, color, count=40):
    for i in range(count):
        a = polar(radius, i*math.tau/count, z)
        b = polar(radius, (i+1)*math.tau/count, z)
        solid(body, name+str(i), "capsule", thickness, rgba=color, fromto=a+b)


def mode(body, name, pos, mass, frequency, quality, size, load=0.):
    """One central or antinodal displacement. Positive q points down.

    The spring balances a steady `load` in N against the axis when q is zero.
    """
    omega = math.tau*frequency
    child = add(body, "body", name=name, pos=pos)
    inertia(child, mass, (0, 0, 0), size)
    joint = add(child, "joint", type="slide", name=name, axis=(0, 0, -1),
                stiffness=mass*omega**2, damping=mass*omega/quality)
    if load:
        joint.set("springref", f"{load/(mass*omega**2):.10g}")
    return child


def surface(body, p, name, kind, size, color, **kw):
    # High compliance here would suppress short striker impulses on the steel bars.
    contact = solid(body, name, kind, size, mass=0, priority=2, rgba=color, **kw)
    contact.set("solref", f"{p['contact_ms']*.001:.10g} 1")


def kettle(root, body, p, r, decoration):
    """Convex turned bowl, spider, pedal frame and three rolling feet."""
    height = p["height_mm"]*.001
    depth = 1.36*r
    profile = [(1, -.014), (.956, -.38*depth), (.82, -.72*depth),
               (.54, -.92*depth), (.20, -depth)]
    vertices = [polar(r*scale, j*math.tau/40, z) for scale,z in profile for j in range(40)]
    add(add(root, "asset"), "mesh", name="bowl", vertex=vertices)
    add(body, "geom", name="bowl", type="mesh", mesh="bowl", rgba=COPPER, mass=0,
        contype=2, conaffinity=1)
    base = -height+.073
    solid(body, "spine", "cylinder", (.048, (height-.073-depth)/2),
          pos=(0, 0, (base-depth)/2), rgba=IRON)
    for i in range(p["lugs"]):
        a = (i+.5)*math.tau/p["lugs"]
        start = polar(r+.029, a, -.053)
        elbow = polar(.83*r, a, -depth)
        solid(body, f"brace{i}", "capsule", .014, fromto=start+elbow, rgba=IRON)
        solid(body, f"spoke{i}", "capsule", .014,
              fromto=elbow+(0, 0, -depth-.10), rgba=IRON)
        solid(body, f"tension{i}", "capsule", .004, rgba=STEEL,
              fromto=polar(r+.021, a, -.053)+polar(.74*r, a, -depth))
    for i, a in enumerate((-math.pi/2, math.pi/6, 5*math.pi/6)):
        distance = .43 if i == 0 else .35
        axle = polar(distance, a, -height+.035)
        solid(body, f"leg{i}", "capsule", .022,
              fromto=(0, 0, base)+polar(distance, a, base), rgba=IRON)
        solid(body, f"wheel{i}", "cylinder", (.035, .016),
              pos=axle, zaxis=(1, 0, 0), rgba=IRON)
        if decoration:
            trim(body, "cylinder", (.016, .017), STEEL, pos=axle, zaxis=(1, 0, 0))
    pedal = (0, -.43, base+.048)
    solid(body, "pedal", "box", (.049, .106, .016), pos=pedal,
          euler=(-.18, 0, 0), rgba=IRON)
    solid(body, "heel", "cylinder", (.027, .061),
          zaxis=(1, 0, 0), pos=(0, -.44, base+.022), rgba=STEEL)
    if decoration:
        for i in range(-4, 5):
            trim(body, "box", (.038, .002, .0017), STEEL,
                 pos=(0, pedal[1]+i*.019, pedal[2]+.016-i*.0035))
    return height


def snares(root, body, p, r, depth, decoration, load):
    """One unilateral contact models the wire bundle against the lower skin.

    The strainer pulls the wires up with `load` in N. Without it they hang clear of the skin.
    """
    mass = p["wire_g"]*.001
    axis = -depth-(0 if load else p["wire_gap_mm"]*.001)-.001
    bundle = mode(body, "wires", (0, 0, axis), mass, p["wire_hz"], 12,
                  (2*r, .042, .002), load=-load)
    solid(bundle, "wires", "box", (r-.009, .021, .001),
          pos=(0, 0, 0), mass=0, rgba=".37 .38 .41 1")
    # One contact at the midpoint instead of many redundant coplanar contacts.
    add(bundle, "geom", name="coupler", type="sphere", size=.001, mass=0,
        contype=0, conaffinity=0, rgba="0 0 0 0")
    add(add(root, "contact"), "pair", geom1="resonant", geom2="coupler",
        condim=1, solref=(.00022, 1), solimp=(.95, .99, .0001))
    marker(bundle, "snare", (0, 0, -.001))
    for i, side in enumerate((-1, 1)):
        solid(body, f"butt{i}", "box", (.016, .028, .044),
              pos=(side*(r+.013), 0, -depth+.03), rgba=STEEL)
        solid(body, f"anchor{i}", "box", (.013, .023, .002),
              pos=(side*(r-.004), 0, axis), rgba=STEEL)
    solid(body, "strainer", "capsule", .007, rgba=IRON,
          fromto=(r+.023, 0, -depth+.042, r+.062, 0, -depth+.121))
    if decoration:
        for i in range(-9, 10):
            trim(bundle, "capsule", .00075, STEEL,
                 fromto=(-r+.01, i*.0022, -.001, r-.01, i*.0022, -.001))
    return mass


def drum(root, body, p, decoration, strainer):
    r = p["span_mm"]*.0005
    kettle_drum = "strike_inset_mm" in p
    snare = "wire_g" in p
    load = p["wire_load_N"] if snare and strainer == "on" else 0.
    if kettle_drum:
        depth = kettle(root, body, p, r, decoration)
        strike = (0, p["strike_inset_mm"]*.001-r, 0)
        # Squared (1,1) shape integral normalized at the 26 inch strike station.
        factor = .4000394133
    else:
        depth = p["depth_mm"]*.001
        strike = (0, 0, 0)
        factor = .2695141239  # J1(first zero of J0)^2 for a central strike
        wood = MAPLE if snare else ".32 .095 .062 1"
        solid(body, "shell", "cylinder", (r, depth/2-.007),
              pos=(0, 0, -depth/2), rgba=wood)
        marker(body, "rim", (0, -r-.009, .014))
    skin = math.pi*r*r*p["density"]*.001*factor
    moving = 0.
    for side, key in enumerate(("film_mm",) if kettle_drum else ("film_mm", "lower_mm")):
        m = skin*p[key]
        moving += m
        name = "resonant" if side else "head"
        z = -depth if side else 0
        sign = -1 if side else 1
        # At rest the lower skin holds the wires, so its own spring carries them.
        panel = mode(body, name, (0, 0, z), m, p["pitch_hz"], p["q"], (2*r, 2*r, .003),
                     load=load if side else 0.)
        surface(panel, p, name, "cylinder", (r, .0015), SKIN if not side else ".83 .79 .71 1",
                pos=(0, 0, -sign*.0015))
        marker(panel, "bottom" if side else "strike", strike)
        hoop = STEEL if snare or kettle_drum else ".19 .10 .075 1"
        ring(body, name+"_hoop", r+.009, z+sign*.006, .008, hoop)
        for i in range(p["lugs"]):
            a = (i+.5)*math.tau/p["lugs"]
            lug = polar(r+.022, a, z+sign*.003)
            end = polar(r+.022, a, z-sign*(.06 if kettle_drum else .43*depth))
            solid(body, f"{name}_rod{i}", "capsule", .004,
                  fromto=lug+end, rgba=STEEL)
            solid(body, f"{name}_claw{i}", "capsule", .008,
                  fromto=polar(r+.008, a, z+sign*.005)+lug, rgba=STEEL)
            if not kettle_drum:
                solid(body, f"{name}_lug{i}", "capsule", .013,
                      fromto=polar(r+.009, a, z-sign*.5*depth)+end, rgba=STEEL)
            solid(body, f"{name}_screw{i}", "cylinder", (.0065, .007), rgba=IRON,
                  pos=polar(r+.022, a, z+sign*.01))
    if not kettle_drum:
        # Both axes point down. Only differential motion compresses the enclosed air.
        reduced = skin*p["film_mm"]*p["lower_mm"]/(p["film_mm"]+p["lower_mm"])
        coupling = reduced*math.tau**2*(p["upper_hz"]**2-p["pitch_hz"]**2)
        tendon = add(add(root, "tendon"), "fixed", name="cavity", stiffness=coupling,
                     springlength=0)
        add(tendon, "joint", joint="head", coef=1)
        add(tendon, "joint", joint="resonant", coef=-1)
    if snare:
        moving += snares(root, body, p, r, depth, decoration, load)
    inertia(body, .001*p["mass_g"]-moving, (0, 0, -.5*depth), (2*r, 2*r, depth))


def cymbal(root, body, p, decoration):
    """Convex annular sectors leave a real hole through the central bell."""
    r = p["span_mm"]*.0005
    thickness = p["thickness_mm"]*.001
    hole = p["seat_mm"]*.0005
    count = 32
    u = .82
    mass = p["mass_g"]*.001
    # Integrate (r/R)^3 cos(3 theta), normalized to the local strike coordinate.
    moving = mass/(8*u**6)
    inertia(body, mass-moving, (0, 0, .004), (2*r, 2*r, .02))
    plate = mode(body, "head", (0, 0, 0), moving, p["pitch_hz"], p["q"],
                 (2*r, 2*r, .02))
    marker(plate, "strike", (u*r, 0, 0))
    marker(body, "suspension", (0, 0, .041))
    profile = [(hole, .041), (.024, .039), (.044, .03), (.06, .015),
               (.12, .009), (.22, -.001)]
    # Last band passes through the strike site (the flat face at angle zero).
    c = math.cos(math.pi/count)
    profile[-1] = (r, .009*(u*r-r*c)/(u*r-.12*c))
    asset = add(root, "asset")
    for band, (a, b) in enumerate(zip(profile, profile[1:])):
        mesh = f"band{band}"
        verts = [polar(radius, angle, z-offset) for radius,z in (a, b)
                 for angle in (-math.pi/count, math.pi/count) for offset in (0, thickness)]
        add(asset, "mesh", name=mesh, vertex=verts)
        for j in range(count):
            name = "head" if band == len(profile)-2 and not j else f"plate{band}_{j}"
            color = ".76 .49 .18 1" if band < 3 else BRONZE
            add(plate, "geom", name=name, type="mesh", mesh=mesh,
                euler=(0, 0, math.tau*j/count), rgba=color, mass=0,
                contype=2, conaffinity=1, priority=2, solref=(p["contact_ms"]*.001, 1))
    if decoration:
        for radius, z in profile[1:]:
            for j in range(count):
                trim(plate, "capsule", .00035, ".93 .70 .30 1",
                     fromto=polar(radius, (2*j-1)*math.pi/count, z)
                           +polar(radius, (2*j+1)*math.pi/count, z))


def glockenspiel(body, p, decoration):
    width = .001*p["span_mm"]
    depth = .001*p["depth_mm"]
    height = .001*p["height_mm"]
    bar = .001*p["bar_mm"]
    t = .001*p["thickness_mm"]
    solid(body, "case", "box", (.5*width, .5*depth, .5*(height-.024)),
          pos=(0, 0, -.5*(height+.024)), rgba=IRON)
    solid(body, "lining", "box", (.5*width-.006, .5*depth-.006, .004),
          pos=(0, 0, -.020), rgba=".26 .10 .09 1")
    for i, sign in enumerate((-1, 1)):
        solid(body, f"rail{i}", "box", (.5*width, .0015, .012),
              pos=(0, sign*(depth/2-.0015), -.012), rgba=IRON)
        solid(body, f"end{i}", "box", (.003, .5*depth, .012),
              pos=(sign*(width/2-.003), 0, -.012), rgba=IRON)
        solid(body, f"latch{i}", "box", (.026, .002, .018), rgba=STEEL, mass=0,
              pos=(sign*.231, -.5*depth, -.044))
        solid(body, f"handle_mount{i}", "capsule", .006, rgba=STEEL, mass=0,
              fromto=(sign*.072, -.5*depth, -.056, sign*.072, -.5*depth-.028, -.056))
        if decoration:
            for j in (-1, 1):
                trim(body, "box", (.015, .015, .012), STEEL,
                     pos=(sign*(width/2-.014), j*(depth/2-.014), -.097))
    solid(body, "handle", "capsule", .012, rgba=IRON, mass=0,
          fromto=(-.072, -.5*depth-.028, -.056, .072, -.5*depth-.028, -.056))
    black = {1, 3, 6, 8, 10}
    pitches = range(p["midi_min"], p["midi_max"]+1)
    naturals = sum(midi % 12 not in black for midi in pitches)
    spacing = (width-.04)/naturals
    wave = math.sqrt(p["modulus_gpa"]*1e9/p["density"])
    k = 4.730040745
    modal_fraction = (1/math.cosh(k/2)+1/math.cos(k/2))**-2
    def length_for(hz):
        return math.sqrt(k*k*wave*t/(math.tau*math.sqrt(12)*hz))

    # The first natural is longer than its accidental. Center the two as a pair.
    low = p["pitch_hz"]*2**((p["midi_min"]-69)/12)
    split = (length_for(low)-length_for(low*2**(1/12)))/2
    index = 0
    moving = 0.
    for i, midi in enumerate(pitches):
        sharp = midi % 12 in black
        x = (index+.5*(not sharp)-naturals/2)*spacing
        index += not sharp
        hz = p["pitch_hz"]*2**((midi-69)/12)
        length = length_for(hz)
        y = split+(1 if sharp else -1)*(.0019+length/2)
        mass = modal_fraction*length*bar*t*p["density"]
        moving += mass
        name = f"bar{i}"
        voice = mode(body, name, (x, y, 0), mass, hz, p["q"], (bar, length, t))
        surface(voice, p, name, "box", (bar/2, length/2, t/2), STEEL, pos=(0, 0, -t/2))
        marker(voice, f"strike{i}", (0, 0, 0))
        if decoration:
            for side in (-1, 1):
                # Approximately 22.4% from the end for the first free-free mode.
                offset = .2758*length*side
                trim(body, "box", (.48*bar, .004, .0042), IRON,
                     pos=(x, y+offset, -t-.0042))
                trim(voice, "cylinder", (.002, .00035), IRON, pos=(0, offset, 0))
    inertia(body, .001*p["mass_g"]-moving, (0, 0, -.55*height), (width, depth, height))


def generate(root, body, p, decoration, strainer="on"):
    if "bar_mm" in p:
        glockenspiel(body, p, decoration)
    elif "seat_mm" in p:
        cymbal(root, body, p, decoration)
    else:
        drum(root, body, p, decoration, strainer)
