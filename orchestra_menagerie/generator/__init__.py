"""Build every model from catalog.json. Writing MJCF needs no simulator.

    python -m orchestra_menagerie.generator --help
"""
import xml.etree.ElementTree as ET

from .._data import MODELS
from . import bowed, brasswinds, keyboards, percussion, pistons, visuals, woodwinds
from .mjcf import add, marker
from .provenance import RECORD
from .strings import courses

VALVE_ACTIONS = ("light","nominal","heavy")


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


def xml(name, *, fixed=False, rigid_strings=False, decoration=True, valve_action="nominal"):
    """Return standalone MJCF. Use MjSpec.attach with a prefix to combine assets."""
    p = parameters(name, valve_action)
    family = p["family"]
    root = ET.Element("mujoco", model=name)
    add(root, "compiler", angle="radian")
    flexible = family == "bowed" and not rigid_strings
    fine = flexible or family == "bow"
    dt = .000125 if family in ("piston","rotary","slide","woodwind") else .001
    if family == "percussion":
        dt = .00000625
    elif family == "harp":
        dt = .00001
    elif family == "keyboard":
        dt = .0005
    add(root, "option", timestep=bowed.DT if fine else dt, integrator="Euler" if fine else "implicitfast",
        cone="elliptic", impratio=10, **(dict(ccd_tolerance=1e-10,ccd_iterations=150) if fine else {}))
    world = add(root, "worldbody")
    body = add(world, "body", name=name)
    if not fixed:
        add(body, "freejoint", name="root")
    marker(body, "origin", (0,0,0))
    if family == "bowed":
        net = (add(root, "deformable"), add(root, "tendon")) if flexible else None
        layout = bowed.Layout(p, courses(name,p))
        bowed.bowed(add(root,"asset"), body, net, p, layout)
    elif family == "bow":
        bowed.bow(root, body, p)
    elif family in ("rotary","slide"):
        brasswinds.generate(root,body,p,decoration)
    elif family == "percussion":
        percussion.generate(root,body,p,decoration)
    elif family in ("keyboard","harp"):
        keyboards.generate(root,body,p,decoration)
    elif family == "woodwind":
        woodwinds.generate(root,body,p,decoration)
    elif family == "piston":
        layout = pistons.Brass(p)
        rows = visuals.bell(layout)
        pistons.pistons(body, p, layout, rows[-1])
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
