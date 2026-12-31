"""Build every model from catalog.json. Writing MJCF needs no simulator.

    python -m orchestra_menagerie.generator --help
"""
import xml.etree.ElementTree as ET

from .._data import MODELS
from . import bowed, brasswinds, keyboards, keywork, percussion, pistons, visuals, woodwinds
from .mjcf import add, marker
from .provenance import RECORD
from .strings import courses

VALVE_ACTIONS = ("light","nominal","heavy")
STRAINERS = ("on","off")


def parameters(name, valve_action="nominal"):
    """Select a spring scenario without changing the catalog or its mass budget."""
    p = MODELS[name].copy()
    if valve_action == "nominal":
        return p
    if name not in ("trumpet","tuba") or valve_action not in VALVE_ACTIONS:
        raise ValueError(f"Unsupported valve action {valve_action} for {name}")
    ranges = RECORD["models"][name]["ranges"]
    light = valve_action == "light"
    # More active turns and a larger mean diameter each soften the spring.
    fields = ("active_turns", "coil_outer_mm" if name=="trumpet" else "wire_mm")
    for field in fields:
        upper = light if field != "wire_mm" else not light
        endpoint = ranges[field]["bounds"][1 if upper else 0]
        p[field] = (p[field]+endpoint)/2
    if name == "tuba":
        p["turns"] = p["active_turns"]+2
    return p


def xml(name, *, fixed=False, rigid_strings=False, training_strings=False, decoration=True,
        valve_action="nominal", longitudinal=True, intermediate_strings=False,
        full_keys=False, strainer="on", ring=None):
    """Return standalone MJCF. Use MjSpec.attach with a prefix to combine assets.

    `ring` places the trumpet's third slide ring at (x, z, inner width) in mm.
    """
    if sum((rigid_strings, training_strings, intermediate_strings)) > 1:
        raise ValueError("Choose only one string variant")
    if strainer not in STRAINERS or (strainer != "on" and name != "snare_drum"):
        raise ValueError(f"Unsupported strainer {strainer} for {name}")
    p = keywork.catalog(name) if full_keys else parameters(name, valve_action)
    if ring is not None:
        if name != "trumpet" or len(ring) != 3:
            raise ValueError("Expected the trumpet and the x, z and inner width of its ring in mm")
        p.update(zip(("ring_x_mm","ring_z_mm","ring_inner_mm"),ring))
    family = p["family"]
    if intermediate_strings and (family != "bowed" or not longitudinal):
        raise ValueError("Intermediate strings require a bowed instrument with longitudinal motion")
    root = ET.Element("mujoco", model=name)
    add(root, "compiler", angle="radian")
    flexible = family == "bowed" and not (rigid_strings or training_strings)
    fine = flexible or family == "bow"
    dt = .000125 if family in ("piston","rotary","slide","woodwind") else bowed.TRAINING_DT
    if family == "percussion":
        dt = .00000625
    elif family == "harp":
        dt = .00001
    elif family == "keyboard":
        dt = .0005
    if intermediate_strings:
        dt = bowed.INTERMEDIATE_DT
    elif fine:
        # The catalog bow and instrument share a step in either attachment order.
        key = name.removesuffix("_bow")
        dt = bowed.STRING_STEP[key] if longitudinal or family == "bow" else bowed.DT
    add(root, "option", timestep=dt, integrator="Euler" if fine else "implicitfast",
        cone="elliptic", impratio=10, **(dict(ccd_tolerance=1e-10,ccd_iterations=150) if fine else {}))
    if intermediate_strings and name == "violin":
        # The string-facing pad takes priority over the flex. Keep this
        # calibration local to that contact, away from the bow and board.
        pad = add(add(root, "default"), "default", **{"class": "violin_string_pad"})
        add(pad, "geom", priority=5, contype=8, conaffinity=2, friction=(.75, .001, .0001),
            solref=(.0019, .28), solimp=(.97, .999, .0001, .5, 2))
    world = add(root, "worldbody")
    body = add(world, "body", name=name)
    if not fixed:
        add(body, "freejoint", name="root")
    marker(body, "origin", (0,0,0))
    if family == "bowed":
        net = (add(root, "deformable"), add(root, "tendon")) if flexible else None
        layout = bowed.Layout(p, courses(name,p))
        bowed.bowed(add(root,"asset"), body, net, p, layout, longitudinal,
                    training=training_strings, intermediate=intermediate_strings)
    elif family == "bow":
        bowed.bow(root, body, p)
    elif family in ("rotary","slide"):
        brasswinds.generate(root,body,p,decoration)
    elif family == "percussion":
        percussion.generate(root,body,p,decoration,strainer)
    elif family in ("keyboard","harp"):
        keyboards.generate(root,body,p,decoration)
    elif family == "woodwind":
        woodwinds.generate(root,body,p,decoration,full_keys)
    elif family == "piston":
        layout = pistons.Brass(p)
        rows = visuals.bell(layout)
        pistons.pistons(add(root,"asset"), body, p, layout, rows[-1])
    else:
        raise ValueError(f"Unsupported instrument family {family}")
    if decoration and family in ("bowed","piston"):
        meshes, trim = visuals.strings(layout) if family == "bowed" else visuals.brass(layout, rows)
        root.append(ET.fromstring("<asset>"+meshes+"</asset>"))
        for geom in ET.fromstring("<trim>"+trim+"</trim>"):
            geom.attrib.pop("class")
            geom.attrib.update(contype="0", conaffinity="0", density="0", group="2")
            body.append(geom)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode") + "\n"
