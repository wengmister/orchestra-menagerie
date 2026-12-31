"""Faster stepping for single instruments with stiff strings, bars or heads.

    from orchestra_menagerie.mechanics import Instrument

    violin = Instrument("violin")
    violin.data.joint("string1_14_side").qfrc_applied[0] = .03
    violin.step(round(.001/violin.model.opt.timestep))

Results match MuJoCo at the original time step. See docs/mechanics.md for the
cases where the instrument falls back to MuJoCo. Scenes with a robot, a bow or
several instruments need ordinary MuJoCo stepping.
"""
from .instrument import Instrument
from .orchestra import Orchestra
from .strings import StringSensor

__all__ = ["Instrument", "Orchestra", "StringSensor"]
