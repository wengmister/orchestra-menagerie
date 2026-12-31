"""Full-key woodwinds: the reeds and jets of woodwinds.py on a tube with a hole for every semitone."""
from ctypes import create_string_buffer

import numpy as np

from ..generator.keywork import travels
from ..keywork import KEYWORK, key_names
from .engine import FS, solver
from .frames import in_range
from .woodwinds import WindStream

# Fall of the resonances with mode number (a power), their quality factor, the gain
# of the jet or reed, and how flat a held note at the usual breath sounds (cents).
# The seven-key models sound one register at a time and hold it. Here the low
# register must give way within a short note, so the resonances lose energy faster
# and the upper ones do not compete with the lowest.
VOICE = {"flute": (1.3, 10., 2.3, -1.), "piccolo": (1.3, 10., 2.5, 2.), "oboe": (1.6, 8., 5.6, 8.),
         "clarinet": (1.6, 8., 4.8, 9.), "bassoon": (1.7, 8., 5.1, 6.)}


class KeyworkStream(WindStream):
    """Use one angle in radians per joint, key0 upward, ordered as in keywork.json.

    key_limits gives full travel and key_names the finger and key. Linked keys
    move several pads, so each hole follows the keys listed for it in the data.
    On flutes, jet_time selects the register. A quarter period of the wanted
    note speaks best.
    """

    def __init__(self, name, *args, full_keys=True, **kwargs):
        if not full_keys or name not in KEYWORK:
            raise ValueError(f"No full-key model for {name!r}")
        super().__init__(name, *args, **kwargs)

    def _reset(self):
        super()._reset()
        self._state = create_string_buffer(solver().keywork_bytes())
        self._keys = np.zeros(len(self.key_names))
        self._tilt, self._q, gain, _ = VOICE[self.name]
        # Radiate as much treble and as loudly as the seven-key model.
        self._bright = .32+self._tilt-(self._offset if self._kind else 2.)
        self._level = 1. if self._kind else self._gain/gain
        self._gain = gain

    def _air(self, note):
        """Shorten the column to make up for a flat jet or reed."""
        return super()._air(note)*2**(-VOICE[self.name][3]/1200)

    def _tune(self):
        """Place a hole for each semitone, from the bell up.

        Each hole has a reference state for the linked pads below it.
        Use that state only when calibrating the acoustic positions.
        At runtime the measured key angles determine the effective length.
        """
        opening = self._opening*np.tan(self.key_limits)
        self._shunt = self._shunt[:6].mean()
        self._opening = opening[:6].mean()
        self.key_limits = np.array(travels(self.name))
        self.key_limits.flags.writeable = False
        data = KEYWORK[self.name]
        self.key_names = key_names(self.name)
        index = {key: i for i, key in enumerate(self.key_names)}
        self._vents = [index[key] for key in data.get("vents", ())]
        # Released, the pad of a rocker is shut. The register key of the seven has no hole here.
        self._closed = np.array([False]*7+[key["stands"] == "closed" for key in data["keys"]])
        self._full = self._air(data["lowest"])
        self._holes = [("opens" in hole, [index[key] for key in hole.get("opens") or hole["shut"]],
                        self._shunt*hole.get("size", 1)) for hole in data["holes"]]
        self._x = np.zeros(len(self._holes))
        for i, hole in enumerate(data["holes"]):
            down = np.isin(self.key_names, hole["tuned_with"])
            closed = self._length((down*self.key_limits)[None], i)[0]
            opened = self._air(hole["midi"])
            change = closed-opened
            shunt = self._holes[i][2]*self._opening/np.hypot(1., self._opening)
            self._x[i] = closed-change/2-np.sqrt(change**2/4+change/shunt)

    def _length(self, angles, count=None):
        """Effective tube length for rows of key angles, from the bell up."""
        limits = self.key_limits
        gap = np.where(self._closed, np.tan(angles), np.tan(limits-angles))/np.tan(limits)
        length = np.full(len(angles), self._full)
        for (opens, linked, size), x in zip(self._holes[:count], self._x):
            opening = self._opening*(gap[:, linked].max(1) if opens else gap[:, linked].min(1))
            shunt = size*opening/np.hypot(1., opening)
            downstream = length-x
            length = x+downstream/(1.+downstream*shunt)
        return length

    def step(self, *, dt, pressure=0., keys=None, jet_time=None):
        """Interpolate to pressure in Pa and key displacements in rad.

        Omit keys for all released. Clamp compliant stop excursions of up to
        half a stroke. On flutes jet_time overrides the automatic quarter-
        period convection lag in seconds. Omit pressure to stop blowing.
        """
        if not in_range(pressure, 0., 2*self._scale):
            raise ValueError(f"Expected blowing pressure from 0 to {2*self._scale} Pa")
        if jet_time is not None and (self._kind or not in_range(jet_time, 1/FS, .08)):
            raise ValueError("Expected jet delay in seconds for flute or piccolo")
        limits = self.key_limits
        keys = np.zeros(len(limits)) if keys is None else np.asarray(keys, float)
        if keys.shape != limits.shape or not np.all((keys >= -.5*limits) & (keys <= 1.5*limits)):
            raise ValueError(f"Expected {len(limits)} hinge displacements within key travel")
        return self._advance(dt, float(pressure), np.clip(keys, 0., limits),
                             None if jet_time is None else float(jet_time))

    def _render(self, phase, pressure, keys, jet_time):
        start, previous, initial = self._keys, self._jet, self._pressure
        self._pressure, self._keys, self._jet = pressure, keys, jet_time
        n = len(phase)
        kind = self._kind
        if not n:
            self.last_pressure = self.last_length = np.empty(0)
            return np.empty(0)
        if np.array_equal(keys, start):
            self.last_length = np.full(n, self._length(keys[None])[0])
        else:
            self.last_length = self._length(start+phase[:, None]*(keys-start))
        hz = (343/(4 if kind == 1 else 2))/self.last_length
        strength = (initial+phase*(pressure-initial))/self._scale
        noise = self._noise.standard_normal(n)
        u = np.zeros((n, 6))
        u[:, 0] = hz
        u[:, 1] = strength
        np.clip((.006 if kind else .054)*noise, -.5, .5, out=u[:, 2])
        if kind:
            for column, key in enumerate(self._vents, 4):
                u[:, column] = (start[key]+phase*(keys[key]-start[key]))/self.key_limits[key]
        else:
            lag = .25/hz
            if previous is not None or jet_time is not None:
                a = lag if previous is None else previous
                b = lag if jet_time is None else jet_time
                lag = a+phase*(b-a)
            u[:, 3] = lag
        y = np.empty((n, 2))
        solver().keywork_run(self._state, n, u, y, kind, self._cutoff, self._gain, self._offset, self._tilt, self._q, self._bright)
        y[:, 0] *= self._level
        self.last_pressure = y[:, 1]
        if kind == 0:
            return y[:, 0]+.034*self._edge.run(noise*strength)
        if kind == 2:
            return self._bell.run(y[:, 0])
        return y[:, 0].copy()
