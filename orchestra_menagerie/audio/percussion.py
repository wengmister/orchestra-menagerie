"""Drums, cymbal and glockenspiel: free modes excited by measured impulses."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from math import floor
from numbers import Integral

import numpy as np
from numpy.polynomial.legendre import legval
from scipy.signal import lfilter

from .._data import MODELS
from .engine import FS
from .frames import FrameStream, ModalBank, in_range

PERCUSSION = ("snare_drum", "bass_drum", "cymbal", "timpani", "glockenspiel")


@dataclass(frozen=True)
class ImpactContact:
    impulse: float    # transferred normal momentum in N s
    surface: int = 0  # strike0..strike31 on glockenspiel, otherwise 0
    offset: float = 0.  # seconds from the start of this control frame


@dataclass(frozen=True)
class DamperContact:
    force: float      # normal muting load in N
    surface: int = 0


def bending(length, thickness, wave, *, poisson=.285, order=28):
    """First nine free bends, Hz and displacement Legendre coefficients.

    Length and thickness in metres, wave = sqrt(E / density) in m/s.
    Per-unit-mass kinetic normalization includes rotation. Evaluate a row
    with legval(2*x - 1, row) at a fractional station x from the left.
    """
    if not (np.isfinite([length,thickness,wave]).all() and
            0 < thickness < length and wave > 0 and -1 < poisson < .5 and order >= 24):
        raise ValueError("Invalid beam or expansion order")
    # Rayleigh-Ritz in orthonormal Legendre functions on [0,1]. D maps
    # coefficients to those of the derivative with respect to x/L.
    n = np.arange(order)
    scale = np.sqrt(2*n+1)
    gap = n[None,:]-n[:,None]
    d = 2*np.outer(scale,scale)*((gap>0) & (gap%2==1))
    # Generalized displacements w and r*theta with r=sqrt(I/A).
    # Both mass blocks reduce to identity. Cowper rectangular shear factor.
    kappa = 10*(1+poisson)/(12+11*poisson)
    shear = np.hstack((d, -np.eye(order)*np.sqrt(12)*length/thickness))
    stiffness = kappa/(2*(1+poisson))*(shear.T@shear)
    stiffness[order:,order:] += d.T@d
    values, vectors = np.linalg.eigh(stiffness)
    # Discard the two rigid motions, fix sign by upward left-end motion.
    frequencies = np.sqrt(values[2:11])*wave/(2*np.pi*length)
    shapes = vectors[:order,2:11].T*scale
    shapes *= np.sign(shapes@((-1.)**n))[:,None]
    return frequencies, shapes


@lru_cache(maxsize=32)
def bar_modes(note):
    """Center-impact response as (Hz, loss per second, relative amplitude)."""
    p = MODELS["glockenspiel"]
    if note not in range(p["midi_min"],p["midi_max"]+1):
        raise ValueError("Select an available bar")
    f = p["pitch_hz"]*2**((note-69)/12)
    wave = np.sqrt(1e9*p["modulus_gpa"]/p["density"])
    w,h = .001*p["bar_mm"],.001*p["thickness_mm"]
    # Length of a free bar with this section and pitch.
    length = 4.730040745*np.sqrt(wave*h/(2*np.pi*np.sqrt(12)*f))
    frequencies, shapes = bending(length,h,wave)
    # Average the radiation of a baffled strip over pairs of width stations,
    # using the symmetry of their offsets.
    nx,ny = 48,8
    x = (np.arange(nx)+.5)/nx
    dy = w*np.arange(ny)/ny
    separation = np.hypot(length*np.subtract.outer(x,x)[:,:,None],dy)
    weights = np.r_[ny,2*np.arange(ny-1,0,-1)]/ny**2
    rows = []
    for ratio,c in zip((frequencies/frequencies[0])[::2],shapes[::2]):
        hz = f*ratio
        if hz >= .46*FS:
            continue
        k = 2*np.pi*hz/343
        v = legval(2*x-1,c)
        kernel = np.sinc(k*separation/np.pi)@weights
        efficiency = k*k*w*length/(2*np.pi*nx**2)*(v@kernel@v)
        radiation = 1.2*343*efficiency/(p["density"]*h)
        support = np.pi*hz/p["q"]*legval(2*.27584,c)**2
        loss = np.pi*hz*1e-4+radiation+support
        rows.append((hz,loss,legval(0.,c)*np.sqrt(efficiency)))
    return tuple(rows)


def kettle_modes(f):
    """Interpolate modal frequency and decay rate for a 26 inch timpano."""
    rows = [
        # measured Hz at 107, 145, 172 Hz tuning, then T60 at 145 and 172, gain
        (107,145,172,2.3,.8,1.), (161,218,258,3.7,1.7,.77),
        (211,287,340,4.6,2.7,.42), (261,354,420,4.3,1.7,.28),
        (310,421,501,4.1,2.6,.21), (94,128,140,.4,.3,.12)]
    for low,mid,high,t1,t2,amp in rows:
        hz = np.interp(f,[107,145,172],[low,mid,high])
        rate = np.interp(f,[145,172],[1/t1,1/t2])*min(1.,f/145)
        yield hz,np.log(1000)*rate,amp


def drum_loss(name,hz):
    p = MODELS[name]
    if name=="snare_drum":
        # Estimated transverse wave speed from the first circular mode.
        k = 2.404826/(p["span_mm"]*.0005)*hz/p["pitch_hz"]
        return .5*(20+.0005*k*k)
    if name=="cymbal":
        # Structural loss plus support damping constrained at the lowest mode.
        return .00042*hz+p["pitch_hz"]*(np.pi/p["q"]-.00042)
    # Both coupled heads have the same viscous damping per unit mass.
    # The upper cavity-split mode therefore shares the low mode decay.
    return np.pi*(p["pitch_hz"] if hz==p["upper_hz"] else hz)/p["q"]


def strike_modes(name, surface, rng):
    """Rows of Hz, loss per second, cosine and sine weight per unit impulse."""
    p = MODELS[name]
    if name == "glockenspiel":
        rows = []
        for f, loss, gain in bar_modes(p["midi_min"] + surface):
            w = np.sqrt((2*np.pi*f)**2-loss**2)
            rows.append((w/(2*np.pi), loss, gain, -gain*loss/w))
        return np.asarray(rows)
    f = p["pitch_hz"]
    if name == "timpani":
        return np.array([(h, loss, 0., gain) for h, loss, gain in kettle_modes(f)])
    if name == "cymbal":
        # Measured low modes plus a statistically dense upper plate spectrum.
        freqs = np.r_[[f, 99, 145, 188, 285, 977, 1864], rng.uniform(450, 15500, 340)]
        partials = [(h, rng.uniform(-1, 1)*min(h/1850, 1)/(1+(h/10500)**2)) for h in freqs]
    elif name == "snare_drum":
        partials = [(f, 1), (p["upper_hz"], .68), (275, .42), (340, .32), (482, .27), (810, .18)]
    else:
        partials = [(f, 1), (p["upper_hz"], .36), (76, .52), (82, .42),
                    (120, .23), (160, .19), (198, .13), (240, .09)]
    return np.array([(h, drum_loss(name, h), 0., gain) for h, gain in partials])


def _aged(rows, impulse, age):
    """Propagate just the new impulse to its first audio sample."""
    f, loss, x, y = rows.T
    angle = (2*np.pi*age)*f
    c, s = np.cos(angle), np.sin(angle)
    gain = impulse*np.exp(-loss*age)
    return np.column_stack((f, loss, gain*(c*x+s*y), gain*(c*y-s*x)))


class ImpactStream(FrameStream):
    """Stateful percussion with independent ringing at each strike station."""

    def _reset(self):
        p = MODELS[self.name]
        self._count = p["midi_max"] - p["midi_min"] + 1 if "bar_mm" in p else 1
        self._rng = np.random.default_rng(self._seed)
        self._voices = {}
        self._force = np.zeros(self._count)
        self._wire = 0.
        self._rms = np.zeros(1)
        self._buzz = np.zeros(5)
        if self.name in ("bass_drum", "timpani"):
            self._attack = ModalBank([(0., 120., 0., 0.)])

    def _surface(self, value):
        if not isinstance(value, Integral) or isinstance(value, bool) or not 0 <= value < self._count:
            raise ValueError("Unknown percussion strike station")
        return int(value)

    def step(self, *, dt, impact_contacts=(), damper_contacts=(), wire_velocity=None):
        """Pass each measured impulse once. For a resolved force pulse pass
        force × substep and the substep midpoint as offset. Multiple impulses
        may share a surface. Resupply damper loads and signed snare wire
        velocity (m/s) each frame. An omitted velocity releases the wire drive.
        """
        events = defaultdict(list)
        for contact in impact_contacts:
            if not isinstance(contact, ImpactContact):
                raise ValueError("Expected ImpactContact")
            i = self._surface(contact.surface)
            if not (in_range(contact.impulse, 0., 100.) and in_range(contact.offset, 0., dt)):
                raise ValueError("Invalid strike impulse or offset")
            if contact.impulse:
                events[i].append((float(contact.offset), float(contact.impulse)))
        force = np.zeros(self._count)
        for contact in damper_contacts:
            if not isinstance(contact, DamperContact):
                raise ValueError("Expected DamperContact")
            i = self._surface(contact.surface)
            if not in_range(contact.force, 0., 1000.):
                raise ValueError("Invalid muting force")
            force[i] += contact.force
        if wire_velocity is not None:
            if self.name != "snare_drum" or not in_range(wire_velocity, -100., 100.):
                raise ValueError("Expected signed snare wire velocity in m/s")
        return self._advance(dt, events, force, 0. if wire_velocity is None else float(wire_velocity))

    def _render(self, phase, events, force, wire):
        for i in events:
            if i not in self._voices:
                rows = strike_modes(self.name, i, self._rng)
                bank = ModalBank(rows)
                bank.clear()
                self._voices[i] = rows, bank
        n = len(phase)
        out = np.zeros(n)
        attack = self.name in ("timpani", "bass_drum")
        noise = self._rng.normal(size=n) if attack else None
        for i in sorted(self._voices):
            rows, bank = self._voices[i]
            if not bank.active and i not in events:
                continue
            # A passive mute adds a saturating loss rate, in 1/s. This is
            # a listening approximation of hand damping at the strike site.
            load = self._force[i] + phase*(force[i]-self._force[i])
            damping = 80*load/(1+load)
            start = 0

            def ring(end):
                if end > start:
                    loss = damping[start:end]
                    out[start:end] += bank.run(end-start, damping=loss)
                    if attack:
                        out[start:end] += noise[start:end]*self._attack.run(end-start, damping=loss)

            for offset, impulse in sorted(events.get(i, ())):
                # Strictly after contact. An event past the last sample adds
                # to the bank for the next call, even in a zero-sample frame.
                event = self._remainder + offset*FS
                end = floor(event+1e-10)
                age = (end+1-event)/FS
                ring(end)
                start = end
                bank.add(_aged(rows, impulse, age))
                if attack:
                    self._attack.add([(0., 120., .15*impulse*np.exp(-120*age), 0.)])
            ring(n)
        self._force = force
        if self.name == "snare_drum" and n:
            # The wire bundle may never contact the lower head. Only observed
            # wire motion excites the filtered buzz, with 1 ms power smoothing.
            speed = self._wire + phase*(wire-self._wire)
            a = np.exp(-1000/FS)
            power, self._rms = lfilter([1-a], [1., -a], speed**2, zi=self._rms)
            taps = np.diff([0., .18, .55, .8, .55, .18, 0.])
            buzz, self._buzz = lfilter(taps, [1.], self._rng.normal(size=n), zi=self._buzz)
            out += .17*np.sqrt(power)*buzz
        self._wire = wire
        return out
