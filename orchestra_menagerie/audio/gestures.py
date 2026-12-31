"""Scripted playing for demonstrations, benchmarks and tests."""
import numpy as np

from .._data import MODELS
from ..generator.strings import courses
from .bow_radiation import BODY
from .bowed import BowContact, FingerContact
from .brass import BRASS
from .engine import FS
from .frames import AcousticInstrument
from .keys import HarpContact, KeyContact
from .percussion import ImpactContact
from .woodwinds import WIND

LIPS = {"trumpet": 308., "tuba": 103., "trombone": 205., "bass_trombone": 103., "french_horn": 192.}
# Width of the bow contact in m. The violin's 2 mm is a workaround. Real bows carry about 10 mm of
# hair, but the hairs in this model are rigid and a wide contact sounds too noisy. 1 to 3 mm comes
# closest to recordings. The other widths were chosen for a steady grip. See docs/audio.md.
BOWS = {"violin": dict(ribbon_width=.002, dispersive=True), "viola": dict(ribbon_width=.008),
        "cello": dict(ribbon_width=.003), "double_bass": dict(ribbon_width=.007)}


def voice(name):
    """Arguments of AcousticInstrument for the recommended listening sound."""
    return dict(name=name, radiation="listening", **BOWS.get(name, {}))


def gestures(name, block):
    """Yield step() arguments for one repeatable second in blocks of samples.

    Bows reverse, fingers and valves move, breath varies, keys and strings are
    released and struck again. All motion is scripted.
    """
    if not 1 <= block <= FS//25:
        raise ValueError("Expected 1 to 1920 samples per block")
    dt = block/FS
    p = MODELS[name]
    if name in WIND:
        limits = AcousticInstrument(name).key_limits
    if name in BODY:
        length = courses(name, p)[1].length
    for i in range(round(FS/block)):
        t = (i+1)*dt
        wave = np.sin(2*np.pi*5*t)
        turn = np.interp(t, [.18,.22,.42,.46,.68,.72,.92,.96], [0.,1.,1.,0.,0.,1.,1.,0.])
        if name in BODY:
            speed = .21*np.clip(10*np.sin(2*np.pi*t), -1., 1.)
            load = dict(violin=.36, viola=.42, cello=.77, double_bass=1.2)[name]
            yield dict(bow_contacts=(BowContact(1, speed, load, .095*length),),
                       finger_contacts=(FingerContact(1, length*(.11+.05*turn+.003*wave), 2.),))
        elif name in BRASS:
            lip = LIPS[name]
            if p["family"] == "piston":
                travel = dict(pistons=(turn*p["travel_mm"]*.001,)+(0.,)*(p["valves"]-1))
            elif p["family"] == "slide":
                travel = dict(slide=.185*turn)
            else:
                travel = dict(rotors=(turn*np.pi/2, 0., 0., 0.))
            yield dict(pressure=3950.+100.*wave, lip_hz=lip*(1.-.107*turn+.003*wave), **travel)
        elif name in WIND:
            kind, _, _, scale, _ = WIND[name]
            keys = limits*[1., 1., 1., turn, 0., 0., float(not kind)]
            yield dict(pressure=scale*(.63 if kind else 1.15)*(1.+.01*wave), keys=keys)
        elif name == "harp":
            yield dict(harp_contacts=(HarpContact(14+int(i*4*dt), .002),)
                       if (i*block)%(FS//4) < .04*FS else ())
        elif name in ("piano", "celesta"):
            age = (i*block)%(FS//2)/FS
            height = p["blow_mm"]*.001
            yield dict(key_contacts=tuple(KeyContact(k, height, 1.75 if age<.04 else 0.)
                                          for k in (22,26,29)) if age < .36 else ())
        else:
            ticks = FS//4
            offset = (-i*block)%ticks
            bar = int(i*block/ticks) if name=="glockenspiel" else 0
            hit = (ImpactContact(.026, bar, offset/FS),) if offset < block else ()
            yield dict(impact_contacts=hit, wire_velocity=.02*wave if name=="snare_drum" else None)
