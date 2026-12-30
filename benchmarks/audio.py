"""Time the streaming audio, one instrument at a time and as a full orchestra."""
import argparse

from orchestra_menagerie.audio import AcousticInstrument, Ensemble, FS, instruments
from orchestra_menagerie.audio.gestures import gestures, voice
from timing import PERIOD, header, paced, report, timed

BLOCK = round(PERIOD*FS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=3, help="performance time per measurement")
    seconds = parser.parse_args().seconds
    names = instruments()
    frames = {name: list(gestures(name, BLOCK)) for name in names}
    cycle = len(frames[names[0]])

    header()
    for name in names:
        player = AcousticInstrument(**voice(name))
        play = lambda i: player.step(dt=PERIOD, **frames[name][i % cycle])
        timed(play, cycle)  # Warm up.
        report(name, timed(play, seconds*cycle))

    controls = [{name: frames[name][i] for name in names} for i in range(cycle)]
    with Ensemble({name: voice(name) for name in names}) as ensemble:
        play = lambda i: ensemble.step(dt=PERIOD, controls=controls[i % cycle])
        timed(play, cycle)
        report(f"all 28, {ensemble.workers} workers", timed(play, seconds*cycle))
        report("  on a real-time clock", paced(play, seconds*cycle))


if __name__ == "__main__":
    main()
