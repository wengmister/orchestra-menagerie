"""Listening response of the bowed strings.

A fixed set of body resonances per instrument, driven by the solved bridge
force and bow contact. Levels are relative. Nothing here acts on the strings.
"""
from functools import lru_cache

import numpy as np

from .._data import MODELS
from ..generator.strings import courses

# Lowest body modes in Hz, then the center of the broad bridge hill.
BODY = {
    "violin": ((271, 396, 460, 477, 522), 2550),
    "viola": ((233, 360, 404, 499), 1980),
    "cello": ((94, 171, 197), 1440),
    "double_bass": ((63, 98), 820),
}
# Low-mode Q and radiating amplitudes, in the order of BODY. The pressure
# model is independent of the mechanical admittance shared by both observers.
LOW = {
    "violin": ((21, 17, 24, 21, 18), (2.3, .77, 1.8, 1.2, 1.9)),
    "viola": ((21, 17, 24, 18), (2.3, .77, 1.8, 1.9)),
    "cello": ((21, 24, 18), (2.3, 1.8, 1.9)),
    "double_bass": ((21, 18), (2.3, 1.9)),
}

# Peak amplitudes in dB, soft then strong excitation, in ascending frequency.
# Derived from IRCAM TinySOL 4.0 (Cella et al., CC BY 4.0).
PROFILE = {
    "viola": (
        (-14.18, -3.64, 10.04, 15.33, 10.93, 4., 12.04, 4.1, 12.47, 11.07, 11.44, 9.55, 5.84, 1.56),
        (-12.28, 4.65, 18., 12.96, 13.39, 4.42, 8.46, 2.03, 4.62, 8.53, 7.54, 9.5, 5.07, .6)),
    "cello": (
        (5.63, 17.97, 6.66, 18., 3.46, 7.46, 15.05, 3.4, -5.01, -6.18, -1.5, 4.91, 1.3, 4.74),
        (3.5, 18., 18., 4.93, 2.6, 3.17, 4.29, 4.69, -3.22, -3.55, .49, 6.17, 1.23, 5.08)),
    "double_bass": (
        (-4.87, 4.97, 18., 18., 7.1, 8.39, 7.12, -6.97, -14.8, -17.38, -16.99, -15.07, -12.65, -9.95),
        (2.1, 9.49, 18., 18., 7.75, 5.62, 1.67, -9.34, -15.53, -17.64, -17.1, -15., -10.85, -1.81)),
}


@lru_cache(maxsize=4)
def geometry(name):
    """Relative hill frequency and characteristic string impedance."""
    def impedance(key):
        wires = courses(key, MODELS[key])
        return np.prod([np.sqrt(w.density*w.tension) for w in wires])**.25

    hill = BODY[name][1]/BODY["violin"][1]
    z = impedance(name)/impedance("violin")
    return hill, z


def bank(name):
    """Pressure resonances, quality factors and peak amplitudes."""
    signature, _ = BODY[name]
    low_q, low_gain = LOW[name]
    ratio, _ = geometry(name)
    # An irregular upper bank under broad formants. Indexing by mode keeps
    # the same instrument across render seeds, notes and control blocks.
    i = np.arange(78)
    spacing = 84.*ratio
    start = signature[-1] + 103*ratio
    upper = start + spacing*i + 19*ratio*np.cos(i*3.73)
    q = 16 + 20*(1-np.exp(-i/13)) + 8*np.sin(1.7*i)**2
    if name == "cello":
        # Two broad admittance hills in Woodhouse, Euphonics §5.3 Fig. 16.
        # The amounts radiated in those bands are design choices.
        envelope = np.interp(upper, [215, 500, 1000, 1500, 2150, 2800, 4400],
                             [1.34, .89, 1.33, .94, 1.27, .74, .30])
    else:
        anchors = ratio*np.array([550, 850, 1350, 1820, 2550, 3000, 3950, 5000, 7400])
        anchors[0] = signature[-1] + 28*ratio
        envelope = np.interp(upper, anchors, [1.34, 1.02, .89, .84, 1.33, 1.27, 1.04, .74, .30])
    # Correct for modal overlap using the integral of a squared narrow
    # bandpass (pi*f/2Q). The power factor retains the valleys between peaks.
    peak = envelope*(1+.28*np.sin(2.39*i+.7))*np.sqrt(2*spacing*q/(np.pi*upper))
    f = np.r_[signature, upper]
    q = np.r_[low_q, q]
    return f, q, np.r_[low_gain, peak]


def supports(name, f):
    """Overlapping broad bands, below and between the resonances."""
    lo = {"viola": 130., "cello": 65., "double_bass": 41.}[name]
    centers = np.geomspace(lo, .97*f[-1], 14)
    return centers, np.full_like(centers, 6.)


def voiced(name, f, q, gain):
    centers, widths = supports(name, f)
    support = 10**(np.asarray(PROFILE[name])/20)
    if name == "viola":
        # A moving string partial should pass through distinct peaks even
        # during a small roll. Narrow the signatures, upper modes and broad
        # supports, preserving approximate bandpass area with sqrt(Q ratio).
        # Separately favor the individual resonances over the broad support.
        ratio = np.where(f <= 550., 2.5, 3.)
        q = q*ratio
        gain = gain*np.sqrt(ratio)*2.3
        widths *= 1.5
        support *= np.sqrt(1.5)
    ix = np.argsort(np.r_[f, centers])
    peaks = np.column_stack((np.broadcast_to(gain, (2, len(f))), support))
    # Common headroom across dynamics. Keep identical poles in both projections.
    return np.r_[f, centers][ix], np.r_[q, widths][ix], .25*peaks[:, ix]


def factor(f, q, peak, eta, rate):
    """Causal pressure weights for a nonnegative sum of dissipated powers."""
    if not np.all(np.isfinite(eta) & (eta >= 0.)) or not np.any(eta > 0.):
        raise ValueError("Expected nonnegative radiation weights with some positive power")

    # Bilinear frequency s=(1-z^-1)/(1+z^-1), D=s²+g*s/Q+g².
    # Rescale s and g together for FFT resolution at low resonances.
    g = np.tan(np.pi*f/rate)
    g /= np.sqrt(g[0]*g[-1])
    n = 8192
    z = np.exp(-2j*np.pi*np.arange(n//2+1)/n)
    d0, d1, d2 = (1-z)**2, 1-z*z, (1+z)**2
    # Strip the shared DC/Nyquist zeros before log spectral factorization.
    power = sum(e*r*(u/v)**2 / abs(d0+(u/v)*d1+u*u*d2)**2
                for e,r,u,v in zip(eta,peak,g,q))
    cepstrum = np.fft.irfft(np.log(power))[:n//2+1]
    cepstrum[[0,-1]] *= .5

    # Match the residues at the stable poles p. At each p the desired
    # pressure factor has numerator a*g*s+b*g². Evaluating its reflected
    # partner at -p gives a+b*g/p = eta*peak/(2*Q*P(-p)).
    p = g*(-.5/q+1j*np.sqrt(1-.25/q**2))
    mirror = (1+p)/(1-p)
    reflected = (1-mirror**2)*np.exp(np.polynomial.polynomial.polyval(mirror, cepstrum))
    ratio = eta*peak/(2*q*reflected)
    b = ratio.imag/(g/p).imag
    a = ratio.real-b*(g/p).real
    return a, b


@lru_cache(maxsize=32)
def pressure_modes(rate, name):
    """Rows of Hz, Q and pressure weights, soft then strong playing if fitted."""
    f, q, gain = bank(name)
    if name != "violin":
        f, q, gain = voiced(name, f, q, gain)
        if name == "cello":
            # Ease the low-end boost on quiet strokes only.
            gain[0] *= 10**(np.interp(f, [145., 250.], [-1.5, 0.])/20)
        elif name == "double_bass":
            # Support the low register and leave room for the bow noise.
            db = np.interp(f, [48., 63., 93., 125., 280., 520., 950., 1900.],
                           [0., 4., 4., -1., -2., 1., 2., 3.])
            gain *= 10**(db/20)
    columns = [f, q]
    for level in np.atleast_2d(gain):
        columns.extend(factor(f, q, level**2, np.ones_like(f), rate))
    modes = np.column_stack(columns)
    modes.flags.writeable = False
    return modes
