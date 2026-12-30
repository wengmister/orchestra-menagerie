"""Bowed strings: four coupled waveguides on a moving bridge.

Strings are numbered from low to high. All inputs use SI units.
"""
from ctypes import create_string_buffer
from dataclasses import dataclass
from math import floor, isfinite
from operator import index

import numpy as np

from .._data import MODELS
from ..generator.strings import courses
from .bow_radiation import BODY, geometry, pressure_modes
from .engine import FS, solver
from .frames import AcousticInstrument

NOISE = .55  # Level of the bow noise in the listening response.


@dataclass(frozen=True)
class BowContact:
    string: int
    velocity: float  # signed bow velocity along the hair, m/s
    force: float     # normal force, N
    position: float  # metres from bridge


@dataclass(frozen=True)
class FingerContact:
    string: int
    position: float  # metres from nut
    force: float     # normal force, N


def _body(name):
    """Nominal positive bridge mobility and relative radiation per mode."""
    signature, hill = BODY[name]
    length = MODELS[name]["body_mm"] * .001
    scale = .356 / length
    # Separate low corpus modes. Above them the modes overlap progressively
    # around the bridge hill. All heights and Qs are model assumptions.
    modes = [(f, 24 + 4*(i % 3), .026*scale,
              3.2 if i == 0 else .42 if f == 396 else 1.7)
             for i, f in enumerate(signature)]
    ratios = np.geomspace(1.12*signature[-1]/hill, 3.65, 26)
    for i, ratio in enumerate(ratios):
        f = hill*ratio*(1. + .023*np.sin(i*2.4))
        q = 4. + 12./(1. + (ratio/.67)**2)
        peak = .007*scale*(1. + .65*np.exp(-((ratio-1.)/.32)**2))
        weight = (.85 + .23*np.cos(i*1.9)) / (1. + (ratio/2.15)**2)
        modes.append((f, q, peak, weight))
    corner = np.sqrt(2)*343/(2*np.pi*.25*length)
    return np.array(modes), corner, 1.5*hill


def _course(value):
    if isinstance(value, (bool, np.bool_)) or not 0 <= index(value) < 4:
        raise ValueError("String index must be 0 through 3, low to high")
    return index(value)


class BowedStream(AcousticInstrument):
    """Violin, viola, cello or double bass.

    ribbon_width spreads the bow contact over up to 20 mm of string. The default
    is a point contact. dispersive=True adds bending stiffness to violin strings.
    """

    def __init__(self, name, sample_rate=FS, *, seed=0, radiation="native",
                 ribbon_width=0., dispersive=False):
        if name not in BODY:
            raise ValueError(f"Expected a bowed instrument from {tuple(BODY)}")
        if not 32000 <= index(sample_rate) <= 96000:
            raise ValueError("Expected an integer sample rate from 32000 to 96000 Hz")
        if radiation not in ("native", "listening"):
            raise ValueError("Expected native or listening radiation")
        if not 0. <= ribbon_width <= .020:
            raise ValueError("Bow ribbon width must be between 0 and 20 mm")
        if dispersive and name != "violin":
            raise ValueError("The dispersive string model requires violin")
        self.name = name
        self._rate = index(sample_rate)
        self._seed = index(seed)
        self._listening = radiation == "listening"
        self._strings = np.array([(s.length, np.sqrt(s.tension/s.density),
                                   np.sqrt(s.density*s.tension), ribbon_width,
                                   s.bending/s.tension if dispersive else 0.)
                                  for s in courses(name, MODELS[name])])
        self._engine = solver()
        self.reset()

    @property
    def sample_rate(self):
        return self._rate

    def reset(self):
        """Return to silence and restart the noise sequence."""
        self._state = create_string_buffer(self._engine.stream_bytes())
        t = np.arange(-15, 16)
        fir = np.sinc(.45*t)*np.kaiser(31, 7.)
        modes, corner, cutoff = _body(self.name)
        rate = 2*self._rate  # The strings run at twice the audio rate.
        if self._listening:
            hill, impedance = geometry(self.name)
            corner = 220.*MODELS["violin"]["body_mm"]/MODELS[self.name]["body_mm"]
            cutoff = 6200.*hill
        if not self._engine.stream_init(self._state, rate, self._seed, self._strings, len(modes),
                                        modes, corner, cutoff, (fir/fir.sum()).reshape(1, -1)):
            raise ValueError("Geometry or mode bank exceeds native solver capacity")
        if self._listening:
            rows = pressure_modes(rate, self.name)
            if not self._engine.stream_listening(self._state, rate, self._seed, *rows.shape, rows,
                                                 NOISE, hill, impedance):
                raise ValueError("Listening response exceeds native solver capacity")
            if self.name != "violin":
                scale = BODY[self.name][1]/BODY["cello"][1]
                gain = {"viola": .58, "cello": 1., "double_bass": .28}[self.name]
                self._engine.stream_presence(self._state, rate, scale, gain)
        self._previous = np.zeros((4, 5))
        self._present = np.zeros((4, 2), dtype=bool)
        self._remainder = 0.
        self.last_incident = np.empty((0, 4))

    def _run(self, frames):
        if frames.shape != (len(frames), 4, 5):
            raise ValueError("Expected five controls per string and audio frame")
        out = np.empty((len(frames), 5))
        self._engine.stream_run(self._state, len(frames), frames.reshape(-1, 20), out)
        self.last_incident = out[:, 1:]
        return out[:, 0].copy()

    def step(self, *, dt, bow_contacts=(), finger_contacts=()):
        """Return mono float64 audio. dt is in seconds. One contact per type
        per string. last_incident holds incoming bridge velocities (m/s) for
        the four strings on this block, before the new reflection.
        """
        span = float(dt)*self._rate
        if not isfinite(span) or span <= 0:
            raise ValueError("Expected finite positive dt in seconds")
        end = np.zeros((4, 5))
        present = np.zeros((4, 2), dtype=bool)
        for contacts, finger in ((bow_contacts, False), (finger_contacts, True)):
            for contact in contacts:
                i = _course(contact.string)
                if present[i, int(finger)]:
                    raise ValueError("Supply one effective contact of each kind per string")
                present[i, int(finger)] = True
                if not 0 <= contact.position <= self._strings[i, 0]:
                    raise ValueError("Contact lies outside the string")
                if not isfinite(contact.force) or contact.force < 0:
                    raise ValueError("Expected finite nonnegative normal force")
                if finger:
                    end[i, 3:] = contact.force, contact.position
                else:
                    if not isfinite(contact.velocity):
                        raise ValueError("Expected finite signed velocity")
                    end[i, :3] = contact.velocity, contact.force, contact.position

        # Enter/leave at the last physically defined point. Only force ramps
        # from/to zero. Never sweep a missing finger from the nut.
        start = self._previous.copy()
        # A measured zero-load endpoint still carries position and speed.
        for left, right, defined in ((start, end, self._present), (end, start, present)):
            free = ~defined[:, 0]
            left[free, 0] = right[free, 0]
            left[free, 2] = right[free, 2]
            free = ~defined[:, 1]
            left[free, 4] = right[free, 4]
        total = self._remainder + span
        n = floor(total + 1e-10)
        phase = np.minimum(1., (np.arange(1, n+1)-self._remainder)/span)
        frames = start + phase[:, None, None]*(end-start)
        audio = self._run(frames)
        self._previous = end
        self._present = present
        self._remainder = total-n
        return audio
