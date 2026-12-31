"""Measure how clean a bowed note sounds, for several widths of the bow contact.

    python benchmarks/bow_tone.py width viola
    python benchmarks/bow_tone.py sweep

`width` plays the same even strokes with each width. `sweep` maps bow speed against force
on the violin, 30 mm from the bridge. To compare with a recording, pass `measure` a steady
second of one note, its sample rate and its nominal pitch in Hz.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import os

import numpy as np
from scipy.signal import butter, hilbert, resample_poly, sosfiltfilt

from orchestra_menagerie._data import MODELS
from orchestra_menagerie.audio import FS, AcousticInstrument
from orchestra_menagerie.audio.bow_radiation import BODY
from orchestra_menagerie.audio.gestures import BOWS, voice
from orchestra_menagerie.generator.strings import courses

WIDTHS = (.001, .002, .003, .004, .007, .010)
# Bow speed in m/s and distance from the bridge over sounding length.
STROKES = {"soft": (.18, .16), "medium": (.27, .125), "loud": (.275, .075)}
SPEEDS = (.05, .07, .10, .14, .20, .28, .40, .55, .70)
FORCES = (.10, .15, .20, .30, .42, .60, .85, 1.2, 1.7)
LOW, HIGH = 150., 9000.  # Hz
SIDE = .15  # Half width of a harmonic, relative to the fundamental.
START = 3*FS//5  # Skip the start of the note.


def pitch_track(y, rate, hz):
    """Fundamental every 5 ms by autocorrelation within 60 cents of the median."""
    x = sosfiltfilt(butter(4, min(4000., 12*hz), fs=rate, output="sos"), y)
    step = max(1, int(rate/max(11000., 40*hz)))
    x, rate = x[::step], rate/step
    span = int(max(.03*rate, 2*rate/hz))
    times = np.arange(0, len(x)-2*span-int(9*rate/hz), int(.005*rate))
    windows = np.lib.stride_tricks.sliding_window_view(x, span)
    frames = windows[times]
    size = np.sqrt((frames**2).sum(axis=1))

    def track(center, cents, periods):
        lo, hi = (periods*rate/center*2**(c/1200) for c in (-cents, cents))
        lags = np.arange(int(lo)-1, int(hi)+3)
        score = np.empty((len(times), len(lags)))
        for j, lag in enumerate(lags):
            other = windows[times+lag]
            score[:, j] = np.einsum("ij,ij->i", frames, other)/(
                size*np.sqrt(np.einsum("ij,ij->i", other, other))+1e-30)
        k = np.clip(score.argmax(axis=1), 1, len(lags)-2)
        a, b, c = (score[np.arange(len(k)), k+d] for d in (-1, 0, 1))
        return periods*rate/(lags[k]+.5*(a-c)/(a-2*b+c-1e-30)), b

    first, _ = track(hz, 120., 1)
    center = np.median(first)
    periods = int(np.clip(.02*center, 1, 8))
    track_hz, score = track(center, 60., periods)
    middle = times+.5*(span+periods*rate/center)
    kernel = np.hanning(7)[1:-1]
    padded = np.pad(track_hz, 2, mode="edge")
    return middle/rate, np.convolve(padded, kernel/kernel.sum(), "valid"), np.median(score)


def measure(y, rate, hz):
    """Harmonics against the energy between them in dB, and roughness in percent.

    `hnr` sums 150 Hz to 9 kHz. `low`, `mid` and `high` are medians over single harmonics
    below 1 kHz, up to 3 kHz and above, so a change of equalizer hardly moves them.
    `rough` is the 14 to 90 Hz movement of the envelope over its mean. The note is
    resampled to a constant pitch first, so vibrato does not count as noise.
    """
    y = np.asarray(y, dtype=float)
    times, track, score = pitch_track(y, rate, hz)
    center = float(np.median(track))
    # Resample to a constant number of samples per period.
    up = 4
    fine = resample_poly(y, up, 1)
    t = np.arange(len(fine))/(up*rate)
    keep = (t >= times[0]) & (t <= times[-1])
    phase = np.cumsum(np.interp(t[keep], times, track))/(up*rate)
    per = int(np.ceil(2.5*HIGH/center))
    grid = np.arange(int(phase[0]*per)+1, int(phase[-1]*per))/per
    warped = np.interp(np.interp(grid, phase, t[keep]), t, fine)
    power = abs(np.fft.rfft(warped*np.hanning(len(warped))))**2
    order = np.arange(len(power))*per/len(warped)
    near = abs(order-np.round(order)) <= SIDE
    band = (order*center >= LOW) & (order*center <= HIGH)

    def ratio(mask):
        # The noise under each harmonic is as strong as the noise beside it.
        noise = power[mask & ~near].sum()/(1-2*SIDE)
        tone = power[mask & near].sum()-2*SIDE*noise
        return 10*np.log10(max(tone, 1e-3*noise)/noise)

    number = np.round(order)
    local = [(k*center, ratio(number == k)) for k in range(1, int(HIGH/center)+1)
             if LOW <= k*center <= HIGH]
    f, r = np.array(local).T
    thirds = [r[(f >= a) & (f < b)] for a, b in ((LOW, 1000.), (1000., 3000.), (3000., HIGH))]

    def median(x):
        return float(np.median(x)) if len(x) else np.nan

    x = sosfiltfilt(butter(4, (LOW, HIGH), "bandpass", fs=rate, output="sos"), y)
    edge = rate//50
    envelope = abs(hilbert(x))[edge:-edge]
    mean = envelope.mean()
    window = np.hanning(len(envelope))
    spectrum = abs(np.fft.rfft((envelope-mean)*window))**2*2/(window**2).sum()/len(envelope)
    f = np.arange(len(spectrum))*rate/len(envelope)
    # Low notes beat at their own pitch. That is tone, not roughness.
    rough = (f >= 14.) & (f <= 90.)
    clear = rough & ((abs(f/center-np.round(f/center)) > SIDE) | (np.round(f/center) == 0))
    power_rough = spectrum[clear].sum()*rough.sum()/max(1, clear.sum())
    return dict(hz=center, periodic=float(score), hnr=ratio(band),
                low=median(thirds[0]), mid=median(thirds[1]), high=median(thirds[2]),
                rough=100*np.sqrt(power_rough)/mean)


def stroke(name, string, midi, level):
    """Speed, force and bridge distance of an even stroke."""
    wire = courses(name, MODELS[name])[string]
    speed, beta = STROKES[level]
    # Force grows with impedance and with speed over distance from the bridge.
    force = 1.204*np.sqrt(wire.tension*wire.density)*(speed/.27*.125/beta)**1.28
    return speed, force, beta*wire.length*2**((wire.midi-midi)/12)


def render(name, string, midi, speed, force, position, seconds=1.9, **options):
    """Hold an even stroke after a 60 ms start. Return the audio and the bowed string's wave."""
    wire = courses(name, MODELS[name])[string]
    stop = wire.length*(1-2**((wire.midi-midi)/12))
    rise = np.minimum(1., np.arange(round(seconds*FS))/(.06*FS))
    frames = np.zeros((len(rise), 4, 5))
    frames[:, string] = np.column_stack(np.broadcast_arrays(
        speed*rise, force*(.5+.5*rise), position, 2. if stop > 1e-9 else 0., stop))
    player = AcousticInstrument(**{**voice(name), **options})
    return player._run(frames), player.last_incident[:, string]


def play(name, string, midi, level, **options):
    """Measure one even stroke."""
    y, _ = render(name, string, midi, *stroke(name, string, midi, level), **options)
    return measure(y[START:], FS, 440*2**((midi-69)/12))


def notes(name, stops=(1, 5)):
    return [(i, midi+stop) for i, midi in enumerate(MODELS[name]["open_midi"]) for stop in stops]


def clean(string, midi, speed, force, width):
    """Whether a violin stroke 30 mm from the bridge holds one clean note.

    The string must slip once per period, stay within 25 cents and keep its harmonics
    18 dB above the noise. One violin recording in twenty falls below 18 dB.
    """
    y, wave = render("violin", string, midi, speed, force, .030, ribbon_width=width)
    hz = 440*2**((midi-69)/12)
    result = measure(y[START:], FS, hz)
    # One slip per period gives a sawtooth. A second slip weakens the fundamental.
    wave = wave[START:]
    power = abs(np.fft.rfft(wave*np.hanning(len(wave))))**2
    f = np.arange(len(power))*FS/len(wave)
    first, second, third = (power[abs(f-k*result["hz"]) < .1*hz].sum() for k in (1, 2, 3))
    return bool(abs(1200*np.log2(result["hz"]/hz)) < 25 and first > max(second, third)
                and result["hnr"] > 18.)


def _width(job):
    name, string, midi, level, width = job
    return play(name, string, midi, level, ribbon_width=width)


def _clean(job):
    return clean(*job)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("study", choices=("width", "sweep"))
    parser.add_argument("instrument", nargs="?", choices=tuple(BODY), default="violin")
    parser.add_argument("--ribbon", type=float, default=BOWS["violin"]["ribbon_width"],
                        help="width of the contact in m for the sweep")
    parser.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 1))
    args = parser.parse_args()
    if args.study == "sweep" and args.instrument != "violin":
        parser.error("The sweep covers the violin")
    with ProcessPoolExecutor(args.jobs) as pool:
        if args.study == "width":
            strokes = [(i, midi, level) for i, midi in notes(args.instrument) for level in STROKES]
            jobs = [(args.instrument, *row, width) for width in WIDTHS for row in strokes]
            results = list(pool.map(_width, jobs, chunksize=4))
            print("Medians over", len(strokes), "strokes. Harmonics over noise in dB, roughness in %")
            print("width   total  <1 kHz  1-3 kHz  >3 kHz  rough")
            for j, width in enumerate(WIDTHS):
                rows = results[j*len(strokes):(j+1)*len(strokes)]
                a = [np.nanmedian([r[k] for r in rows]) for k in ("hnr", "low", "mid", "high", "rough")]
                print(f"{1000*width:2.0f} mm  {a[0]:6.1f}  {a[1]:6.1f}  {a[2]:7.1f}  {a[3]:6.1f}  {a[4]:5.2f}")
            return
        played = notes("violin", (0, 5))
        jobs = [(*note, v, f, args.ribbon) for f in FORCES[::-1] for v in SPEEDS for note in played]
        results = np.reshape(list(pool.map(_clean, jobs, chunksize=8)),
                             (len(FORCES), len(SPEEDS), len(played)))
    print(f"Clean notes out of {len(played)}, {1000*args.ribbon:g} mm contact. Speed in m/s across, force in N down")
    print("      ", *(f"{v:5.2f}" for v in SPEEDS))
    for force, row in zip(FORCES[::-1], results.sum(axis=2)):
        print(f"{force:5.2f}  ", *(f"{n:5d}" for n in row))
    ratio = np.divide.outer(FORCES[::-1], SPEEDS)
    edges = (.7, 1., 1.4, 2., 2.8, 4., 5.6)
    print("Share of clean strokes by force over speed, N per m/s")
    print("string", *(f"{a:g}-{b:g}".rjust(8) for a, b in zip(edges, edges[1:])))
    for string in range(4):
        part = results[:, :, 2*string:2*string+2]
        print(f"{string:6d}", *(f"{part[(ratio >= a-1e-9) & (ratio < b-1e-9)].mean():8.0%}"
                                for a, b in zip(edges, edges[1:])))


if __name__ == "__main__":
    main()
