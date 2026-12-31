"""Brass: a lip valve on a moving tube, then travelling pressure to the bell."""
from ctypes import create_string_buffer
from functools import lru_cache

import numpy as np

from .._data import MODELS
from .engine import FS, solver
from .frames import FrameStream, in_range

RHO, C, BETA = 1.2, 343., 1.2  # Air density, sound speed, nonlinearity.
STAGES = 160                   # Steepening stages in native/bell.h.
LIP_WIDTH = .012

# Fundamental of the open tube in Hz, cutoff in Hz, peak impedance in Pa s/m^3.
BRASS = {
    "trombone": (58.27, 750, 1.5e7),
    "bass_trombone": (58.27, 650, 1.4e7),
    "trumpet": (116.54, 1480, 1.9e7),
    "french_horn": (43.654, 610, 1.95e7),
    "tuba": (29.135, 410, 1.0e7),
}
# Effective share of the tube that steepens the wave, bore diameter in mm.
BORES = {"trombone": (.70, 13.8938), "bass_trombone": (.70, 14.2748),
         "trumpet": (.70, 11.7), "french_horn": (.51, 12.), "tuba": (.39, 19.)}

# Boundary-layer loss for the tenor bore, Thompson and Strong eqs. 10-13.
RADIUS = MODELS["trombone"]["bore_mm"]*.0005
ETA = 1.81e-5*(1+.4*np.sqrt(.0257/(1006*1.81e-5)))**2
LOSS = np.sqrt(ETA/RHO)/(RADIUS*C)


def tube_ratio(name,slide,valves):
    """Effective tubing length relative to the open instrument."""
    p = MODELS[name]
    pulled = 2*slide/(343/(2*BRASS[name][0]))
    # The trumpet's slide is part of the third valve's loop.
    if name == "trumpet":
        pulled = pulled*valves[2] if len(valves) >= 3 else 0.
    stretch = 1.+pulled
    intervals = {"slide": (5,4)[:len(p.get("rotors_mm",()))],
                 "rotary": (2,1,3,-5), "piston": (2,1,3,5)}[p["family"]]
    if len(valves)>p.get("valves",len(intervals)):
        raise ValueError("Too many valves")
    for q,k in zip(valves,intervals):
        if k<0:
            stretch *= 2**(k*q/12)
        else:
            stretch += q*(2**(k/12)-1)
    return stretch


@lru_cache(maxsize=16)
def wall_kernel(length):
    """Positive causal coefficients of exp(-a sqrt(1-z^-1))."""
    a = length*LOSS*np.sqrt(FS)
    h = np.empty(2048)
    h[0] = np.exp(-a)
    h[1] = .5*a*h[0]
    for n in range(len(h)-2):
        h[n+2] = ((n+.5)*h[n+1]+.25*a*a*h[n]/(n+1))/(n+2)
    h.flags.writeable = False
    return h


class BrassStream(FrameStream):
    """Drive the lip oscillator with pressure and its unforced resonance.

    Piston positions and slide extension are metres. Rotor angles are radians.
    The slide is the handslide of a trombone or the third valve slide of the trumpet.
    The two diagnostics last_pressure and last_flow use Pa and m³/s at the
    mouthpiece. last_opening is the signed lip displacement in metres.
    """

    def _reset(self):
        self._engine = solver()
        self._lips = create_string_buffer(self._engine.lip_bytes())
        self._bell = create_string_buffer(self._engine.bell_bytes())
        self._base, self._cutoff, self._peak = BRASS[self.name]
        self._open = C/(2*self._base)
        self._b, mm = BORES[self.name]
        radius = .0005*mm
        self._z = RHO*C/(np.pi*radius**2)
        self._kernel = wall_kernel(.5*self._b*self._open*RADIUS/radius).reshape(1, -1)
        p = MODELS[self.name]
        self._lip_limit = .001*p["mouth_inner_mm"]
        self._pistons = p["family"] == "piston"
        self._slide = .001*(p["travel_mm"] if p["family"] == "slide" else p.get("slide_mm", 0.))
        self._limit = .001*p["travel_mm"] if self._pistons else np.deg2rad(p["rotation_deg"])
        self._count = p["valves"] if self._pistons else len(p["rotors_mm"])
        self._previous = np.zeros(3+self._count)
        self.last_pressure = self.last_flow = self.last_opening = np.empty(0)

    def step(self, *, dt, pressure=0., lip_hz=None, pistons=None, rotors=None, slide=None):
        """Supply pressure (Pa) and lip stiffness via free lip resonance (Hz).

        Omitted pressure releases breath. Absent mechanism measurements and
        lip tuning hold their last position. Pass explicit zeros for open.
        """
        if not in_range(pressure, 0., 15000.):
            raise ValueError("Expected blowing pressure in 0 to 15000 Pa")
        end = self._previous.copy()
        end[0] = pressure
        if lip_hz is not None:
            if not in_range(lip_hz, 12., 1500.):
                raise ValueError("Expected free lip resonance in 12 to 1500 Hz")
            end[1] = lip_hz
        if pressure and not end[1]:
            raise ValueError("Supply lip_hz before applying pressure")
        if slide is not None:
            if not self._slide or not in_range(slide, -.05*self._slide, 1.05*self._slide):
                raise ValueError("Invalid slide travel in metres")
            end[2] = np.clip(slide, 0., self._slide)
        values, wrong = (pistons, rotors) if self._pistons else (rotors, pistons)
        if wrong is not None:
            raise ValueError("Supply pistons for piston valves and rotors for rotary valves")
        if values is not None:
            q = np.asarray(values)
            if (q.shape != (self._count,) or q.dtype.kind not in "ifu" or
                    not np.all((q >= -.05*self._limit) & (q <= 1.05*self._limit))):
                raise ValueError("Check valve count and travel in metres or radians")
            end[3:] = np.clip(q/self._limit, 0., 1.)
        return self._advance(dt, end)

    def _render(self, phase, end):
        start = self._previous.copy()
        if not start[1]:
            start[1] = end[1]
        self._previous = end
        n = len(phase)
        if not n or not end[1]:
            self.last_pressure = self.last_flow = self.last_opening = np.zeros(n)
            return np.zeros(n)
        q = start+phase[:, None]*(end-start)
        stretch = tube_ratio(self.name, q[:, 2], q[:, 3:].T)
        u = np.column_stack((q[:, :2], .994*self._base/stretch))
        lip = np.empty((n, 4))
        self._engine.lip_run(self._lips, n, u, lip, self._cutoff, self._peak, LIP_WIDTH,
                             self._lip_limit)
        _, self.last_pressure, self.last_opening, self.last_flow = lip.T

        # Send the forward wave down the tube. Its flight time exceeds the
        # 160 samples needed for nonlinear steepening.
        forward = .5*(self.last_pressure+self._z*self.last_flow)
        path = self._open*(self._b+(self._b if self.name=="french_horn" else 1.)*(stretch-1.))
        u = np.column_stack((forward, BETA*FS*path/(RHO*C**3*STAGES), FS*self._open*stretch/C))
        out = np.empty((n, 1))
        self._engine.bell_run(self._bell, n, u, out, self._kernel, self._cutoff)
        return out[:, 0]
