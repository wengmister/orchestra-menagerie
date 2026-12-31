"""Compare the training strings with the full strings under the same finger and bow.

    python benchmarks/training_strings.py                # tables in docs/training_strings.md
    python benchmarks/training_strings.py --warp 2048    # speed in MuJoCo Warp, needs a GPU
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import time

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie._data import MODELS
from orchestra_menagerie.generator import xml
from orchestra_menagerie.generator.bowed import Layout, TRAINING_DT, transverse
from orchestra_menagerie.generator.strings import courses

NAMES = ("violin", "viola", "cello", "double_bass")
SEMITONES = (1, 2, 3, 5, 7, 12)
HAIR = {"violin": 1., "viola": 1.2, "cello": 2., "double_bass": 3.}  # N on the string
SPEED = .4      # m/s, the bow turns round every STROKE seconds
STROKE = .3     # s
SAMPLE = .00025 # s
BALL = .0025    # m, small enough to miss the neighbouring strings


def stop(semitones):
    """Fraction of the string from the nut that raises the open note."""
    return 1-2**(-semitones/12)


def bowing_point(name, part=.5):
    """Fraction of the string. 0 is the end of the fingerboard and 1 is the bridge."""
    p = MODELS[name]
    split = p["board_mm"]/p["scale_mm"]
    return split+part*(1-split)


def instrument(name, training, *, intermediate=False):
    return mj.MjSpec.from_string(xml(name, fixed=True, training_strings=training,
                                   intermediate_strings=intermediate))


def line(spec, i, u):
    """Point on the string at rest, with the unit vectors across it."""
    nut, bridge = (spec.site(f"string{i}_{end}").pos for end in ("nut", "bridge"))
    return (1-u)*nut+u*bridge, {k: np.array(v) for k, v in transverse(nut, bridge).items()}


def pressed_by(m, d, geom):
    """Force in N of the strings on a geom, in world axes."""
    total, wrench = np.zeros(3), np.zeros(6)
    for k, c in enumerate(d.contact):
        if geom in c.geom:
            mj.mj_contactForce(m, d, k, wrench)
            total += wrench[:3] @ c.frame.reshape(3, 3)*(1 if c.geom[1] == geom else -1)
    return total


def bowed_point(m, d, name, i, part=.5):
    """Current position of a point on the bowed piece."""
    nut, bridge = (d.site(f"string{i}_{end}").xpos for end in ("nut", "bridge"))
    point = nut+bowing_point(name, part)*(bridge-nut)
    if m.nflex:
        first = m.flex_vertadr[i]
        nodes = d.flexvert_xpos[first:first+m.flex_vertnum[i]]
        return np.array([np.interp(point[0], nodes[:, 0], nodes[:, k]) for k in range(3)])
    body = m.body(f"string{i}_bowed")
    return point+d.xpos[body.id]-body.pos


def on_board(m, d, i, training):
    """Force in N with which the fingerboard holds string i."""
    if training:
        joint = m.joint(f"string{i}_stopped_down").id
        rows = (d.efc_type == mj.mjtConstraint.mjCNSTR_LIMIT_JOINT) & (d.efc_id == joint)
        return d.efc_force[rows].sum()
    total, wrench = 0., np.zeros(6)
    for k, c in enumerate(d.contact):
        if i in c.flex and m.geom(max(c.geom)).name.startswith("fingerboard"):
            mj.mj_contactForce(m, d, k, wrench)
            total += wrench[0]
    return total


def probes(name, u, training, lift=0.):
    """A guided ball above each string. Its huge mass hides the reaction, so it keeps its speed."""
    spec = instrument(name, training)
    spec.option.gravity = [0, 0, 0]
    # Keep the contact of the strings themselves and add only a firm grip.
    contact = (dict(solref=[4*TRAINING_DT, 1], solimp=[.99, .999, .001, .5, 2]) if training else
               dict(solref=[.0001, 1], solimp=[.9999, .9999, .00001, .5, 2]))
    axes = []
    for i, s in enumerate(courses(name, MODELS[name])):
        point, across = line(spec, i, u)
        axes.append(across)
        body = spec.worldbody.add_body(name=f"probe{i}", pos=point-across["down"]*(BALL+s.radius+lift))
        for axis, vector in across.items():
            body.add_joint(name=f"probe{i}_{axis}", type=mj.mjtJoint.mjJNT_SLIDE, axis=vector)
        body.add_geom(name=f"probe{i}", type=mj.mjtGeom.mjGEOM_SPHERE, size=[BALL, 0, 0], mass=1e5,
                      conaffinity=2, priority=5, friction=[5, .001, .0001], **contact)
    m = spec.compile()
    return m, mj.MjData(m), axes


def glide(m, d, axes, axis, distance, training, position=None):
    """Move all probes slowly along one axis.

    Returns travel in m, force and board force in N per string. `position` gives the travel of
    string i. The default is that of its probe.
    """
    speed = .002 if training else .01  # the training strings have more damping
    d.qvel[:] = 0
    for i in range(4):
        d.joint(f"probe{i}_{axis}").qvel[0] = speed
    position = position or (lambda i: d.joint(f"probe{i}_{axis}").qpos[0])
    rows = []
    ticks = max(1, round(SAMPLE/m.opt.timestep))
    for _ in range(round(distance/speed/m.opt.timestep/ticks)):
        mj.mj_step(m, d, nstep=ticks)
        rows.append([(position(i), -pressed_by(m, d, m.geom(f"probe{i}").id) @ axes[i][axis],
                      on_board(m, d, i, training)) for i in range(4)])
        if min(board for *_, board in rows[-1]) > 0:
            break  # every string is stopped
    assert not d.warning.number.any()
    return np.array(rows).transpose(1, 2, 0)


def closing(name, semitones, training):
    """Press a fingertip down from the height of the resting full string.

    Returns, for each string, the travel in m at first touch, and the travel and force in N just
    before the string meets the board.
    """
    lift = .003 if training else 0.  # the training strings rest higher near the nut
    depth = .001*max(MODELS[name]["action_mm"])+lift
    rows = []
    for travel, force, board in glide(*probes(name, stop(semitones), training, lift), "down", depth, training):
        last = np.flatnonzero(board > 0)[0]-1
        rows.append((travel[np.flatnonzero(force > 0)[0]]-lift, travel[last]-lift, force[last]))
    return np.array(rows)


def stiffness(name, part, axis, training):
    """N/m at a point of the bowed piece. Pressing includes the give of the contact.

    Sideways, the ball drags the string by friction as a bow does. Friction creeps in the
    simulation, so the displacement is that of the string rather than the ball.
    """
    m, d, axes = probes(name, bowing_point(name, part), training)
    curves = glide(m, d, axes, "down", .0006, training)
    if axis == "side":
        rest = [bowed_point(m, d, name, i, part) for i in range(4)]
        curves = glide(m, d, axes, "side", .0006, training,
                       lambda i: (bowed_point(m, d, name, i, part)-rest[i]) @ axes[i]["side"])
    return np.array([np.polyfit(travel[travel > .0002], force[travel > .0002], 1)[0] for travel, force, _ in curves])


def escape(name, i, share, training, semitones=2, speed=.03):
    """Sideways travel in m of a pressing fingertip when the string first leaves the board.

    The finger presses with `share` times the force that closes the full string.
    """
    spec = instrument(name, training)
    strings = courses(name, MODELS[name])
    layout = Layout(MODELS[name], strings)
    u = stop(semitones)
    point, across = line(spec, i, u)
    finger = spec.worldbody.add_body(name="finger", pos=point+[0, 0, strings[i].radius+.0051], gravcomp=1)
    finger.add_joint(name="down", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1], damping=5)
    finger.add_joint(name="side", type=mj.mjtJoint.mjJNT_SLIDE, axis=across["side"])
    finger.add_geom(name="finger", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.005, 0, 0], mass=.02)
    servo = spec.add_actuator(name="side", target="side", trntype=mj.mjtTrn.mjTRN_JOINT)
    servo.set_to_position(kp=20000, kv=60)
    m = spec.compile()
    d = mj.MjData(m)
    gap = layout.gap(i, u*layout.lines[i][1][0]/layout.board)
    d.qfrc_applied[m.joint("down").dofadr[0]] = share*strings[i].stiffness(u)*gap
    ticks = round(.001/m.opt.timestep)
    mj.mj_step(m, d, nstep=200*ticks)
    assert on_board(m, d, i, training) > 0
    for t in range(300):
        d.ctrl[0] = .001*t*speed
        mj.mj_step(m, d, nstep=ticks)
        if on_board(m, d, i, training) == 0:
            break
    return d.joint("side").qpos[0]


def player(name, i, semitones, training, press=1., drop=0., *, intermediate=False):
    """One stop held by a fingertip and a guided bow on the same string.

    The finger presses with 1.5 times the force that closes the full string. Springs hold it
    sideways. The hand presses the hair on the string through a spring and damper, with
    `press` times the usual force, from `drop` metres above it.
    """
    p, strings = MODELS[name], courses(name, MODELS[name])
    spec = instrument(name, training, intermediate=intermediate)
    u = stop(semitones)
    point, across = line(spec, i, u)
    layout = Layout(p, strings)
    load = 1.5*strings[i].stiffness(u)*layout.gap(i, u*layout.lines[i][1][0]/layout.board)
    finger = spec.worldbody.add_body(name="finger", pos=point+[0, 0, strings[i].radius+.0051], gravcomp=1)
    for label, axis, k, c in (("down", [0, 0, -1], 0, 5), ("along", [1, 0, 0], 2000, 12), ("side", [0, 1, 0], 2000, 12)):
        finger.add_joint(name=f"finger_{label}", type=mj.mjtJoint.mjJNT_SLIDE, axis=axis, stiffness=k, damping=c)
    finger.add_geom(name="finger", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.005, 0, 0], mass=.02)

    bow = om.get(f"{name}_bow").spec()
    bow.option = spec.option  # one time step for the whole scene
    bow.delete(bow.joint("root"))
    pt, _ = line(spec, i, bowing_point(name))
    # Lay the hair on the string, tangent to the crown.
    angle = -np.arcsin(pt[1]*1000/p["crown_radii_mm"][1])
    along, up = np.array([0, np.cos(angle), np.sin(angle)]), np.array([0, -np.sin(angle), np.cos(angle)])
    hair = bow.geom("hair")
    pos = pt-along*hair.pos[1]+up*(hair.size[2]+hair.margin-hair.pos[2]+strings[i].radius+.0001)
    holder = spec.worldbody.add_body(name="holder", pos=pos, quat=[np.cos(angle/2), np.sin(angle/2), 0, 0])
    holder.add_joint(name="stroke", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 1, 0])
    holder.add_joint(name="press", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1], stiffness=200, damping=5)
    holder.gravcomp = 1
    holder.mass, holder.inertia = 1e-6, [1e-9]*3
    spec.attach(bow, prefix="bow/", frame=holder.add_frame())
    spec.body(f"bow/{name}_bow").gravcomp = 1
    servo = spec.add_actuator(name="stroke", target="stroke", trntype=mj.mjtTrn.mjTRN_JOINT)
    servo.set_to_velocity(kv=200)
    m = spec.compile()
    d = mj.MjData(m)
    d.qfrc_applied[m.joint("finger_down").dofadr[0]] = load
    d.qfrc_applied[m.joint("press").dofadr[0]] = press*HAIR[name]
    d.joint("press").qpos[0] = -drop
    return m, d, load


def hair_height(m, d, name, i):
    """Height in m of the middle of the hair above the axis of string i at the bowing point."""
    hair = m.geom("bow/hair").id
    return d.geom_xmat[hair].reshape(3, 3)[:, 2] @ (d.geom_xpos[hair]-bowed_point(m, d, name, i))


def play(name, i, semitones, training, press=1., drop=0., speed=SPEED, seconds=.6,
         *, intermediate=False):
    """Stroke back and forth over a stopped string. Averages leave out the first 0.3 s."""
    m, d, load = player(name, i, semitones, training, press, drop, intermediate=intermediate)
    tip, hair = m.geom("finger").id, m.geom("bow/hair").id
    ticks = max(1, round(SAMPLE/m.opt.timestep))
    rows = []
    for _ in range(round(seconds/(ticks*m.opt.timestep))):
        d.ctrl[0] = speed*np.clip(1.5*np.sin(np.pi*d.time/STROKE), -1, 1)
        mj.mj_step(m, d, nstep=ticks)
        rows.append((d.time, np.linalg.norm(pressed_by(m, d, hair)), pressed_by(m, d, tip)[2],
                     on_board(m, d, i, training), hair_height(m, d, name, i),
                     d.geom_xpos[tip, 2]))
    t, hair, finger, board, height, fingertip = np.array(rows).T
    peak_hair = hair.max()  # Include the initial impact, even for the drop test.
    use = t > .3
    hair, finger, board, height, fingertip = (x[use] for x in (hair, finger, board, height, fingertip))
    return dict(stable=not d.warning.number.any() and bool(np.isfinite(d.qpos).all()),
                on_top=height[-len(height)//3:].mean() > 0, load=load, hair=hair.mean(), peak_hair=peak_hair,
                ripple=hair.std()/max(hair.mean(), 1e-9), contact=(hair > 0).mean(), finger=finger.mean(),
                board=board.mean(), stopped=(board > 0).mean(), fingertip=fingertip.mean())


def table(head, rows):
    print("\n| "+" | ".join(head)+" |\n| --- "+"| ---: "*(len(head)-1)+"|")
    for row in rows:
        print("| "+" | ".join(row)+" |")
    print(flush=True)


def label(name):
    return om.get(name).display_name


def spread(values, digits=1, unit=""):
    low, high = np.min(values), np.max(values)
    return f"{low:.{digits}f} to {high:.{digits}f}{unit}"


def percent(training, full):
    return f"{100*(training/full-1).min():+.0f} to {100*(training/full-1).max():+.0f}%"


def agreement(workers):
    parts, stops = (.25, .5, .75), (2, 7)
    rough = {"2.5 times the force": dict(press=2.5), "dropped from 5 mm": dict(drop=.005)}
    with ProcessPoolExecutor(workers) as pool:
        plays = {(n, i, s, t): pool.submit(play, n, i, s, t)
                 for t in (0, 1) for n in NAMES for i in range(4) for s in stops}
        tough = {(n, i, case, t): pool.submit(play, n, i, 5, t, **how)
                 for t in (0, 1) for n in NAMES for i in range(4) for case, how in rough.items()}
        close = {(n, s, t): pool.submit(closing, n, s, t) for t in (0, 1) for n in NAMES for s in SEMITONES}
        stiff = {(n, p, a, t): pool.submit(stiffness, n, p, a, t)
                 for t in (0, 1) for n in NAMES for p in parts for a in ("down", "side")}
        leave = {(n, i, share, t): pool.submit(escape, n, i, share, t)
                 for t in (0, 1) for n in NAMES for i in range(4) for share in (1.5, 3)}
        leave, plays, tough, close, stiff = ({k: v.result() for k, v in jobs.items()} for jobs in (leave, plays, tough, close, stiff))

    touch, travel, force = ({k: v[:, j]*scale for k, v in close.items()} for j, scale in enumerate((1000, 1000, 1)))
    print("## Finger force that brings a string to the board, by semitones above the open string")
    table(("Full strings, N", *map(str, SEMITONES)),
          [(label(n), *(", ".join(f"{f:.1f}" for f in force[n, s, 0]) for s in SEMITONES)) for n in NAMES])
    table(("Error of the training strings", *map(str, SEMITONES)),
          [(label(n), *(percent(force[n, s, 1], force[n, s, 0]) for s in SEMITONES)) for n in NAMES])
    print("## Fingertip height, training less full, mm")
    for title, height in (("First touch", touch), ("String on the board", travel)):
        table((title, *map(str, SEMITONES)),
              [(label(n), *(spread(height[n, s, 0]-height[n, s, 1]) for s in SEMITONES)) for n in NAMES])

    print("## Stiffness where the bow plays")
    table(("Error of the training strings", "Full, halfway, N/m",
           *(f"{where}, {a}" for where in ("near the board", "halfway", "near the bridge") for a in ("down", "sideways"))),
          [(label(n), spread(np.r_[stiff[n, .5, "down", 0], stiff[n, .5, "side", 0]], 0),
            *(percent(stiff[n, p, a, 1], stiff[n, p, a, 0]) for p in parts for a in ("down", "side")))
           for n in NAMES])

    print("## A finger holds 2 or 7 semitones on each string while the bow strokes")
    keys = (("hair", "Hair force, N", 2), ("contact", "Hair on the string", 2), ("ripple", "Ripple of the hair force", 2),
            ("board", "Force on the board, N", 1), ("stopped", "String on the board", 2))
    rows = []
    for n in NAMES:
        for t in (0, 1):
            runs = [plays[n, i, s, t] for i in range(4) for s in stops]
            assert all(r["stable"] and r["on_top"] for r in runs), (n, t)
            rows.append((f"{label(n)}, {'training' if t else 'full'}", *(spread([r[k] for r in runs], d) for k, _, d in keys)))
    table(("", *(title for _, title, _ in keys)), rows)
    height = [1000*(plays[n, i, s, 1]["fingertip"]-plays[n, i, s, 0]["fingertip"]) for n in NAMES for i in range(4) for s in stops]
    print(f"Fingertip height while stopped, training less full: {spread(height, 2, ' mm')}\n")

    print("## Sideways travel of a pressing finger when the string leaves the board, 2 semitones, mm")
    table(("Times the closing force", "1.5, full", "1.5, training", "3, full", "3, training"),
          [(label(n), *(spread([1000*leave[n, i, share, t] for i in range(4)]) for share in (1.5, 3) for t in (0, 1)))
           for n in NAMES])
    later = sum(leave[n, i, share, 1] > leave[n, i, share, 0] for n in NAMES for i in range(4) for share in (1.5, 3))
    print(f"The training string leaves later in {later} of 32 cases\n")

    print("## Rough strokes, strings of 16 that end up with the hair still on top")
    table(("", *rough), [("Training" if t else "Full", *(str(sum(tough[n, i, case, t]["on_top"] and tough[n, i, case, t]["stable"]
          for n in NAMES for i in range(4))) for case in rough)) for t in (0, 1)])


def speed():
    """CPU time for 10 ms of a bowed and stopped string."""
    rows = []
    for name in NAMES:
        costs = []
        for training, blocks in ((False, 5), (True, 200)):
            m, d, _ = player(name, 1, 5, training)
            ticks = round(.01/m.opt.timestep)
            mj.mj_step(m, d, nstep=5*ticks)
            d.ctrl[0] = SPEED
            start = time.perf_counter()
            mj.mj_step(m, d, nstep=blocks*ticks)
            costs.append(1000*(time.perf_counter()-start)/blocks)
        rows.append((label(name), f"{costs[0]:.0f}", f"{costs[1]:.2f}"))
    print("## CPU time for 10 ms with a finger and a bow, ms")
    table(("", "Full strings", "Training strings"), rows)


def warp(worlds, steps=600):
    """Step the bowed and stopped instrument in many MuJoCo Warp worlds."""
    import mujoco_warp as mjw
    import warp as wp
    for name in NAMES:
        m, d, _ = player(name, 1, 5, True)
        for _ in range(100):
            mj.mj_step(m, d)
        wm = mjw.put_model(m)
        wd = mjw.put_data(m, d, nworld=worlds, nconmax=32, njmax=128)
        d.ctrl[0] = SPEED
        wd.ctrl.assign(np.tile(d.ctrl, (worlds, 1)))
        with wp.ScopedCapture() as capture:
            mjw.step(wm, wd)
        wp.capture_launch(capture.graph)
        wp.synchronize()
        start = time.perf_counter()
        for _ in range(steps-1):
            wp.capture_launch(capture.graph)
        wp.synchronize()
        rate = worlds*(steps-1)/(time.perf_counter()-start)
        mj.mj_step(m, d, nstep=steps)
        q = wd.qpos.numpy()
        assert np.isfinite(q).all()
        print(f"{name}: {rate:,.0f} steps/s in {worlds} worlds, {m.nv} coordinates, "
              f"largest difference from the CPU after {steps} steps {1000*abs(q-d.qpos).max():.3f} mm", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--warp", type=int, metavar="WORLDS")
    args = parser.parse_args()
    if args.warp:
        warp(args.warp)
    else:
        speed()
        agreement(args.workers)


if __name__ == "__main__":
    main()
