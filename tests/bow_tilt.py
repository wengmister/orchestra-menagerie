"""A guided bow, tilted so that it plays on one edge of its hair."""
import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from benchmarks.training_strings import HAIR, bowing_point, line
from helpers import MODELS, courses, xml


def scene(name, i, tilt, *, sharp=False, press=2.5, drop=0., **variant):
    """The hair rests on string i with `press` times the usual force, from `drop` metres above it.

    `sharp` restores the box with sharp edges and the same outside. The hand holds the bow along
    the string with a spring of 2 N/mm.
    """
    spec = mj.MjSpec.from_string(xml(name, fixed=True, **variant))
    bow = om.get(f"{name}_bow").spec()
    bow.option = spec.option
    bow.delete(bow.joint("root"))
    hair = bow.geom("hair")
    outside = np.array(hair.size)+hair.margin
    if sharp:
        hair.size, hair.margin = outside, 0
    point, _ = line(spec, i, bowing_point(name, .6))
    lean = -np.arcsin(point[1]*1000/MODELS[name]["crown_radii_mm"][1])
    along, up = np.array([0, np.cos(lean), np.sin(lean)]), np.array([0, -np.sin(lean), np.cos(lean)])
    c, s = np.cos(np.radians(tilt)), np.sin(np.radians(tilt))
    turn = np.stack([[1, 0, 0], along, up], 1) @ [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    edge = np.array(hair.pos)+[np.sign(tilt)*outside[0], 0, -outside[2]]
    quat = np.empty(4)
    mj.mju_mat2Quat(quat, turn.ravel())
    holder = spec.worldbody.add_body(name="holder", gravcomp=1, mass=1e-6, inertia=[1e-9]*3,
                                     pos=point+up*(courses(name, MODELS[name])[i].radius+.0001)-turn @ edge)
    for label, axis, k, damping in (("stroke", along, 0, 0), ("press", -up, 200, 5), ("along", [1, 0, 0], 2000, 12)):
        holder.add_joint(name=label, type=mj.mjtJoint.mjJNT_SLIDE, axis=axis, stiffness=k, damping=damping)
    spec.attach(bow, prefix="bow/", frame=holder.add_frame(quat=quat))
    spec.body(f"bow/{name}_bow").gravcomp = 1
    spec.add_actuator(name="stroke", target="stroke", trntype=mj.mjtTrn.mjTRN_JOINT).set_to_velocity(kv=200)
    m = spec.compile()
    d = mj.MjData(m)
    d.qfrc_applied[m.joint("press").dofadr[0]] = press*HAIR[name]
    d.joint("press").qpos[0] = -drop
    return m, d, up


def play(*args, seconds=.3, speed=.4, **kwargs):
    """Stroke back and forth and read the force of the string on the hair at every step.

    Returns its largest part along the string, its mean across it and the share of time in contact,
    the last two after a fifth of the time.
    """
    m, d, up = scene(*args, **kwargs)
    hair, wrench = m.geom("bow/hair").id, np.zeros(6)
    force = np.zeros((round(seconds/m.opt.timestep), 3))
    for row in force:
        d.ctrl[0] = speed*np.clip(1.5*np.sin(np.pi*d.time/.15), -1, 1)
        mj.mj_step(m, d)
        for k, contact in enumerate(d.contact):
            if hair in contact.geom:
                mj.mj_contactForce(m, d, k, wrench)
                row += wrench[:3] @ contact.frame.reshape(3, 3)*(1 if contact.geom[1] == hair else -1)
    assert not d.warning.number.any()
    late = force[len(force)//5:]
    return abs(force[:, 0]).max(), (late @ up).mean(), late.any(1).mean()


if __name__ == "__main__":
    TRANSVERSE = dict(longitudinal=False)
    cases = [("violin", 3, tilt, dict(press=press, drop=drop, **TRANSVERSE))
             for tilt in (0, 15, 30) for press, drop in ((1., .003), (2.5, 0.), (2.5, .003))]
    cases += [(name, 3, 15, dict(drop=.003, **TRANSVERSE)) for name in ("viola", "cello", "double_bass")]
    cases += [("violin", 3, 15, dict(press=5., drop=.005, intermediate_strings=True))]
    for name, i, tilt, how in cases:
        rows = [play(name, i, tilt, sharp=sharp, **how) for sharp in (True, False)]
        print(name, tilt, how, *(f"{label} {a:.1f} -> {b:.1f}" if j == 0 else f"{label} {a:.3f} -> {b:.3f}" for j, (label, a, b) in
                                 enumerate(zip(("along N", "across N", "contact"), *rows))), flush=True)
