"""Turn the physical state of an instrument into sound, one time step at a time.

    from orchestra_menagerie.audio import AcousticInstrument

    trumpet = AcousticInstrument("trumpet")
    block = trumpet.step(dt=.01, pressure=3700., lip_hz=308., pistons=(.016, 0., 0.))

Inputs are measured contacts, joint positions and breath in SI units. There is
no note, score or pitch input. See docs/audio.md for the inputs of each family.
"""
from .bowed import BowContact, FingerContact
from .engine import FS
from .ensemble import Ensemble
from .frames import AcousticInstrument, instruments
from .keys import HarpContact, KeyContact
from .percussion import DamperContact, ImpactContact

__all__ = ["AcousticInstrument", "BowContact", "DamperContact", "Ensemble", "FS", "FingerContact",
           "HarpContact", "ImpactContact", "KeyContact", "instruments"]
