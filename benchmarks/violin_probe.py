"""A rigid-tip control for the compliant finger in violin_transfer.py."""
from copy import copy
from typing import NamedTuple

import mujoco as mj
import numpy as np

from orchestra_menagerie._data import MODELS
from orchestra_menagerie.generator.bowed import transverse
from orchestra_menagerie.generator.strings import courses


class _Window(NamedTuple):
    down: np.ndarray
    along: np.ndarray
    load: np.ndarray
    force: np.ndarray
    slip: np.ndarray
    contact: np.ndarray
    residual_sq: np.ndarray


def _material(model, data, points, along):
    """Track fixed material points, interpolating inside each undeformed span."""
    if model.nflex:
        nodes = model.flex_vertbodyid.reshape(4, -1)
        # Project the nodes relative to each requested point. Only the two
        # bracketing nodes contribute, even if contact later slides past them.
        x = np.einsum("ijk,ik->ij", data.xpos[nodes]-points[:, None], along)
        weights = np.zeros_like(x)
        for row, w in zip(x, weights):
            j = row.searchsorted(0.)-1
            w[j] = row[j+1]/(row[j+1]-row[j])
            w[j+1] = 1.-w[j]
    else:
        # Each training piece translates as a whole.
        nodes = np.array([[model.body(f"string{i}_stopped").id] for i in range(4)])
        weights = np.ones((4, 1))
    rest = data.xpos[nodes]

    def displacement(state):
        return np.einsum("ij,ijk->ik", weights, state.xpos[nodes]-rest)

    return displacement


def _slip(state, tips, along, flexible):
    """Load-weighted axial slip speed. A node can have two loaded contacts."""
    slip = np.zeros(4)
    load = np.zeros(4)
    for c in state.contact:
        k = c.efc_address
        if k < 0 or state.efc_force[k] <= 0:
            continue
        side = 0 if c.geom[0] in tips else 1
        string, expected = tips.get(c.geom[side], (None, None))
        other = c.flex[1-side] if flexible else c.geom[1-side]
        if other != expected or c.dim != 3:
            raise ArithmeticError("Unexpected loaded probe contact")
        tangent = c.frame.reshape(3, 3)[1:] @ along[string]
        slip[string] += state.efc_force[k] * abs(state.efc_vel[k+1:k+3] @ tangent)
        load[string] += state.efc_force[k]
    return np.divide(slip, load, where=load > 0, out=slip), load > 0


def probes(spec, fraction):
    """Add guided tips to a fresh fixed violin spec. Return lists in G, D, A, E order.

    Apply identical commands every millisecond with gravity off. Average the
    final 10 samples of each stage. Compliance is displacement per measured
    reaction over those windows, including settling and contact effects.
    """
    if not 0 < fraction < 1:
        raise ValueError("Probe must lie inside the speaking length")
    spec.option.gravity[:] = 0.
    axes, points = [], []
    for i, s in enumerate(courses("violin", MODELS["violin"])):
        a, b = (spec.site(f"string{i}_{end}").pos.copy() for end in ("nut", "bridge"))
        down = np.array(transverse(a, b)["down"])
        along = (b-a)/s.length
        axes.append([down, along])
        point = a + fraction*(b-a)
        points.append(point)
        # Radius 2.5 mm, initially 1 mm clear of the full string.
        tip = spec.worldbody.add_body(name=f"tip{i}", pos=point-down*(s.radius+.0035))
        for axis, vector, k in (("down", down, 0.), ("along", along, 1000.)):
            tip.add_joint(name=f"tip{i}_{axis}", type=mj.mjtJoint.mjJNT_SLIDE,
                          axis=vector, damping=3., stiffness=k)
        tip.add_geom(name=f"tip{i}", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.0025, 0, 0], mass=.002)
    m = spec.compile()
    d = mj.MjData(m)
    mj.mj_forward(m, d)
    if d.ncon:
        raise ValueError("Probe starts in contact")
    ticks = round(.001/m.opt.timestep)
    if abs(ticks*m.opt.timestep-.001) > 1.e-12 or m.opt.cone != mj.mjtCone.mjCONE_ELLIPTIC:
        raise ValueError("Expected integral substeps and elliptic friction")
    axes = np.asarray(axes)
    displacement = _material(m, d, np.asarray(points), axes[:, 1])
    tips = {m.geom(f"tip{i}").id: (i, i if m.nflex else m.geom(f"string{i}_stopped").id)
            for i in range(4)}
    down, along = [[m.joint(f"tip{i}_{axis}").dofadr[0] for i in range(4)]
                   for axis in ("down", "along")]

    def run(state, normal, targets):
        rows = []
        for x in targets:
            state.qfrc_applied[down] = normal
            # Together with the joint spring, this exerts 1000*(x - q) N.
            state.qfrc_applied[along] = 1000.*x
            mj.mj_step(m, state, nstep=ticks)
            mj.mj_forward(m, state)
            delta = displacement(state)
            vertical, axial = np.einsum("ijk,ik->ji", axes, delta)
            slip, contact = _slip(state, tips, axes[:, 1], m.nflex)
            # Only contacts constrain the two slides of each sphere. Their
            # negative reactions give total forces on the string in these axes.
            rows.append([vertical, axial, -state.qfrc_constraint[down],
                         -state.qfrc_constraint[along], slip, contact, (delta**2).sum(axis=1)])
        if state.warning.number.any() or not np.isfinite(rows).all():
            raise ArithmeticError("Unstable rigid probe")
        return _Window(*np.mean(rows[-10:], axis=0))

    light = run(d, .2, np.zeros(45))
    press = run(d, .4, np.zeros(30))

    def direction(sign):
        trial = copy(d)
        pull = run(trial, .4, np.full(25, sign*50.e-6))
        # Advance the spring support at 50 mm/s. Hold it there while lifting.
        targets = sign*50.e-6*np.arange(2, 27)
        slide = run(trial, .4, targets)
        lift = run(trial, -.2, np.full(25, targets[-1]))
        return pull, slide, lift

    # Fork after pressing. Opposite pulls cancel the axial shift due to preload.
    left, right = direction(-1), direction(1)
    motion = _Window(*np.subtract(press, light))
    pull, slide, _ = (_Window(*row) for row in .5*np.subtract(right, left))
    small, large, released = (_Window(*row) for row in np.mean([left, right], axis=0))
    if (np.any(motion.load < .1) or np.any(pull.force < .01)
            or any(np.any(stage.contact < 1) for stage in (light, press, small))):
        raise ArithmeticError("Too little contact for a compliance estimate")
    if np.any(large.contact == 0) or np.any(released.contact > 0):
        raise ArithmeticError("Expected sliding contact followed by release")
    metrics = dict(normal_mm_N=1.e3*motion.down/motion.load, axial_um_N=1.e6*pull.along/pull.force,
                   pull_mN=1.e3*pull.force, slide_mN=1.e3*slide.force,
                   pull_slip_mm_s=1.e3*small.slip, slide_slip_mm_s=1.e3*large.slip/large.contact,
                   slide_contact_fraction=large.contact, release_um=1.e6*np.sqrt(released.residual_sq))
    return {key: values.tolist() for key, values in metrics.items()}
