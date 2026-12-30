"""Write a short scripted recording of each instrument, or of the ones named.

    python examples/render_sounds.py sounds/
    python examples/render_sounds.py sounds/ violin timpani
"""
from pathlib import Path
import sys
import wave

import numpy as np

from orchestra_menagerie.audio import AcousticInstrument, FS, instruments
from orchestra_menagerie.audio.gestures import gestures, voice


def main(folder, *names):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in names or instruments():
        player = AcousticInstrument(**voice(name))
        cycle = list(gestures(name, 480))
        sound = np.concatenate([player.step(dt=.01, **frame) for frame in 3*cycle]+[player.step(dt=1.5)])
        with wave.open(str(folder/f"{name}.wav"), "wb") as file:
            file.setparams((1, 2, FS, 0, "NONE", ""))
            file.writeframes((.8*32767*sound/abs(sound).max()).astype("<i2").tobytes())
        print(folder/f"{name}.wav")


if __name__ == "__main__":
    main(*(sys.argv[1:] or ["sounds"]))
