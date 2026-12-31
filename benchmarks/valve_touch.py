"""Measure touch, piston travel and sound as a probe presses the first valve."""
import argparse
import csv
from pathlib import Path
import wave

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie.audio import AcousticInstrument, FS

# Blowing pressure (Pa), free lip resonance (Hz), spring targets below the cap (mm).
# Keep blowing the same way while the probe moves, including during release.
TRIALS = {
    "trumpet": (3700., 308., (-1., .5, 10., 20., 22., -1.)),
    "tuba": (4100., 103., (-1., .5, 17., 34., 36., -1.)),
}
SPRING = 500.  # N/m
GAP = .001     # m
DT = .001      # s
STEP = 600     # samples per target, including a 100 ms ramp


def rig(name, miss):
    spec = om.get(name).spec()
    spec.delete(spec.joint("root"))
    center = spec.body("piston0").pos + spec.site("button0").pos
    if miss:
        center = center + [0., .05, 0.]  # Keep the same stroke clear of the instrument.
    pad = spec.worldbody.add_body(name="probe", pos=center + [0., 0., GAP + .005], gravcomp=1.)
    pad.add_joint(name="press", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1],
                  stiffness=SPRING, damping=5.)
    pad.add_geom(name="tip", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.005, 0, 0], mass=.01)
    pad.add_site(name="pad", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.006, 0, 0])
    spec.add_sensor(name="touch", type=mj.mjtSensor.mjSENS_TOUCH,
                    objtype=mj.mjtObj.mjOBJ_SITE, objname="pad")
    return spec.compile()


def run(name, miss=False):
    model = rig(name, miss)
    data = mj.MjData(model)
    ticks = round(DT / model.opt.timestep)
    pressure, lip, targets = TRIALS[name]
    voice = AcousticInstrument(name, radiation="native")
    drive = data.joint("press").qfrc_applied
    valves = [data.joint(i).qpos for i in range(model.njnt) if model.joint(i).name.startswith("valve")]
    touch = data.sensor("touch").data
    previous = targets[0]
    trace, sound = [], []
    for target in targets:
        for i in range(STEP):
            command = previous + (target - previous) * min(1., (i + 1) / 100)
            # Shift the spring's resting point. Only contact can move the piston.
            drive[0] = SPRING * (GAP + .001 * command)
            mj.mj_step(model, data, nstep=ticks)
            mj.mj_forward(model, data)  # Read the sensor at the new position.
            travel = [q[0] for q in valves]
            trace.append((data.time, command, touch[0], 1000 * travel[0]))
            sound.append(voice.step(dt=DT, pistons=travel, pressure=pressure, lip_hz=lip))
        previous = target
    sound.append(voice.step(dt=.04))  # Stop blowing, then let the sound decay.
    sound.append(voice.step(dt=.2))
    return np.asarray(trace), np.concatenate(sound)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instrument", choices=TRIALS)
    parser.add_argument("--miss", action="store_true", help="move the probe 50 mm to one side")
    parser.add_argument("--out", type=Path, help="directory for the sensor trace and audio")
    args = parser.parse_args()
    name = args.instrument
    stem = name + ("_miss" if args.miss else "")
    print(f"{stem}  Menagerie {om.__version__}  MuJoCo {mj.__version__}")
    print("Target (mm)   Touch (N)   Travel (mm)   Peak (Hz)")
    trace, audio = run(name, args.miss)
    for end in range(STEP, len(trace) + 1, STEP):
        target, force, travel = trace[end - 250:end, 1:].mean(axis=0)
        stop = round(end * DT * FS)
        tail = audio[stop - FS // 4:stop]
        spectrum = abs(np.fft.rfft((tail - tail.mean()) * np.hanning(len(tail)), 4 * FS))
        travel = 0. if abs(travel) < .0005 else travel
        print(f"{target:11.1f}   {force:9.3f}   {travel:11.3f}   {spectrum.argmax() / 4:9.2f}")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / f"{stem}.csv").open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(("time_s", "target_mm", "touch_N", "travel_mm"))
            writer.writerows(trace)
        with wave.open(str(args.out / f"{stem}.wav"), "wb") as file:
            file.setparams((1, 2, FS, 0, "NONE", ""))
            file.writeframes((audio * (30000 / max(np.max(abs(audio)), 1e-12))).astype("<i2").tobytes())


if __name__ == "__main__":
    main()
