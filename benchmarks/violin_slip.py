"""Press the violin A string, slide in both directions and let the pad settle.

    python benchmarks/violin_slip.py --out build/violin-slip
"""
import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path

import mujoco as mj
import numpy as np

import orchestra_menagerie as om

if __package__:
    from . import violin_transfer as transfer, violin_vibrato as vib
else:
    import violin_transfer as transfer
    import violin_vibrato as vib


DT = .0002
START = .2
RAMP = .005
HOLD = .06
TRAVEL = .0054
DEPTHS = (1.95, 2.35, 2.65)  # mm, equivalent preload depth
SPEEDS = (30, 60, 120)  # mm/s
SWEEP = tuple(product(DEPTHS, SPEEDS))
CHECK = ((2.15, 45), (2.5, 90))
MODELS = ("full", "original", "intermediate")
LOAD = .1  # N, exclude unloaded samples from velocity estimates
WINDOW = round(.001/DT)
STICK = 1.  # mm/s, near-stationary pad
SLOW = 12.  # mm/s, return to creep under load
LEG_METRICS = ("near_stick_ms", "onset_ms", "settle_ms", "onset_shear_N", "creep_mm_s")


def strokes(speed):
    """Two time windows, including the 5 ms acceleration and braking ramps."""
    one = TRAVEL/(.001*speed)
    end = START + one + RAMP
    return ((START, end), (end + HOLD, end + HOLD + 2*one + RAMP))


def trajectory(speed):
    """Translate at constant speed between symmetric linear velocity ramps."""
    outward, back = strokes(speed)

    def distance(t, start, end):
        u = min(max(t-start, 0.), end-start)
        if u < RAMP:
            return .5*u*u/RAMP
        if u > end-start-RAMP:
            return end-start-RAMP - .5*(end-start-u)**2/RAMP
        return u - .5*RAMP

    def motion(t):
        return .001*speed*(distance(t, *outward)-distance(t, *back)), 0.

    return motion


def trial(spec, depth, speed):
    """Use the same 5 kHz control and measurement clock at both resolutions."""
    g = replace(vib.CASES["slide"], tilt=0., depth=.001*depth, step=spec.option.timestep, updates=1)
    sample = vib.sampler(g, spec=spec, motion=trajectory(speed), period=DT)
    n = round((strokes(speed)[1][1]+HOLD)/DT)
    trace = np.array([sample(i) for i in range(n)], dtype=[(k, float) for k in vib.COLUMNS])
    if not np.isfinite(trace.view(float)).all():
        raise ArithmeticError("Non-finite sliding trial")
    return trace


def transition(moving, hold, direction, speed):
    """Time gross slip from launch and return to slow creep from the stop."""
    loaded = moving["string_normal_N"] > LOAD
    # Longest continuous near-stationary interval. The backing can already
    # be moving while the surface is still held by the string.
    slow = loaded & (1000*moving["slip_m_s"] <= STICK)
    edges = np.diff(slow.astype(int), prepend=0, append=0)
    runs = np.flatnonzero(edges < 0) - np.flatnonzero(edges > 0)
    near_stick = int(runs.max(initial=0))*1000*DT if loaded.any() else None
    # Look for two consecutive loaded 1 ms intervals of directed travel.
    # One short solver impulse or rotation in place should not be a breakaway.
    kernel = np.ones(WINDOW)/WINDOW
    velocity = direction*1000*moving["signed_slip_m_s"]
    fast = np.convolve(velocity, kernel, "valid") >= max(15., .35*speed)
    fast &= np.convolve(~loaded, kernel, "valid") == 0
    starts = np.flatnonzero(fast[:-WINDOW] & fast[WINDOW:])
    onset = shear = settled = None
    if len(starts):
        i = int(starts[0])
        onset = i*1000*DT
        shear = np.mean(moving["string_shear_N"][i:i+2*WINDOW])
        # Require a loaded, quiet tail through the end of the hold. Track
        # magnitudes here so that oscillations cannot cancel one another.
        noisy = (hold["string_normal_N"] <= LOAD) | (1000*hold["slip_m_s"] > SLOW)
        last = np.flatnonzero(noisy)
        j = int(last[-1])+1 if len(last) else 0
        if j+2*WINDOW <= len(hold):
            settled = j*1000*DT
    tail = hold[round(.02/DT):]
    loaded = tail["string_normal_N"] > LOAD
    creep = 1000*np.mean(tail["slip_m_s"][loaded]) if loaded.any() else None
    return dict(near_stick_ms=near_stick, onset_ms=onset, onset_shear_N=shear,
                settle_ms=settled, creep_mm_s=creep)


def measures(trace, speed):
    out = trace[round(START/DT):]
    loaded = out["string_normal_N"] > LOAD
    slip = 1000*out["slip_m_s"][loaded]
    legs = []
    for sign, (start, stop) in zip((1, -1), strokes(speed)):
        i, j = round(start/DT), round(stop/DT)
        legs.append(transition(trace[i:j], trace[j:j+round(HOLD/DT)], sign, speed))
    return dict(normal_N=out["string_normal_N"].mean(), loaded_fraction=loaded.mean(),
                slip_mm_s=slip.mean() if len(slip) else None,
                p99_mm_s=np.percentile(slip, 99) if len(slip) else None,
                peak_mm_s=slip.max() if len(slip) else None, legs=legs)


def compare(traces, speed):
    """Use the full model's timeline, including both holds and any contact loss."""
    report = {k: measures(trace, speed) for k, trace in traces.items()}
    start = round(START/DT)
    ref = traces["full"][start:]
    for name in ("original", "intermediate"):
        a = traces[name][start:]
        if len(a) != len(ref) or not np.allclose(a["time_s"], ref["time_s"], rtol=0, atol=1.e-8):
            raise ValueError("Expected the same sensor timeline")
        for field in ("drive_m", "drive_rad"):
            if not np.array_equal(a[field], ref[field]):
                raise ValueError("Expected the same backing motion")
        both = (ref["string_normal_N"] > LOAD) & (a["string_normal_N"] > LOAD)
        velocity = 1000*(a["signed_slip_m_s"][both]-ref["signed_slip_m_s"][both])
        shear = a["string_shear_N"]-ref["string_shear_N"]
        errors = dict(jointly_loaded_fraction=both.mean(),
                      velocity_mae_mm_s=np.mean(abs(velocity)) if both.any() else None,
                      shear_rmse_N=np.sqrt(np.mean(shear**2)))
        for k in LEG_METRICS:
            errors[k] = [abs(x[k]-y[k]) if x[k] is not None and y[k] is not None else None
                         for x, y in zip(report[name]["legs"], report["full"]["legs"])]
        report[name]["against_full"] = errors
    return report


def replay(depth, speed, folder):
    traces = {}
    for name in MODELS:
        trace = trial(transfer.violin(name), depth, speed)
        np.save(folder/f"{name}-{depth}-{speed}.npy", trace)
        traces[name] = trace
    result = dict(depth_mm=depth, speed_mm_s=speed, models=compare(traces, speed))
    print(json.dumps(result, allow_nan=False), flush=True)
    return result


def report(trials):
    """Give each load/speed pair equal weight. Retain missing event counts."""
    summary = {}
    for name in ("original", "intermediate"):
        errors = [t["models"][name]["against_full"] for t in trials]
        stats = {}
        for key in ("velocity_mae_mm_s", "shear_rmse_N", *LEG_METRICS):
            values = [v for e in errors for v in (e[key] if key in LEG_METRICS else [e[key]])]
            valid = [v for v in values if v is not None]
            stats[key] = dict(matched=len(valid), total=len(values),
                              mean=np.mean(valid) if valid else None, worst=max(valid, default=None))
        summary[name] = stats
    return dict(menagerie=om.__version__, mujoco=mj.__version__, sensor_hz=1/DT,
                intermediate_pad_class=vib.PAD_CLASS, hold_s=HOLD,
                leg_order=["toward_bridge", "toward_nut"], load_threshold_N=LOAD,
                near_stick_mm_s=STICK, settle_mm_s=SLOW, errors_against_full=summary, trials=trials)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("sweep", "check", "all"), default="all")
    parser.add_argument("--out", type=Path, default=Path("build/violin-slip"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for group, pairs in (("sweep", SWEEP), ("check", CHECK)):
        if args.case in ("all", group):
            result = report([replay(depth, speed, args.out) for depth, speed in pairs])
            (args.out/f"{group}.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n",
                                                  encoding="utf8")


if __name__ == "__main__":
    main()
