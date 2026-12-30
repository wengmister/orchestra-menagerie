"""Shared by the model tests."""
import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie._data import MODELS
from orchestra_menagerie.generator import xml
from orchestra_menagerie.generator.strings import courses

__all__ = ["MODELS", "advance", "assert_stable", "courses", "family", "fixed", "peak",
           "periodicity", "touches", "xml"]


def family(kind):
    return [name for name, p in MODELS.items() if p["family"] == kind]


def fixed(name):
    """The shipped model without its free joint."""
    spec = om.get(name).spec()
    spec.delete(spec.joint("root"))
    return spec


def advance(m, d, seconds):
    mj.mj_step(m, d, nstep=round(seconds/m.opt.timestep))


def assert_stable(d):
    assert not d.warning.number.any()
    assert np.isfinite(d.qpos).all() and np.isfinite(d.qvel).all()


def touches(m, d):
    """Names of the geom or flex pairs in contact."""
    def label(geom, flex):
        return m.geom(geom).name if geom >= 0 else mj.mj_id2name(m, mj.mjtObj.mjOBJ_FLEX, flex)
    return {frozenset(map(label, c.geom, c.flex)) for c in d.contact}


def peak(y, rate=48000):
    """Strongest frequency in Hz."""
    return abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)), rate*4)).argmax()/4


def periodicity(y, hz, rate=48000):
    """Correlation of a signal with itself one period later."""
    lag = round(rate/hz)
    return np.corrcoef(y[:-lag], y[lag:])[0, 1]
