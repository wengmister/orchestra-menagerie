"""Smoke-test an installed release with python -I tests/check_wheel.py."""
import os
from importlib.metadata import version
from pathlib import Path
import tempfile

import mujoco
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie.audio import AcousticInstrument, instruments
from orchestra_menagerie.generator import xml
from orchestra_menagerie.mechanics import Instrument


def check():
    root = Path(__file__).resolve().parents[1]
    assert Path(om.__file__).resolve().parent != root / "orchestra_menagerie"
    assert version("orchestra-menagerie") == om.__version__
    assert f"version: {om.__version__}" in (root / "CITATION.cff").read_text(encoding="utf8").splitlines()
    assert f"## {om.__version__}" in (root / "CHANGELOG.md").read_text(encoding="utf8").splitlines()
    if os.environ.get("GITHUB_REF_TYPE") == "tag":
        assert os.environ["GITHUB_REF_NAME"] == f"v{om.__version__}"
    assert len(om.names()) == 32 and len(instruments()) == 28
    for name in om.names():
        asset = om.get(name)
        assert (asset.path / "LICENSE").is_file()
        for entry in (None, "scene"):
            assert asset.model(entry).nu == 0
    violin = Instrument("violin", preview=True)
    violin.step(160)
    assert violin.last_fast_steps == 159
    for name in ("violin", "viola", "cello", "double_bass"):
        reduced = Instrument(name, preview=True, intermediate_strings=True)
        reduced.step(50)
        assert reduced.model.nv == 138 and np.isclose(reduced.data.time, .01)
    trumpet = om.get("trumpet").model()
    assert trumpet.joint(trumpet.njnt-1).name == "slide"
    assert trumpet.geom("ring0").contype[0] == 2
    for name in ("piccolo", "flute", "oboe", "clarinet", "bassoon"):
        model = mujoco.MjModel.from_xml_string(xml(name, full_keys=True, fixed=True))
        wind = AcousticInstrument(name, full_keys=True)
        assert len(wind.key_names) == model.nv
        np.testing.assert_allclose(wind.key_limits, model.jnt_range[:, 1])
        tone = wind.step(dt=.1, pressure=575. if name in ("piccolo", "flute") else 4100.,
                         keys=np.zeros(model.nv))
        assert len(tone) == 4800 and np.isfinite(tone).all() and np.any(tone)
    voice = AcousticInstrument("trumpet", radiation="listening")
    block = voice.step(dt=.1, pressure=3700., lip_hz=308., pistons=(.016, 0., 0.))
    assert len(block) == 4800 and np.isfinite(block).all() and np.any(block)
    print(f"Checked installed Orchestra Menagerie {om.__version__}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        previous = Path.cwd()
        try:
            os.chdir(work)
            check()
        finally:
            os.chdir(previous)
