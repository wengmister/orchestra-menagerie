"""Measure full-key tone-hole tuning and register response at fixed key travel.

    python benchmarks/full_keys.py
    python benchmarks/full_keys.py flute
"""
import argparse
from time import perf_counter

import numpy as np

from orchestra_menagerie.audio import AcousticInstrument, FS
from orchestra_menagerie.keywork import KEYWORK

MOVE = .015  # Time to change the hinges or jet delay, in seconds.
PRESSURE = {"flute": 575., "piccolo": 920., "oboe": 5670., "clarinet": 4032., "bassoon": 4158.}


def probes(voice):
    """Sweep the calibration states. Every fourth hole also gets a register test."""
    model = KEYWORK[voice.name]
    vents = model.get("vents", [])
    for i, hole in enumerate(model["holes"]):
        base = 440*2**((hole["midi"]-69)/12)
        down = hole["tuned_with"]
        keys = voice.key_limits*np.isin(voice.key_names, down)
        low = dict(pressure=PRESSURE[voice.name], keys=keys)
        if not vents:
            low["jet_time"] = .25/base
        yield i, 1, base, low, low
        if i % 4:
            continue
        if not vents:
            yield i, 2, 2*base, low, dict(low, jet_time=.25/(2*base))
        elif not any(key.startswith("LT") and key != "LTb" for key in down):
            for vent in vents:
                harmonic = 3 if voice.name == "clarinet" or vent == "LTb" else 2
                mask = np.isin(voice.key_names, [k for k in down if k != "LTb"] + [vent])
                yield i, harmonic, harmonic*base, low, dict(low, keys=voice.key_limits*mask)


def similarity(y, lag):
    """Correlation of a signal with itself, a fractional number of samples later."""
    n = int(lag)
    a, b = y[n+1:], (1-lag+n)*y[1:len(y)-n]+(lag-n)*y[:len(y)-n-1]
    a, b = a-a.mean(), b-b.mean()
    return a@b/np.sqrt((a@a)*(b@b)+1e-30)


def cents(y, target):
    """Deviation of the strongest of the first five partials."""
    n = 8*len(y)
    spectrum = abs(np.fft.rfft(y*np.hanning(len(y)), n))
    hz = np.fft.rfftfreq(n, 1/FS)
    best = 0., 0.
    for k in range(1, 6):
        near = np.flatnonzero(abs(12*np.log2(np.maximum(hz, 1.)/(k*target))) < 1.)
        i = near[spectrum[near].argmax()]
        a, b, c = np.log(spectrum[i-1:i+2])
        best = max(best, (spectrum[i], 1200*np.log2((hz[i]+.5*(a-c)/(a-2*b+c)*hz[1])/(k*target))))
    return best[1]


def steady(voice, state, target):
    """Pitch error, level and waveform periodicity after the transient."""
    voice.reset()
    voice.step(dt=.4, **state)
    y = voice.step(dt=.5, **state)
    period = FS/target
    return dict(cents=cents(y, target), rms=y.std(),
                shape=[similarity(y[:FS//8], period/k) for k in (1, 2, 3)])


def speaking_time(voice, before, after, target, reference, hold=.3):
    """Seconds from the first motion of the keys until only the new note sounds.

    A short window has to repeat with the period of the new note, not with a
    fraction of it, at half of the final level or more.
    """
    voice.reset()
    voice.step(dt=.4, **before)
    y = np.concatenate([voice.step(dt=t, **after) for t in (MOVE, hold)])
    period = FS/target
    n = int(max(3*period, .012*FS))
    whole, half, third = reference["shape"]
    late = -1
    starts = range(0, len(y)-n, 96)
    for i, start in enumerate(starts):
        w = y[start:start+n]
        if not (similarity(w, period) > .75*whole and w.std() > .5*reference["rms"]
                and similarity(w, period/2) < max(half+.35, .5)
                and similarity(w, period/3) < max(third+.35, .6)):
            late = i
    if late == len(starts)-1:
        return np.inf
    return 0. if late < 0 else (starts[late+1]+n/2)/FS


def measure(name):
    voice = AcousticInstrument(name, full_keys=True)
    for hole, harmonic, target, low, state in probes(voice):
        response = steady(voice, state, target)
        delay = 0. if harmonic == 1 else speaking_time(voice, low, state, target, response)
        yield hole, harmonic, response["cents"], delay


def cost(name):
    """Computing time for a second of sound in 10 ms blocks with moving keys."""
    rng = np.random.default_rng(0)
    seconds = []
    for full in (False, True):
        voice = AcousticInstrument(name, **(dict(full_keys=True) if full else {}))
        poses = rng.uniform(0, 1, (100, len(voice.key_limits)))*voice.key_limits
        voice.step(dt=.01, pressure=500., keys=poses[0])
        start = perf_counter()
        for pose in poses:
            voice.step(dt=.01, pressure=500., keys=pose)
        seconds.append(perf_counter()-start)
    return seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", choices=tuple(KEYWORK))
    name = parser.parse_args().name
    if name:
        print("Hole index | Harmonic | Pitch error (cents) | Register change (ms)")
        for hole, harmonic, error, delay in measure(name):
            print(f"{hole} | {harmonic} | {error:.2f} | {1000*delay:.1f}")
        return
    print("Instrument | Holes | Max error (cents) | Max change (ms) | Seven / full CPU time (ms)")
    for name in KEYWORK:
        rows = list(measure(name))
        error = max(abs(row[2]) for row in rows if row[1] == 1)
        delay = max(row[3] for row in rows)
        a, b = cost(name)
        print(f"{name} | {len(KEYWORK[name]['holes'])} | {error:.2f} | "
              f"{1000*delay:.1f} | {1000*a:.0f} / {1000*b:.0f}", flush=True)


if __name__ == "__main__":
    main()
