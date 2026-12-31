"""Roll a compliant fingertip over the violin A string and listen to the result.

    python benchmarks/violin_vibrato.py --case roll --out build/vibrato

See docs/vibrato.md for contact geometry, sources and comparison limits.
"""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import wave

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie._data import MODELS
from orchestra_menagerie.audio import AcousticInstrument, BowContact, FingerContact, FS
from orchestra_menagerie.mechanics import StringSensor
from orchestra_menagerie.generator import xml
from orchestra_menagerie.generator.bowed import DT as TRANSVERSE_STEP, GRID, STRING_STEP, Layout
from orchestra_menagerie.generator.strings import courses

COURSE = courses("violin", MODELS["violin"])[2]
SPANS = np.diff(GRID) * COURSE.length
DT = .001
RADIUS = .008
CLEARANCE = .003
START = 400  # ms to press, start bowing and establish the gesture
WEIGHTS = np.array([.5, .25, .25])
PAD_CLASS = "violin_string_pad"


# Incremental stiffness dF/dc = B + M*F in SI units. See docs/vibrato.md.
B = 190.  # N/m
M = 2100.  # 1/m


@dataclass(frozen=True)
class Gesture:
    rate: float = 5.2       # Hz, imposed motion of the backing
    stroke: float = .0036   # m either side of centre
    angle: float = .36      # radians either side of upright
    depth: float = .00265   # m, equivalent linear preload depth below the board
    stop: float = .081525   # m along A from nut
    friction: float = .75
    shear: float = 1480.    # N/m, total
    normal: float = 1328.   # N/m, total linear reference
    tilt: float = 1.        # degrees into the board toward the bridge
    nonlinear: bool = True
    rigidity: float = COURSE.rigidity  # N, incremental axial stiffness times test length
    step: float = STRING_STEP["violin"]  # s, physics step
    updates: int = 5       # backing and spring updates per sensor interval


CASES = {
    "steady": Gesture(rate=0.),
    "roll": Gesture(),
    "slide": Gesture(angle=0.),
    "level": Gesture(tilt=0.),
    "linear": Gesture(nonlinear=False),
    "transverse": Gesture(rigidity=0.),
    "light": Gesture(depth=.00235),
    "lighter": Gesture(depth=.00195),
    "stiffer": Gesture(rigidity=7470.*.438),
    "refined": Gesture(step=.5e-6),
    "legacy": Gesture(stroke=.0038, depth=.0028, tilt=0., nonlinear=False,
                      rigidity=0., step=TRANSVERSE_STEP, updates=1),
    "slick": Gesture(friction=.05),
    "soft": Gesture(shear=380.),
    "firm": Gesture(shear=1480.*2**.35),
    "air": Gesture(depth=-CLEARANCE),
    "offset": Gesture(stop=.083525),
    "slow": Gesture(rate=4.5),
    "fast": Gesture(rate=6.),
}


def rig(g, *, spec=None):
    """Three independent sprung contact elements on a common moving support."""
    # Only the transverse and legacy cases turn off longitudinal motion.
    if spec is None:
        spec = (om.get("violin").spec() if g.rigidity else
                mj.MjSpec.from_string(xml("violin", longitudinal=False)))
    elif g.rigidity != COURSE.rigidity:
        raise ValueError("Material controls require the catalog rig")
    spec.delete(spec.joint("root"))
    p = MODELS["violin"]
    layout = Layout(p, courses("violin", p))
    nut, bridge = map(np.array, layout.lines[2])
    along = (bridge - nut) / layout.scale
    spec.option.timestep = g.step
    if g.rigidity and g.rigidity != COURSE.rigidity:
        # Only the sensitivity run changes the A string's material.
        for j, h in enumerate(SPANS):
            span = spec.tendon(f"string2_span_{j}")
            span.stiffness[0] = g.rigidity/h
            span.springlength[1] = h*(1-COURSE.tension/g.rigidity)
    side = np.cross([0, 0, 1], along)
    side /= np.linalg.norm(side)
    down = np.cross(side, along)
    axes = np.array([along, side, down])
    section = np.array(layout.section(g.stop * along[0] / layout.board))
    # The centre element rides the flex. The two flanks span the fingerboard.
    # Separate collision masks let the string indent the centre of the pad.
    pad = spec.find_default(PAD_CLASS)
    for i, (offset, weight) in enumerate(zip((0., -.002, .002), WEIGHTS)):
        center = section[3] + offset * side
        center[2] = np.interp(center[1], section[:, 1], section[:, 2])
        body = spec.worldbody.add_body(name=f"skin{i}", gravcomp=1.,
                                       pos=center - (RADIUS + CLEARANCE) * down)
        for axis, label, k, b in ((along, "shear", g.shear, 1.78), (down, "press", g.normal, 3.)):
            body.add_joint(name=f"{label}{i}", type=mj.mjtJoint.mjJNT_SLIDE,
                           axis=axis, stiffness=weight*k, damping=weight*b)
        body.add_joint(name=f"roll{i}", type=mj.mjtJoint.mjJNT_HINGE, axis=side,
                       stiffness=weight*.8, damping=weight*.0004)
        contact = (dict(default=pad) if i == 0 and pad is not None else
                   dict(priority=5, solref=[.00015, 1.], solimp=[.99, .999, .0001, .5, 2.]))
        body.add_geom(name=f"tip{i}", type=mj.mjtGeom.mjGEOM_SPHERE, size=[RADIUS, 0, 0],
                      mass=.002*weight, contype=8, conaffinity=2 if i == 0 else 4,
                      friction=[g.friction, .001, .0001], **contact)
    stopped = spec.geom("string2_stopped")
    if stopped is not None:
        # Only the centre can touch the training capsule. The two flanks
        # still ride the board and must not drag the stopped piece.
        spec.geom("tip0").contype = 16
        stopped.conaffinity |= 16
    model = spec.compile()
    joints = [model.joint(f"{label}{i}").id for i in range(3)
              for label in ("shear", "press", "roll")]
    return model, axes, nut, np.array(joints)


def sense(model, data, axes, nut):
    """Report force on the instrument. Axes point to bridge, toward E and down."""
    board = np.zeros(3)
    tip = np.zeros(3)
    weight = location = slip = signed_slip = traction = 0.
    wrench = np.empty(6)
    for j, c in enumerate(data.contact):
        if c.efc_address < 0:
            continue
        a, b = [model.geom(index).name if index >= 0 else
                mj.mj_id2name(model, mj.mjtObj.mjOBJ_FLEX, flex)
                for index, flex in zip(c.geom, c.flex)]
        mj.mj_contactForce(model, data, j, wrench)
        if wrench[0] <= 0:
            continue
        # MuJoCo gives force on side 1 in the contact frame. Use the same
        # instant for forces and relative velocities, including angular motion.
        frame = c.frame.reshape(3, 3)
        force = axes @ (wrench[:3] @ frame)
        if a.startswith("tip") or b.startswith("tip"):
            tip += force if a.startswith("tip") else -force
        if a.startswith("fingerboard") or b.startswith("fingerboard"):
            board += force if b.startswith("fingerboard") else -force
        elif {a, b} == {"tip0", "string2"} or {a, b} == {"tip0", "string2_stopped"}:
            weight += wrench[0]
            location += wrench[0] * ((c.pos - nut) @ axes[0])
            tangent = frame[1:] @ axes[0]
            traction += (1 if a == "tip0" else -1) * (wrench[1:3] @ tangent)
            # Elliptic friction cone. Average magnitudes so opposite slips
            # on either side of a flex node cannot cancel.
            if c.dim != 3:
                raise ArithmeticError("Expected normal and two friction constraints")
            start = c.efc_address + 1
            velocity = data.efc_vel[start:start+2] @ tangent
            slip += wrench[0] * abs(velocity)
            # Constraint velocity is side 1 relative to side 0. Positive
            # means the pad surface travels toward the bridge over the string.
            signed_slip += wrench[0] * (velocity if b == "tip0" else -velocity)
        else:
            raise ArithmeticError(f"Unexpected loaded contact {a}, {b}")
    if weight:
        location /= weight
        slip /= weight
        signed_slip /= weight
    return (*board, *tip, weight, location, traction, slip, signed_slip)


def pad_springs(compression):
    """Element forces and local slopes of the measured exponential loading curve."""
    force = WEIGHTS * B * np.expm1(M*compression) / M
    return force, WEIGHTS*B + M*force


def backing_depth(g):
    """Match nominal total preload, accounting for the string under the centre."""
    if not g.nonlinear or g.depth < 0:
        return g.depth
    offsets = np.array([2*COURSE.radius, 0., 0.])
    load = g.normal * (g.depth + WEIGHTS @ offsets)
    return (np.log1p(M*load/B) - np.log(WEIGHTS @ np.exp(M*offsets))) / M


COLUMNS = ("time_s", "drive_m", "drive_rad", "pad_m", "pad_rad", "compression_m",
           "board_along_N", "board_across_N", "board_down_N",
           "tip_along_N", "tip_across_N", "tip_down_N",
           "string_normal_N", "stop_m", "string_shear_N", "slip_m_s", "signed_slip_m_s",
           "flank1_m", "flank2_m", "axial_m", "bridge_tension_N", "sound_stop_m")


def sampler(g, *, spec=None, motion=None, period=DT):
    """Build the rig once. Advance one sensor period per call (normally 1 ms)."""
    model, axes, nut, joints = rig(g, spec=spec)
    drive = model.jnt_dofadr[joints]
    pad_positions = model.jnt_qposadr[joints[:3]]
    stiffness = model.jnt_stiffness[joints].reshape(3, 3)
    data = mj.MjData(model)
    interval = period / g.updates
    ticks = round(interval / model.opt.timestep)
    if (not np.isclose(ticks * model.opt.timestep, interval) or
            model.opt.cone != mj.mjtCone.mjCONE_ELLIPTIC):
        raise RuntimeError("Expected integral substeps and elliptic friction")
    sensor = StringSensor(model, 2) if g.rigidity and model.nflex else None
    normals = joints[1::3]
    normal_pos = model.jnt_qposadr[normals]
    target = backing_depth(g)
    slope = np.tan(np.radians(g.tilt))

    def sample(i):
        if i == 0 and data.time:
            # Reuse the compiled rig for another episode. Reset the nonlinear
            # springs too, since their tangent stiffness lives on the model.
            mj.mj_resetData(model, data)
            model.jnt_stiffness[joints] = stiffness.ravel()
        for j in range(i*g.updates, (i+1)*g.updates):
            t = (j + .5) * interval
            press = .5 - .5*np.cos(np.pi * (t/.12)) if t < .12 else 1.
            if motion is None:
                ramp = .5 - .5*np.cos(np.pi * max((t-.2)/.15, 0.)) if t < .35 else 1.
                s = np.sin(2*np.pi*g.rate*(t-.2)) * ramp
                x, angle = g.stroke*s, g.angle*s
            else:
                x, angle = motion(t)
            depth = (CLEARANCE + target)*press + slope*x
            data.qfrc_applied[drive] = (stiffness * [x, depth, angle]).ravel()
            if g.nonlinear:
                # Re-centre the tangent spring on the current deformation. MuJoCo
                # evaluates its restoring force at every physics step between updates.
                z = data.qpos[normal_pos]
                force, tangent = pad_springs(depth-z)
                model.jnt_stiffness[normals] = tangent
                data.qfrc_applied[drive[1::3]] = force + tangent*z
            mj.mj_step(model, data, nstep=ticks)
        mj.mj_forward(model, data)
        pad, inward, roll = data.qpos[pad_positions]
        forces = sense(model, data, axes, nut)
        flanks = depth - data.qpos[normal_pos[1:]]
        stop = forces[7]
        if not model.nflex:
            # The training joint limit has no mesh reaction or axial spring.
            forces = (None, None, None, *forces[3:])
            reading = (0., None, stop)
        else:
            reading = sensor.read(data, stop) if sensor else (0., COURSE.tension, stop)
        if data.warning.number.any():
            raise ArithmeticError("Unstable vibrato trial")
        return (data.time, x, angle, pad, roll, depth-inward, *forces, *flanks, *reading)

    return sample


def simulate(g, duration=2.):
    sample = sampler(g)
    rows = [sample(i) for i in range(START + round(duration / DT))]
    trace = np.array(rows, dtype=[(key, float) for key in COLUMNS])
    if not np.isfinite(trace.view(float)).all():
        raise ArithmeticError("Unstable vibrato trial")
    return trace


def sound(stream, row):
    """Render one sensor interval with the same bow for every trial."""
    bow = .22 * min(1., max(0., (row["time_s"]-.145)/.035))
    force = row["string_normal_N"]
    finger = [FingerContact(2, row["sound_stop_m"], force)] if force else []
    block = stream.step(dt=DT, bow_contacts=[BowContact(2, .19, bow, .035)],
                        finger_contacts=finger)
    return block, finger


def render(trace):
    """One continuous bow stroke. The renderer only sees measured finger contacts."""
    stream = AcousticInstrument("violin", radiation="native")
    blocks = []
    finger = []
    for row in trace:
        block, finger = sound(stream, row)
        blocks.append(block)
    blocks.append(stream.step(dt=.025, finger_contacts=finger))
    blocks.append(stream.step(dt=.2, finger_contacts=finger))
    return np.concatenate(blocks)


HOP = FS // 200


def pitch(audio):
    """Estimate fundamental frequency from the waveform every 5 ms, independent of the drive."""
    y = np.asarray(audio, dtype=float)
    size = round(.025*FS)
    frames = np.lib.stride_tricks.sliding_window_view(y, size)[::HOP]
    frames = frames - frames.mean(axis=1, keepdims=True)
    power = abs(np.fft.rfft(frames, n=2*size))**2
    lo, hi = int(FS/800), int(FS/350)
    ac = np.fft.irfft(power)[:, lo:hi+1]
    sums = np.pad(np.cumsum(frames**2, axis=1), ((0, 0), (1, 0)))
    lag = np.arange(lo, hi+1)
    energy = sums[:, size-lag] + sums[:, -1:] - sums[:, lag]
    corr = 2*ac / np.maximum(energy, 1.e-24)
    idx = corr.argmax(axis=1)
    row = np.arange(len(frames))
    bad = (idx == 0) | (idx == hi-lo) | (corr[row, idx] < .8)
    idx = idx.clip(1, hi-lo-1)
    left, mid, right = (corr[row, idx+i] for i in (-1, 0, 1))
    offset = .5*(right-left) / np.maximum(2*mid-left-right, 1.e-12)
    hz = FS / (lo + idx + offset.clip(-.5, .5))
    hz[bad] = np.nan
    return (row*HOP + size/2) / FS, hz


def modulation(hz):
    """Rate and median peak-to-peak width over complete cycles in the recorded audio."""
    if len(hz) < 2 or not np.all(np.isfinite(hz)) or np.any(hz <= 0):
        return None, None
    cents = 1200*np.log2(hz/np.median(hz))
    if np.ptp(cents) < 2.:
        return 0., float(np.ptp(cents))
    # Search 2 to 10 Hz. A long FFT interpolates the peak between bins.
    spectrum = abs(np.fft.rfft(cents*np.hanning(len(cents)), 20000))
    rate = (200 + spectrum[200:1001].argmax()) / 100.
    if rate in (2., 10.):
        return None, None
    samples = np.arange(len(hz))
    angle = 2*np.pi*rate*samples/(FS/HOP)
    basis = np.column_stack((np.sin(angle), np.cos(angle)))
    fit = basis @ np.linalg.lstsq(basis, cents, rcond=None)[0]
    if np.var(cents-fit) > .5*np.var(cents):
        return None, None
    edges = np.rint(np.arange(0., len(hz)+.01, (FS/HOP)/rate)).astype(int)
    widths = [np.ptp(cents[a:b]) for a, b in zip(edges, edges[1:])]
    if len(widths) < 3:
        return None, None
    return float(rate), float(np.median(widths))


def force_cycle(held, rate):
    """Fit each signed force at the backing frequency. Positive lag means pressure peaks later."""
    result = dict(along_cycle_N=None, down_cycle_N=None, down_lag_deg=None, correlation=None,
                  along_median_pp_N=None, down_median_pp_N=None)
    if rate <= 0 or len(held)*DT*rate < 1:
        return result
    values = np.column_stack((held["board_along_N"], held["board_down_N"]))
    angle = 2*np.pi*rate*held["time_s"]
    design = np.column_stack((np.ones_like(angle), np.cos(angle), np.sin(angle)))
    _, cosine, sine = np.linalg.lstsq(design, values, rcond=None)[0]
    swing = 2*np.hypot(cosine, sine)
    if np.min(swing) < .001:
        return result
    along, down = np.degrees(np.arctan2(sine, cosine))
    result.update(along_cycle_N=swing[0], down_cycle_N=swing[1],
                  down_lag_deg=(down-along+180.) % 360. - 180.,
                  correlation=np.corrcoef(values.T)[0, 1])
    # Use complete cycles bounded by fitted positive shear peaks. Isolated contact
    # impulses can dominate the full record's range, so keep both statistics.
    first_peak = (along/360. - held["time_s"][0]*rate) % 1.
    peaks = np.arange(first_peak, (len(held)-1)*DT*rate, 1.)
    edges = np.rint(peaks / (DT*rate)).astype(int)
    if len(edges) >= 2:
        ranges = [np.ptp(values[a:b+1], axis=0) for a, b in zip(edges, edges[1:])]
        result["along_median_pp_N"], result["down_median_pp_N"] = np.median(ranges, axis=0)
    return result


def contact_scores(trace, audio):
    """Channels common to both flexible strings and the two-piece control."""
    held = trace[START:]
    times, hz = pitch(audio[:len(trace) * (FS//1000)])
    h = hz[times >= START*DT]
    rate, width = modulation(h)
    touching = held["string_normal_N"] > 0
    continuous = bool(touching.all())
    result = dict(
        axial_pp_um=1.e6*np.ptp(held["axial_m"]),
        compression_mm=1000*held["compression_m"].mean(),
        fingertip_N=held["tip_down_N"].mean(),
        string_shear_pp_N=np.ptp(held["string_shear_N"]),
        slip_mm_s=1000*held["slip_m_s"][touching].mean() if touching.any() else None,
        contact_fraction=touching.mean(),
        stop_pp_mm=1000*np.ptp(held["stop_m"]) if continuous else None,
        largest_step_mm=1000*abs(np.diff(held["stop_m"])).max() if continuous else None,
        voiced_fraction=np.isfinite(h).mean() if len(h) else None,
        median_hz=np.nanmedian(h) if np.any(np.isfinite(h)) else None,
        rate_hz=rate, width_cents=width,
    )
    return result, np.column_stack((times, hz))


def scores(trace, audio, drive_rate=None):
    held = trace[START:]
    result, track = contact_scores(trace, audio)
    result.update(
        board_N=held["board_down_N"].mean(),
        along_pp_N=np.ptp(held["board_along_N"]),
        across_pp_N=np.ptp(held["board_across_N"]),
        down_pp_N=np.ptp(held["board_down_N"]),
        bridge_tension_N=held["bridge_tension_N"].mean(),
        bridge_tension_pp_N=np.ptp(held["bridge_tension_N"]),
        load_difference_N=(held["tip_down_N"] - held["board_down_N"]).mean(),
    )
    if drive_rate is not None:
        result.update(force_cycle(held, drive_rate))
    return result, track


def comparison(name, measures):
    """Signed differences only. See docs/vibrato.md for sources and unmatched conditions."""
    if name == "steady":
        return {"board_minus_steady_group_N": measures["board_N"] - 2.18}
    if name not in ("roll", "legacy", "level", "linear", "transverse", "stiffer",
                    "light", "lighter", "refined"):
        return {}
    # §3.2.1 gives the group mean. Figure 13 is a single separate trace.
    # MacLeod Table 2 pools other players, strings and notes.
    width = measures["width_cents"]
    differences = {
        "board_minus_vibrato_group_N": measures["board_N"] - 2.17,
        "width_minus_first_position_group_cents": None if width is None else width - 42.,
    }
    if name != "lighter":
        differences["along_pp_minus_figure13_N"] = measures["along_pp_N"] - 1.75
        differences["down_pp_minus_figure13_N"] = measures["down_pp_N"] - .45
    # Approximate readouts digitised from two different examples in the same paper.
    if name == "lighter":
        figure, board, along, down, lag = "figure10a", 1.29, 1.24, .50, 3.
    else:
        figure, board, along, down, lag = "figure13", 1.80, 1.74, .46, 22.
    for key, target in (("board_N", board), ("along_median_pp_N", along),
                        ("down_median_pp_N", down), ("down_lag_deg", lag)):
        value = measures.get(key)
        delta = None if value is None else value - target
        if key == "down_lag_deg" and delta is not None:
            delta = (delta+180.) % 360. - 180.
        differences[f"{key}_minus_{figure}"] = delta
    return differences


def write_wav(path, audio):
    with wave.open(str(path), "wb") as file:
        file.setparams((1, 2, FS, 0, "NONE", ""))
        file.writeframes((audio * (28000/max(abs(audio).max(), 1.e-12))).astype("<i2").tobytes())


def export(folder, name, gesture, trace, audio):
    result, track = scores(trace, audio, gesture.rate)
    report = dict(menagerie=om.__version__, mujoco=mj.__version__, gesture=asdict(gesture),
                  sensor_hz=1/DT, audio_hz=FS, start_s=START*DT, duration_s=(len(trace)-START)*DT,
                  measurements=result, differences=comparison(name, result))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n",
                                        encoding="utf8")
    np.savetxt(folder / f"{name}.csv", trace, delimiter=",", header=",".join(COLUMNS),
               comments="", fmt="%.17g")
    np.savetxt(folder / f"{name}_pitch.csv", track, delimiter=",", header="time_s,hz",
               comments="", fmt="%.10g")
    write_wav(folder / f"{name}.wav", audio)
    print(name, json.dumps({k: None if v is None else round(v, 3) for k, v in result.items()}),
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=[*CASES, "all"], default="roll")
    parser.add_argument("--out", type=Path, default=Path("build/vibrato"))
    args = parser.parse_args()
    for name in CASES if args.case == "all" else [args.case]:
        trace = simulate(CASES[name])
        export(args.out, name, CASES[name], trace, render(trace))


if __name__ == "__main__":
    main()
