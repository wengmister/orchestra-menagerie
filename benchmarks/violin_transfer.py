"""Replay a violin finger gesture on full, intermediate and training strings.

    python benchmarks/violin_transfer.py --out build/violin-transfer
"""
import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie.generator import xml

if __package__:
    from . import timing, violin_vibrato as vib
    from .violin_probe import probes
else:
    import timing
    import violin_vibrato as vib
    from violin_probe import probes


DEFAULT_MODELS = ("full", "intermediate", "training", "training_matched")
MODELS = (*DEFAULT_MODELS, "original")  # Intermediate with the full violin's pad settings.
CASES = ("roll", "slide", "offset")
SAMPLES = round(timing.PERIOD/vib.DT)
UNAVAILABLE = ("board_along_N", "board_across_N", "board_down_N", "bridge_tension_N")
SHEAR = ("string_shear_N", "tip_along_N")


def violin(name, *, fixed=False):
    if name not in MODELS:
        raise ValueError(name)
    reduced = name in ("intermediate", "original")
    spec = mj.MjSpec.from_string(xml("violin", fixed=fixed, intermediate_strings=reduced,
                                    training_strings=name.startswith("training")))
    if reduced:
        pad = spec.find_default(vib.PAD_CLASS)
        if pad is None:
            raise ValueError("Missing intermediate string pad")
        if name == "original":
            spec.delete(pad)
    return spec


def trial(name, case, seconds=2., *, paced=False):
    """Stream one trial in 10 ms blocks, timing only control through sound."""
    n = vib.START + round(seconds/vib.DT)
    if seconds <= 0 or n % SAMPLES or abs((n-vib.START)*vib.DT-seconds) > 1.e-9:
        raise ValueError("Use whole 10 ms blocks")
    spec = violin(name)
    g = vib.CASES[case]
    # The matched control retains the training geometry, springs, damping
    # and contact parameters. Only the simulation and update periods change.
    step = vib.DT/g.updates if name == "training_matched" else spec.option.timestep
    g = replace(g, step=step, updates=1 if name == "training" else g.updates)
    sample = vib.sampler(g, spec=spec)
    stream = vib.AcousticInstrument("violin", radiation="native")
    trace = np.empty(n, dtype=[(key, float) for key in vib.COLUMNS])
    audio = np.empty((n, round(vib.FS*vib.DT)))

    def block(j):
        for i in range(j*SAMPLES, (j+1)*SAMPLES):
            trace[i] = sample(i)
            audio[i], _ = vib.sound(stream, trace[i])

    clock = timing.paced if paced else timing.timed
    elapsed = clock(block, n//SAMPLES)
    if name.startswith("training"):
        trace = trace[[k for k in vib.COLUMNS if k not in UNAVAILABLE]]
    if not np.isfinite(audio).all() or any(not np.isfinite(trace[k]).all() for k in trace.dtype.names):
        raise ArithmeticError("Non-finite violin trial")
    return trace, audio.ravel(), timing.summary(elapsed), g


def measures(trace, audio, rate):
    """Fit the signed forces at the backing frequency. Retain the waveform pitch test."""
    if "board_down_N" in trace.dtype.names:
        result, pitch = vib.scores(trace, audio, rate)
    else:
        result, pitch = vib.contact_scores(trace, audio)
    held = trace[vib.START:]
    angle = 2*np.pi*rate*held["time_s"]
    design = np.column_stack((np.ones_like(angle), np.cos(angle), np.sin(angle)))
    for key in SHEAR:
        swing = None
        if len(held)*vib.DT*rate >= 1:
            _, cosine, sine = np.linalg.lstsq(design, held[key], rcond=None)[0]
            swing = 2*np.hypot(cosine, sine)
        result[key.removesuffix("_N")+"_cycle_N"] = swing
    return result, pitch


def error(trace, reference):
    """Compare every held sample, including loss of contact, without aligning peaks."""
    a, b = trace[vib.START:], reference[vib.START:]
    if len(a) != len(b) or not np.allclose(a["time_s"], b["time_s"], rtol=0, atol=1.e-8):
        raise ValueError("Expected the same sensor timeline")
    return {key.removesuffix("_N")+"_rmse_N": np.sqrt(np.mean((a[key]-b[key])**2))
            for key in SHEAR}


def replay(case, models, seconds, folder, paced):
    report = {}
    reference = None
    for name in MODELS:
        if name not in models:
            continue
        trace, audio, cost, g = trial(name, case, seconds)
        scores, pitch = measures(trace, audio, g.rate)
        run = dict(step_s=g.step, updates_per_ms=g.updates,
                   pad_class=vib.PAD_CLASS if name == "intermediate" else None, measurements=scores,
                   work_ms=cost)
        if name == "full":
            reference = trace
        elif reference is not None:
            run["against_full"] = error(trace, reference)
        if paced and name != "full":
            # A second, fresh trial. Include scheduler delay and any backlog.
            run["finish_ms"] = trial(name, case, seconds, paced=True)[2]
        report[name] = run
        stem = f"{case}-{name}"
        np.savetxt(folder/f"{stem}.csv", trace, fmt="%.17g", delimiter=",",
                   header=",".join(trace.dtype.names), comments="")
        np.savetxt(folder/f"{stem}-pitch.csv", pitch, fmt="%.10g", delimiter=",",
                   header="time_s,hz", comments="")
        vib.write_wav(folder/f"{stem}.wav", audio)
        print(stem, json.dumps(run, allow_nan=False), flush=True)
    gesture = asdict(vib.CASES[case])
    # Stiffness, time step and update rate depend on the model variant.
    for key in ("rigidity", "step", "updates"):
        del gesture[key]
    return dict(gesture=gesture, duration_s=seconds, start_s=vib.START*vib.DT,
                sensor_hz=1/vib.DT, audio_hz=vib.FS, block_ms=1000*timing.PERIOD, models=report)


def rigid(models):
    # The rigid control updates only once per ms. Use each native model once.
    report = {}
    for name in ("full", "intermediate", "training"):
        if (name in models or (name == "training" and "training_matched" in models)
                or (name == "intermediate" and "original" in models)):
            report[name] = {str(u): probes(violin(name, fixed=True), u) for u in (.25, .1875)}
            print("probes", name, json.dumps(report[name], allow_nan=False), flush=True)
    return dict(strings=["G", "D", "A", "E"], models=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=(*CASES, "probes", "all"), default="all")
    parser.add_argument("--models", nargs="+", choices=MODELS, default=DEFAULT_MODELS,
                        help="include original to replay the intermediate with the full violin's pad settings")
    parser.add_argument("--seconds", type=float, default=2., help="held gesture after 400 ms of setup")
    parser.add_argument("--paced", action="store_true", help="also pace the faster variants in real time")
    parser.add_argument("--out", type=Path, default=Path("build/violin-transfer"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for case in (*CASES, "probes") if args.case == "all" else (args.case,):
        result = (rigid(args.models) if case == "probes" else
                  replay(case, args.models, args.seconds, args.out, args.paced))
        report = dict(menagerie=om.__version__, mujoco=mj.__version__, case=case, **result)
        (args.out/f"{case}.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n",
                                            encoding="utf8")


if __name__ == "__main__":
    main()
