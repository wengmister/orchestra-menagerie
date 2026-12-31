"""Woodwinds: an air jet or reed on a tube with seven moving pads."""
from ctypes import create_string_buffer

import numpy as np

from .. import get
from .._data import MODELS
from ..generator.woodwinds import distance, outline, route
from .engine import FS, solver
from .frames import FrameStream, Soundboard, in_range

# Type, cutoff (Hz), gain, pressure scale (Pa), jet offset or reed peak falloff.
WIND = {
    "flute": (0,3200,1.65,500,.18),
    "piccolo": (0,5400,1.83,800,.28),
    "clarinet": (1,2000,4.2,6400,.65),
    "eb_clarinet": (1,2800,4.0,7500,.52),
    "bass_clarinet": (1,1250,4.4,5100,.59),
    "contrabass_clarinet": (1,780,4.4,4800,.54),
    "oboe": (2,3050,5.6,9000,.18),
    "cor_anglais": (2,1550,4.9,8100,.25),
    "bassoon": (2,960,5.1,6600,.32),
    "contrabassoon": (2,610,5.0,6000,.34),
    "saxophone": (2,2050,3.7,5100,.4),
}

# Sounding MIDI notes of the plain fingerings, with none to all six front keys
# closed from the top. Flutes hold the thumb key. Clarinets have no thumb hole,
# so their open note is the one with the thumb down.
_FLUTE, _OBOE = (73, 71, 69, 67, 65, 64, 62), (73, 71, 69, 67, 66, 64, 62)
_CLARINET, _BASSOON = (65, 64, 62, 60, 58, 57, 55), (53, 52, 50, 48, 47, 45, 43)
CHART = {name: tuple(note+shift for note in notes) for name, notes, shift in (
    ("flute", _FLUTE, 0), ("piccolo", _FLUTE, 12), ("oboe", _OBOE, 0), ("cor_anglais", _OBOE, -7),
    ("clarinet", _CLARINET, -2), ("eb_clarinet", _CLARINET, 3), ("bass_clarinet", _CLARINET, -14),
    ("contrabass_clarinet", _CLARINET, -26), ("bassoon", _BASSOON, 0),
    ("contrabassoon", _BASSOON, -12), ("saxophone", _FLUTE, -9))}


class WindStream(FrameStream):
    """Use key0 through key6 angles in radians, ordered as in docs/modeling/woodwinds.md.

    key_limits gives full travel. last_length is the current block's effective
    tube length (m), last_pressure the normalized pressure in the resonator.
    """

    def __init__(self, name, *args, full_keys=False, **kwargs):
        if full_keys:
            raise ValueError("Use AcousticInstrument for the full-key variant")
        super().__init__(name, *args, **kwargs)

    def _reset(self):
        self._kind, self._cutoff, self._gain, self._scale, self._offset = WIND[self.name]
        self._state = create_string_buffer(solver().wind_bytes())
        self._noise = np.random.default_rng(self._seed)
        self._pressure = 0.
        self._keys = np.zeros(7)
        self._held_length = None
        self._jet = None
        self.last_length = self.last_pressure = np.empty(0)
        if self._kind == 0:
            self._edge = Soundboard([(2300, 2, 1.), (4200, 2, .4)])
        elif self._kind == 2:
            center = {"oboe": 1280, "cor_anglais": 790, "bassoon": 455,
                      "contrabassoon": 295, "saxophone": 680}[self.name]
            self._bell = Soundboard([(center, 3.5, 1.), (2.25*center, 3., .45)], .62)
        self._geometry()

    def _geometry(self):
        # Pad size, travel and bore come from the mechanical model.
        m = get(self.name).model()
        p = MODELS[self.name]
        keys = [m.joint(f"key{i}") for i in range(7)]
        self.key_limits = np.array([key.range[1] for key in keys])
        self.key_limits.flags.writeable = False
        path = .001*np.asarray(outline(self.name, p)[0])
        stations = np.r_[0., np.cumsum(np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1))]
        inlet = .001*distance(route(self.name, p)[0])
        holes = np.array([m.site(f"hole{i}").pos for i in range(7)])
        bore = np.interp(inlet+holes[:, 0], stations, path[:, 2])
        wall = abs(holes[:, 2])-bore
        radius = np.array([m.geom(f"chimney{i}").size[0] for i in range(7)])
        arms = np.array([abs(m.site(f"seat{i}").pos[1]) for i in range(7)])
        self._opening = 2*arms/radius
        self._shunt = (radius/bore)**2/(wall+1.5*radius)
        self._tune()

    def _air(self, note):
        """Length of the air column that sounds a MIDI note."""
        return 343/(4 if self._kind == 1 else 2)/(440*2**((note-69)/12))

    def _tune(self):
        """Place the tone holes so that the plain fingerings are in tune.

        Real keywork moves pads far from the fingers. The model keeps the pads
        under the touches, so their positions cannot serve as tone holes.
        """
        chart = CHART[self.name]
        opening = self._opening*np.tan(self.key_limits)
        shunt = self._shunt*opening/np.hypot(1., opening)
        # Lower keys that the model leaves out stay open below the sixth hole.
        self._full = self._air(chart[6])
        self._x = np.zeros(7)

        def place(key, closed, opened):
            # Solve x + D/(1 + D*shunt) = opened, where D = closed - x.
            change = closed-opened
            self._x[key] = closed-change/2-np.sqrt(change**2/4+change/shunt[key])

        for key in range(6):
            place(key, self._air(chart[key+1]), self._air(chart[key]))
        self._order = (5, 4, 3, 2, 1, 0)
        if self._kind == 0:
            # The thumb hole lies between the first two. Lifting the thumb raises
            # the first-finger note by a semitone.
            place(6, self._air(chart[1]), self._air(chart[1]+1))
            self._order = (5, 4, 3, 2, 1, 6, 0)

    def _length(self, angles):
        """Effective tube length for rows of key angles.

        Each partly open pad puts its inertance in parallel with the remaining
        air column, working up from the bell.
        """
        length = np.full(len(angles), self._full)
        for i in self._order:
            opening = self._opening[i]*np.tan(self.key_limits[i]-angles[:, i])
            shunt = self._shunt[i]*opening/np.hypot(1., opening)
            downstream = length-self._x[i]
            length = self._x[i]+downstream/(1.+downstream*shunt)
        return length

    def step(self, *, dt, pressure=0., keys=None, jet_time=None):
        """Interpolate to pressure in Pa and seven key displacements in rad.

        Omit keys for all released. Clamp compliant stop excursions of up to
        half a stroke. On flutes jet_time overrides the automatic quarter-
        period convection lag in seconds. Omit pressure to stop blowing.
        """
        if not in_range(pressure, 0., 2*self._scale):
            raise ValueError(f"Expected blowing pressure from 0 to {2*self._scale} Pa")
        if jet_time is not None and (self._kind or not in_range(jet_time, 1/FS, .08)):
            raise ValueError("Expected jet delay in seconds for flute or piccolo")
        keys = np.zeros(7) if keys is None else np.asarray(keys, float)
        # A fast unloaded oboe spring can cross the nominal stop by a
        # quarter of the very short stroke. A seal cannot close beyond zero.
        if (keys.shape != (7,) or not np.all((keys >= -.5*self.key_limits) &
                                              (keys <= 1.5*self.key_limits))):
            raise ValueError("Expected seven hinge displacements within key travel")
        return self._advance(dt, float(pressure), np.clip(keys, 0., self.key_limits),
                             None if jet_time is None else float(jet_time))

    def _render(self, phase, pressure, keys, jet_time):
        start, previous, initial = self._keys, self._jet, self._pressure
        self._pressure, self._keys, self._jet = pressure, keys, jet_time
        n = len(phase)
        kind = self._kind
        # A reed's register vent affects impedance but not tube length.
        # Reuse only exact holds, including the case where the thumb moves.
        stop = 6 if kind else 7
        held = np.array_equal(keys[:stop], start[:stop])
        if not held:
            self._held_length = None
        if not n:
            self.last_pressure = self.last_length = np.empty(0)
            return np.empty(0)
        if held:
            if self._held_length is None:
                self._held_length = self._length(keys[None, :])[0]
            self.last_length = np.full(n, self._held_length)
        else:
            angles = start+phase[:, None]*(keys-start)
            self.last_length = self._length(angles)
        hz = (343/(4 if kind == 1 else 2))/self.last_length
        strength = (initial+phase*(pressure-initial))/self._scale
        noise = self._noise.standard_normal(n)
        u = np.empty((n, 5))
        u[:, 0] = hz
        u[:, 1] = strength
        np.clip((.006 if kind else .054)*noise, -.5, .5, out=u[:, 2])
        if kind:
            u[:, 3] = 0.  # Convection delay only applies to flutes.
            u[:, 4] = (start[6]+phase*(keys[6]-start[6]))/self.key_limits[6]
        else:
            lag = .25/hz
            if previous is not None or jet_time is not None:
                a = lag if previous is None else previous
                b = lag if jet_time is None else jet_time
                lag = a+phase*(b-a)
            u[:, 3] = lag
            u[:, 4] = 0.
        y = np.empty((len(u), 2))
        solver().wind_run(self._state, len(u), u, y, kind, self._cutoff, self._gain, self._offset)
        self.last_pressure = y[:, 1]
        if kind == 0:
            return y[:, 0]+.034*self._edge.run(noise*strength)
        if kind == 2:
            return self._bell.run(y[:, 0])
        return y[:, 0].copy()
