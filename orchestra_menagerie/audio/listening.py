"""Optional equalizer of the non-bowed instruments, fitted to recordings."""
import numpy as np
from scipy.signal import butter

from .engine import FS
from .woodwinds import WIND

# Each row controls eight broad peaks in dB. No note, pitch or recording input.
CENTERS = 62.5*2**np.arange(8)
# Fitted across several notes per instrument. Recordings and credits are
# listed in docs/audio.md.
GAINS = {
    "bass_clarinet": (-8., -8., -3.5, 1.3, 5.1, 8., 8., 6.1),
    "bass_drum": (-8., -0.4, 8., 8., 8., 2.9, -2.9, -7.7),
    "bass_trombone": (-8., -8., -7.4, 8., 8., 3.7, 4.3, 3.7),
    "bassoon": (-8., -8., -4.4, 8., 4.6, 3.9, 6.8, 7.5),
    "celesta": (7.4, 8., 8., 8., 1.4, -8., -8., -8.),
    "clarinet": (-8., -8., -7.2, -4.5, -6.6, 0.1, 8., 8.),
    "contrabassoon": (-8., -6.5, 4.7, 4.2, 6.2, 8., 8., 6.7),
    "cor_anglais": (2.1, 0., -3.4, -8., -5., -6.9, 1.2, 8.),
    "cymbal": (8., 8., 8., 8., 8., 5.4, -8., -8.),
    "eb_clarinet": (-8., -8., -8., -4.4, 2.3, 4.2, 8., 8.),
    "flute": (-1.8, -5.4, -8., -6.9, 3.9, 8., -0.2, -8.),
    "french_horn": (-8., -8., 7.8, 8., 0.2, -6.2, -8., -8.),
    "harp": (1.2, 5., 7.7, 8., 6.5, -0.5, -4.1, -7.5),
    "oboe": (2.1, 4.2, 5., 2.3, 1.4, 0.8, -5.2, -8.),
    "piano": (8., 8., 3.8, -3.7, -8., -8., -0.7, 8.),
    "piccolo": (0.4, -1., -2.8, -4.7, -4.5, 2.1, 3.1, 5.4),
    "saxophone": (-8., -5.9, 1.8, -2.1, -8., 0.6, 8., 8.),
    "snare_drum": (3.7, -4.3, -8., -5.7, 2.8, 8., 2.1, -8.),
    "timpani": (8., -2., -8., -4.3, 8., 8., 0.5, -7.),
    "trombone": (-6.7, -8., -0.5, 8., 8., -5.9, -8., -8.),
    "trumpet": (-0.6, 0.3, 2.1, 8., 8., 4.9, -3.5, -8.),
    "tuba": (-8., 0.5, 8., 8., 1.2, -2.3, -4., -6.9),
}


def sections(gains):
    """Stable, causal, constant-Q peaking sections at the native audio rate."""
    w = 2*np.pi*CENTERS/FS
    a = np.sin(w)/(2*1.15)
    g = 10**(np.asarray(gains)/40)
    m = -2*np.cos(w)
    sos = np.column_stack((1+a*g, m, 1-a*g, 1+a/g, m, 1-a/g))
    return sos/sos[:, 3:4]


def response(name):
    """Second-order sections, or None for an instrument without one."""
    if name == "glockenspiel":
        # Cross-pitch calibration favored changing decay alone.
        return None
    if name == "contrabass_clarinet":
        # Uncalibrated radiation hypothesis for the long cylinder.
        corner = .14*WIND[name][1]
        return butter(1, corner, btype="highpass", fs=FS, output="sos")
    # The full boost sometimes favored the second harmonic over the
    # bassoon fundamental. Retain a margin for fluctuating pressure.
    weight = .8 if name == "bassoon" else 1.
    return sections(weight*np.asarray(GAINS[name]))
