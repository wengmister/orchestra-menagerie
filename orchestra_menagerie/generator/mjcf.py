"""Shared helpers for passive instrument MJCF in SI units."""
import xml.etree.ElementTree as ET


def add(parent, tag, **props):
    def encode(x):
        if isinstance(x, (list, tuple)):
            return " ".join(map(encode, x))
        return f"{x:.10g}" if isinstance(x, float) else str(x)
    return ET.SubElement(parent, tag, {k: encode(v) for k, v in props.items()})


def marker(body, name, pos):
    add(body, "site", name=name, pos=pos, size=.002, group=4, rgba="0 .8 .9 0")


def solid(body, name, shape, size, **kwargs):
    # Bit 2 parts ignore one another. Normal category-1 hands, bows and floors collide.
    return add(body, "geom", name=name, type=shape, size=size, contype=2, conaffinity=1,
               solref=".005 1", solimp=".95 .99 .001", **kwargs)


def shell(body, name, shape, size, **kwargs):
    solid(body, name, shape, size, group=3, rgba="0 0 0 0", **kwargs)


def inertia(body, mass, center, dimensions):
    # Equivalent solid box. Internal moving parts have their own mass.
    a, b, c = dimensions
    add(body, "inertial", pos=center, mass=mass,
        diaginertia=[mass*(x*x+y*y)/12 for x, y in ((b,c),(a,c),(a,b))])
