"""Read longitudinal motion from a bowed instrument in a MuJoCo scene."""
from typing import NamedTuple

import mujoco as mj
import numpy as np


class StringReading(NamedTuple):
    axial_m: float           # axial displacement at quarter scale, toward bridge
    bridge_tension_N: float  # elastic tension in the final span
    sound_stop_m: float      # equivalent stop for the nominal-speed audio solver


class StringSensor:
    """Measure one stretchable string. Pass the attachment prefix in a composed scene.

    Call read() with a physical stop measured along the nut-to-bridge line.
    Read contacts and string geometry at the same instant, e.g. after mj_forward.
    """

    def __init__(self, model, string, *, prefix=""):
        label = f"{prefix}string{string}_"
        flex = mj.mj_name2id(model, mj.mjtObj.mjOBJ_FLEX, f"{prefix}string{string}")
        if flex < 0:
            raise ValueError("Expected a flexible bowed string")
        count = model.flex_vertnum[flex]
        self._sites = [model.site(f"{label}{j}_point").id for j in range(count)]
        spans = [model.tendon(f"{label}span_{j}").id for j in range(count-1)]
        self._spans = spans
        self._k = model.tendon_stiffness[spans]
        self._free = model.tendon_lengthspring[spans, 1]
        self._rest = model.tendon_length0[spans]
        self._tension = self._k * (self._rest - self._free)
        self._length = self._rest.sum()
        # Read this flex's own grid, even if a scene mixes resolutions.
        stations = np.r_[0., np.cumsum(self._rest)] / self._length
        self._quarter = np.argmin(abs(stations - .25))
        if abs(stations[self._quarter] - .25) > 1.e-9:
            raise ValueError("Expected a material point at quarter scale")

    def read(self, data, stop_m=0.):
        """A zero stop reports tension and displacement with no finger present."""
        points = data.site_xpos[self._sites]
        axis = points[-1] - points[0]
        nodes = (points - points[0]) @ (axis/self._length)
        lengths = data.ten_length[self._spans]
        tension = self._k * np.maximum(0., lengths - self._free)
        equivalent = self._travel_time_stop(stop_m, nodes, lengths, tension) if stop_m else 0.
        return StringReading(nodes[self._quarter] - .25*self._length, tension[-1], equivalent)

    def _travel_time_stop(self, stop, nodes, lengths, tension):
        # Material mass stays fixed, so the density ratio is rest / length.
        if not 0 < stop < self._length:
            raise ValueError("Expected a stop between nut and bridge")
        projected = np.diff(nodes)
        if (projected <= 0).any():
            raise ArithmeticError("Folded string")
        speaking = np.clip((nodes[1:] - stop) / projected, 0., 1.)
        if np.any((tension <= 0) & (speaking > 0)):
            raise ArithmeticError("Slack speaking length")
        tension_ratio = np.divide(self._tension, tension, out=np.zeros_like(tension),
                                where=tension > 0)
        effective = np.sqrt(self._rest * lengths * tension_ratio)
        return self._length - speaking @ effective
