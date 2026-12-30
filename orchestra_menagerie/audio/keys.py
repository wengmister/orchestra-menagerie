"""Harp strings released by a finger, piano and celesta notes struck by a hammer."""
from dataclasses import dataclass
import math
from numbers import Integral

import numpy as np

from .._data import MODELS
from ..generator.keyboards import (PLUCK_FRACTION, harp_courses, piano_length,
                                   strike_fraction, unisons)
from .frames import FrameStream, ModalBank, Soundboard, in_range

# Body resonances as (Hz, Q, gain), then the direct level.
HARP_BOARD = (((155,6,.8),(360,4,.82),(730,5,.66),(1600,3,.42)), .28)
PIANO_BOARD = (((112,5,.43),(235,6,.55),(520,3,.58),(1200,3,.45)), .48)


def harp_modes(s, displacement, point):
    """Bridge force from the lateral displacement of one course at release."""
    p = MODELS["harp"]
    # Sine expansion of two straight segments meeting at the fingertip.
    modes = []
    for n in range(1,55):
        amplitude = 2*displacement*math.sin(math.pi*n*point)/(math.pi**2*n*n*point*(1-point))
        bridge = s.tension*amplitude*math.pi*n/s.length
        loss = p["loss_per_s"]*.65+.008*n*n+.00017*n*s.hz
        modes.append((n*s.hz,loss,bridge,0.))
    return modes


def key_modes(name, note, speed):
    """Wire or plate mode response to a crown arriving at the given speed."""
    p = MODELS[name]
    f = 440*2**((note-69)/12)
    impulse = .001*p["hammer_g"]*speed
    if name=="celesta":
        modes = [(f*r,1.9+r*.68,0,impulse*g) for r,g in
                 ((1,1),(2.731,.25),(5.33,.09),(8.72,.035))]
    else:
        length = piano_length(p,note)
        position = strike_fraction(note)
        # Pinned stiff wire. Estimate core radius and string tension.
        radius = .00045
        b = math.pi**3*2e11*radius**4/(4*690*length**2)
        modes = []
        for detune in {1:(0,),2:(-1.,1.),3:(-1.4,0.,1.1)}[unisons(note)]:
            for n in range(1,64):
                hz = f*n*math.sqrt((1+b*n*n)/(1+b))*2**(detune/1200)
                if hz>18000:
                    break
                coupling = math.sin(n*math.pi*position)
                hardness = 750+460*speed
                gain = impulse*coupling/(n**1.12*(1+(hz/hardness)**2))
                modes.append((hz,.68+.001*hz+.015*n*n,0.,gain))
    return modes


@dataclass(frozen=True)
class KeyContact:
    """Key index from the bass end, crown rise (m) and upward speed (m/s)."""
    key: int
    rise: float
    velocity: float


@dataclass(frozen=True)
class HarpContact:
    """String index from the bass end, lateral +Y deflection (m), board fraction."""
    string: int
    displacement: float
    point: float = PLUCK_FRACTION


def _index(i, count, seen):
    if not isinstance(i, Integral) or isinstance(i, bool) or not 0 <= i < count or i in seen:
        raise ValueError(f"Use each physical index 0 through {count-1} at most once")
    return int(i)


class KeyStream(FrameStream):
    """Trigger on a rising hammer, sum overlapping wire or bar motion, damp on return."""

    def _reset(self):
        self._p = MODELS[self.name]
        self._stroke = .001*self._p["blow_mm"]
        self._board = Soundboard(*PIANO_BOARD) if self.name == "piano" else None
        self._banks = {}
        self._previous = {}
        self._spent = set()
        self._pedal = 0.

    def step(self, *, dt, key_contacts=(), sustain=0.):
        """Supply all displaced crowns and the piano sustain hinge angle (rad).

        Position and signed speed are relative to the instrument. An omitted
        key returns to rest. Hold a key by continuing to report its position.
        """
        # Allow a little overshoot at the compliant joint limits.
        if not in_range(sustain, -.005, .19) or (self.name != "piano" and sustain != 0.):
            raise ValueError("Only the piano has a sustain pedal with 0–0.18 rad travel")
        end = {}
        for c in key_contacts:
            if not isinstance(c, KeyContact):
                raise ValueError("Expected KeyContact")
            i = _index(c.key, self._p["keys"], end)
            if not (in_range(c.rise, -.002, 1.15*self._stroke) and in_range(c.velocity, -30., 30.)):
                raise ValueError("Invalid hammer crown rise or velocity")
            end[i] = KeyContact(i, float(c.rise), float(c.velocity))
        return self._advance(dt, end, float(sustain))

    def _render(self, phase, end, sustain):
        n = len(phase)
        y = np.zeros(n)
        pedal = self._pedal + phase*(sustain-self._pedal)
        hit = .94*self._stroke  # Just before the hammer reaches the string.
        for i in sorted(self._previous.keys() | end.keys() | self._banks.keys()):
            start = self._previous.get(i)
            stop = end.get(i)
            a = start.rise if start else 0.
            b = stop.rise if stop else 0.
            j = n
            rows = None
            if b <= .30*self._stroke:
                self._spent.discard(i)
            elif i not in self._spent and a < hit <= b:
                self._spent.add(i)
                fraction = (hit-a)/(b-a)
                speed = stop.velocity
                if start:
                    speed = start.velocity + fraction*(speed-start.velocity)
                if speed > 0.:
                    rows = key_modes(self.name, self._p["first_midi"]+i, speed)
                    j = np.searchsorted(phase, fraction-1e-12)
            bank = self._banks.get(i)
            if bank is None and rows is None:
                continue
            # Damper lift is an acoustic proxy for the reduced action. A
            # partial pedal attenuates damper pressure on all piano strings.
            rise = a + phase*(b-a)
            lift = np.maximum(rise/(.2*self._stroke), pedal/.09)
            damping = 16.*np.clip(1.-lift, 0., 1.)
            if bank is not None and j:
                y[:j] += bank.run(j, damping=damping[:j])
            if rows is not None:
                if bank is None:
                    bank = self._banks[i] = ModalBank(rows)
                else:
                    bank.add(rows)
                # A crossing after the last output time of this frame
                # leaves the new impulse pending at the next audio sample.
                if j < n:
                    y[j:] += bank.run(n-j, damping=damping[j:])
            if not bank.active:
                del self._banks[i]
        self._previous, self._pedal = end, sustain
        return self._board.run(y) if self._board is not None and n else y


class HarpStream(FrameStream):
    """Release the measured deflection of each held string into its own modes."""

    def _reset(self):
        self._courses = harp_courses(MODELS[self.name])
        self._board = Soundboard(*HARP_BOARD)
        self._held = {}
        self._banks = {}

    def step(self, *, dt, harp_contacts=()):
        """Report contacts while held. Omit a string to let go at frame start.

        The last measured shape sets the free displacement. A new contact
        damps motion, including a touch with zero lateral displacement.
        """
        end = {}
        for c in harp_contacts:
            if not isinstance(c, HarpContact):
                raise ValueError("Expected HarpContact")
            i = _index(c.string, len(self._courses), end)
            if not (in_range(c.displacement, -.025, .025) and
                    in_range(c.point, 0., 1.) and .01 < c.point < .99):
                raise ValueError("Invalid string displacement or pluck position")
            end[i] = HarpContact(i, float(c.displacement), float(c.point))
        return self._advance(dt, end)

    def _render(self, phase, end):
        for i in self._held.keys() - end.keys():
            c = self._held[i]
            if c.displacement:
                rows = harp_modes(self._courses[i], c.displacement, c.point)
                if i in self._banks:
                    self._banks[i].add(rows)
                else:
                    self._banks[i] = ModalBank(rows)
        self._held = end
        n = len(phase)
        y = np.zeros(n)
        if not n:
            return y
        for i in sorted(self._banks):
            bank = self._banks[i]
            y += bank.run(n, damping=120. if i in end else 0.)
            if not bank.active:
                del self._banks[i]
        return self._board.run(y)
