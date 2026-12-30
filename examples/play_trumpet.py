"""Press simulated trumpet valves with forces and record what they sound like.

    python -m orchestra_menagerie.build     # once
    python examples/play_trumpet.py trumpet.wav

The sound follows the measured valve travel. Change FORCE to 1 N, too little to
reach the bottom, and the trumpet plays in between the notes.
"""
import sys
import wave

import mujoco
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie.audio import AcousticInstrument, FS

FORCE = 3.  # N on the valve button
# Seconds, fingers down, free lip resonance in Hz.
NOTES = ((.6, (), 308.), (.6, (0,), 274.), (.6, (1,), 291.), (.9, (), 308.))

spec = om.get("trumpet").spec()
spec.delete(spec.joint("root"))
model = spec.compile()
data = mujoco.MjData(model)
trumpet = AcousticInstrument("trumpet", radiation="listening")
ticks = 16
dt = ticks*model.opt.timestep

sound = []
for seconds, pressed, lips in NOTES:
    for _ in range(round(seconds/dt)):
        data.qfrc_applied[:] = [FORCE*(valve in pressed) for valve in range(3)]
        mujoco.mj_step(model, data, nstep=ticks)
        travel = [data.joint(f"valve{valve}").qpos[0] for valve in range(3)]
        sound.append(trumpet.step(dt=dt, pressure=3700., lip_hz=lips, pistons=travel))
sound.append(trumpet.step(dt=.4))  # Stop blowing and let the tube ring out.

sound = np.concatenate(sound)
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "trumpet.wav", "wb") as file:
    file.setparams((1, 2, FS, 0, "NONE", ""))
    file.writeframes((.8*32767*sound/abs(sound).max()).astype("<i2").tobytes())
