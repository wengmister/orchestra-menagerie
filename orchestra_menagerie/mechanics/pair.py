"""Minimal collision model for two adjacent string elements and one board mesh."""
from copy import copy
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from .. import get


def source_tree(name):
    return ET.parse(get(name).xml()).getroot()


def local_pair(m, vertex, g, source):
    """Build a private collision workspace for one interior vertex and one mesh."""
    if not 0 <= vertex < 108:
        raise ValueError("Expected a catalog string node")
    i, k = divmod(vertex, 27)
    board = m.geom(g).name
    if not board.startswith("fingerboard"):
        raise ValueError("Expected a fingerboard mesh")
    root = ET.Element("mujoco")
    for e in source:
        if e.tag in ("compiler","option","worldbody","deformable","asset"):
            root.append(copy(e))
    string = f"string{i}"
    nodes = [f"{string}_{j}" for j in range(k, k+3)]
    body = root.find("worldbody/body")
    body = copy(body)
    root.find("worldbody")[0] = body
    body[:] = [e for e in body if e.tag == "inertial" or e.get("name") in nodes+[board]]
    # End vertices are positioned explicitly from the parent state. Only
    # the three central slides and the solver's cost coordinate are dynamic.
    for index, child in enumerate(body):
        if child.tag == "body":
            child = copy(child)
            body[index] = child
            if child.get("name") != nodes[1]:
                child[:] = [e for e in child if e.tag != "joint"]
            else:
                ET.SubElement(child, "joint", type="slide", axis="1 0 0", armature="1.")
    asset = root.find("asset")
    asset[:] = [e for e in asset if e.get("name") == board]
    deform = root.find("deformable")
    deform[:] = [e for e in deform if e.get("name") == string]
    deform[0] = copy(deform[0])
    deform[0].set("body", " ".join(nodes))
    deform[0].set("element", "0 1 1 2")
    model = mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
    if (model.nv != 4 or model.nM != 10 or model.nbody != 5 or model.ngeom != 1
            or not np.array_equal(model.M_rowadr, [0, 1, 3, 6])
            or not np.array_equal(model.M_rownnz, [1, 2, 3, 4])
            or [model.body(b).name for b in range(2,5)] != nodes
            or not np.array_equal(model.jnt_axis[:3], m.jnt_axis[1+3*vertex:4+3*vertex])):
        raise ValueError("Invalid local contact topology")
    # The local model has just two edges. Test them both directly.
    model.opt.disableflags |= mj.mjtDisableBit.mjDSBL_MIDPHASE
    model.stat.meaninertia = m.stat.meaninertia
    for b in range(1, 5):
        model.body_invweight0[b] = m.body(model.body(b).name).invweight0
    data = mj.MjData(model)
    mj.mj_forward(model, data)
    return model, data
