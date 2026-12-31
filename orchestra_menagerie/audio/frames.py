"""Common interface, sample clock and resonator banks."""
from functools import cache
from math import floor, isfinite
from numbers import Real
from operator import index

import numpy as np

from .engine import FS, solver


def in_range(value, low, high):
    """True for a finite real number between the limits."""
    return isinstance(value, Real) and not isinstance(value, bool) and low <= value <= high


@cache
def _registry():
    from .bowed import BODY, BowedStream
    from .brass import BRASS, BrassStream
    from .keys import HarpStream, KeyStream
    from .percussion import PERCUSSION, ImpactStream
    from .woodwinds import WIND, WindStream
    return {**dict.fromkeys(BODY, BowedStream), **dict.fromkeys(BRASS, BrassStream),
            **dict.fromkeys(WIND, WindStream), "harp": HarpStream, "piano": KeyStream,
            "celesta": KeyStream, **dict.fromkeys(PERCUSSION, ImpactStream)}


@cache
def _keyed():
    from .keywork import VOICE, KeyworkStream
    return dict.fromkeys(VOICE, KeyworkStream)


def instruments():
    """Names of the 28 instruments that make sound."""
    return tuple(_registry())


class AcousticInstrument:
    """One playing instrument. Keep it alive for the whole performance.

    radiation="native" returns the raw simulated sound. "listening" adds a fixed
    response, for most instruments fitted to recordings. The glockenspiel has
    none. Each family documents its own step() arguments. full_keys=True selects the full-key variant of the
    piccolo, flute, oboe, clarinet or bassoon.
    """

    def __new__(cls, name, *args, full_keys=False, **kwargs):
        if cls is AcousticInstrument:
            cls = (_keyed() if full_keys else _registry()).get(name)
            if cls is None:
                raise ValueError(f"No sound model for {name!r}")
        return super().__new__(cls)


class FrameStream(AcousticInstrument):
    """Sample clock and optional listening filter of the non-bowed families."""

    def __init__(self, name, sample_rate=FS, *, seed=0, radiation="native"):
        if index(sample_rate) != FS:
            raise ValueError("This instrument runs at 48000 Hz only")
        if radiation not in ("native", "listening"):
            raise ValueError("Expected native or listening radiation")
        self.name = name
        self._seed = index(seed)
        self._sos = None
        if radiation == "listening":
            from .listening import response
            self._sos = response(name)
        self.reset()

    @property
    def sample_rate(self):
        return FS

    def reset(self):
        self._remainder = 0.
        if self._sos is not None:
            self._filter = Sections(self._sos)
        self._reset()

    def _advance(self, dt, *args):
        span = float(dt)*FS
        if not isfinite(span) or span <= 0 or span > 60*FS:
            raise ValueError("Expected dt in (0, 60] seconds")
        total = self._remainder + span
        n = floor(total + 1e-10)
        phase = np.minimum(1., (np.arange(1, n+1)-self._remainder)/span)
        audio = self._render(phase, *args)
        self._remainder = total-n
        if self._sos is not None and n:
            audio = self._filter.run(audio)
        return audio


class ModalBank:
    """Independent cosine/sine coordinates with common additional contact loss."""

    @staticmethod
    def _rows(rows):
        m = np.asarray(list(rows), dtype=float)
        if (m.ndim != 2 or m.shape[1] != 4 or not np.isfinite(m).all()
                or np.any(m[:, 0] < 0) or np.any(m[:, 1] <= 0)):
            raise ValueError("Expected rows of Hz, loss per second, cosine, sine")
        return m[m[:, 0] < .46*FS]

    def __init__(self, rows):
        m = self._rows(rows)
        self._grid = m[:, :2].copy()
        angle = 2*np.pi*m[:, 0]/FS
        decay = np.exp(-m[:, 1]/FS)
        self._state = np.column_stack((decay*np.cos(angle), decay*np.sin(angle), m[:, 2:]))
        self._engine = solver()

    @property
    def active(self):
        return bool(np.any(np.abs(self._state[:, 2:]) > 1e-25))

    def clear(self):
        self._state[:, 2:] = 0.

    def add(self, rows):
        m = self._rows(rows)
        if not np.array_equal(m[:, :2], self._grid):
            raise ValueError("Cannot change frequencies or losses of an active bank")
        self._state[:, 2:] += m[:, 2:]

    def run(self, n, damping=0.):
        y = np.zeros((n, 1))
        if n:
            # Extra damping commutes with all modal rotations. Apply it after
            # summation, then attenuate both coordinates for the next block.
            if isinstance(damping, np.ndarray) and damping.shape == (n,):
                extra = damping
            elif np.isscalar(damping) and not damping:
                self._engine.modes_run(n, len(self._state), self._state, y)
                return y[:, 0]
            else:
                extra = np.broadcast_to(np.asarray(damping, float), (n,))
            if not np.isfinite(extra).all() or np.any(extra < 0.):
                raise ValueError("Expected finite nonnegative damping")
            self._engine.modes_run(n, len(self._state), self._state, y)
            if extra.any():
                gain = np.exp(-np.cumsum(extra)/FS)
                y[1:, 0] *= gain[:-1]
                self._state[:, 2:] *= gain[-1]
        return y[:, 0]


class Sections:
    """Keep normalized biquad coefficients and state together across calls."""

    def __init__(self, coefficients, direct=1., parallel=False):
        sos = np.asarray(coefficients, float)
        if sos.ndim != 2 or sos.shape[1] != 6 or not np.all(sos[:, 3] == 1.):
            raise ValueError("Expected normalized second-order sections")
        self._bank = np.column_stack((sos, np.zeros((len(sos), 2))))
        self._run = solver().sections_run
        self._direct = direct
        self._parallel = parallel

    def run(self, x):
        src = np.ascontiguousarray(x, dtype=float).reshape(-1, 1)
        out = np.empty_like(src)
        self._run(len(src), len(self._bank), self._bank, src, out, self._direct, self._parallel)
        return out[:, 0]


class Soundboard(Sections):
    """Parallel body resonances from rows of Hz, Q and gain."""

    def __init__(self, modes, floor=0.):
        sections = []
        for f, q, gain in modes:
            a = np.pi*f/q
            w = np.sqrt((2*np.pi*f)**2-a*a)
            decay = np.exp(-a/FS)
            c = decay*np.cos(w/FS)
            s = decay*np.sin(w/FS)
            floor -= gain*a/FS
            scale = 2*gain*a/FS
            sections.append((scale, scale*(-c-a/w*s), 0., 1., -2*c, decay**2))
        super().__init__(sections, floor, parallel=True)
