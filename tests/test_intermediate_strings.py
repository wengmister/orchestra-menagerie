"""Each reduced instrument keeps the preload and static response of a stretching string."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from helpers import MODELS, advance, assert_stable, courses, touches, xml
from orchestra_menagerie.generator.bowed import GRID, INTERMEDIATE_GRID
from orchestra_menagerie.mechanics import StringSensor

NAMES = ("violin", "viola", "cello", "double_bass")
QUARTER = INTERMEDIATE_GRID.index(.25)


class IntermediateStrings(unittest.TestCase):
    def test_options(self):
        for option in (dict(training_strings=True), dict(rigid_strings=True), dict(longitudinal=False)):
            with self.assertRaises(ValueError):
                xml("violin", intermediate_strings=True, **option)
        with self.assertRaises(ValueError):
            xml("oboe", intermediate_strings=True)
        command = [sys.executable, "-m", "orchestra_menagerie.generator", "--intermediate-strings"]
        with TemporaryDirectory() as scratch:
            subprocess.run([*command, "--out", scratch, "--fixed"], check=True, capture_output=True)
            self.assertEqual({p.stem for p in Path(scratch).glob("*.xml")}, set(NAMES))
            for name in NAMES:
                content = (Path(scratch)/f"{name}.xml").read_text(encoding="utf8")
                self.assertEqual(content, xml(name, intermediate_strings=True, fixed=True))
                self.assertEqual("violin_string_pad" in content, name == "violin")
            single = Path(scratch)/"single"
            subprocess.run([*command, "--out", single, "--model", "cello"], check=True, capture_output=True)
            self.assertEqual([p.name for p in single.iterdir()], ["cello.xml"])
            self.assertEqual((single/"cello.xml").read_text(encoding="utf8"),
                             xml("cello", intermediate_strings=True))
            for bad in ([], ["--out", scratch, "--model", "oboe"], ["--out", scratch, "--training-strings"]):
                result = subprocess.run([*command, *bad], capture_output=True)
                self.assertEqual(result.returncode, 2)

    def test_compiled_grid(self):
        for name in NAMES:
            with self.subTest(name=name):
                self.check_compiled_grid(name)

    def check_compiled_grid(self, name):
        m = mj.MjModel.from_xml_string(xml(name, intermediate_strings=True))
        self.assertEqual((m.nv, m.nu, m.nflex), (6+4*11*3, 0, 4))
        self.assertEqual(m.opt.timestep, .0002)
        self.assertAlmostEqual(m.body_mass.sum(), om.load(name, name).body_mass.sum())
        np.testing.assert_array_equal(m.flex_vertnum, [13]*4)
        d = mj.MjData(m)
        mj.mj_forward(m, d)
        np.testing.assert_allclose(d.qfrc_passive, 0., atol=1.e-7)
        for i, s in enumerate(courses(name, MODELS[name])):
            spans = [m.tendon(f"string{i}_span_{j}").id for j in range(12)]
            lengths = m.tendon_length0[spans]
            np.testing.assert_allclose(lengths, s.length*np.diff(INTERMEDIATE_GRID))
            tension = m.tendon_stiffness[spans]*(lengths - m.tendon_lengthspring[spans, 1])
            np.testing.assert_allclose(tension, s.tension, rtol=1.e-9)
            mass = m.body_mass[m.flex_vertbodyid.reshape(4, 13)[i, 1:-1]]
            for axis, scale in (("along", s.rigidity), ("down", s.tension), ("side", s.tension)):
                ids = [m.joint(f"string{i}_{j}_{axis}").dofadr[0] for j in range(1, 12)]
                diagonal = scale*(1/lengths[:-1] + 1/lengths[1:])
                target = m.opt.timestep**2 * diagonal
                if axis != "along":
                    target[-2:] *= 2  # The two stations bracketing the bow.
                np.testing.assert_allclose(mass + m.dof_armature[ids], np.maximum(mass, target), rtol=1.e-8)

    def test_axial_force(self):
        for name in NAMES:
            with self.subTest(name=name):
                self.check_axial_force(name)

    def check_axial_force(self, name):
        m = mj.MjModel.from_xml_string(xml(name, fixed=True, intermediate_strings=True))
        m.opt.gravity[:] = 0.
        d = mj.MjData(m)
        for i in range(4):
            d.joint(f"string{i}_{QUARTER}_along").qfrc_applied[0] = 1.
        # Allow the artificial inertia to settle before comparing static compliance.
        advance(m, d, .25)
        mj.mj_forward(m, d)
        assert_stable(d)
        for i, s in enumerate(courses(name, MODELS[name])):
            reading = StringSensor(m, i).read(d, .25*s.length)
            expected = .25*.75*s.length/s.rigidity
            self.assertAlmostEqual(reading.axial_m, expected, delta=.01*expected)
            self.assertAlmostEqual(reading.bridge_tension_N, s.tension-.25, delta=.005)
            self.assertLess(reading.sound_stop_m, .25*s.length)

    def test_moving_press_and_release(self):
        m = mj.MjModel.from_xml_string(xml("violin", intermediate_strings=True))
        d = mj.MjData(m)
        d.joint("root").qpos[:] = [1.2, -.3, .8, .5, -.5, -.5, .5]
        d.joint("root").qvel[:] = [.3, .2, -.3, 8., 3., 4.]
        for i in range(4):
            d.joint(f"string{i}_{QUARTER}_down").qfrc_applied[0] = 3.5
            d.joint(f"string{i}_{QUARTER}_along").qfrc_applied[0] = .15
        advance(m, d, .1)
        for i in range(4):
            self.assertIn({f"string{i}", "fingerboard1"}, touches(m, d))
        d.qfrc_applied[:] = 0.
        advance(m, d, .25)
        self.assertEqual(d.ncon, 0)
        np.testing.assert_allclose(d.qpos[7:], 0., atol=.00005)
        assert_stable(d)

    def test_mixed_grids(self):
        scene = om.get("violin").spec()
        reduced = mj.MjSpec.from_string(xml("violin", intermediate_strings=True))
        reduced.option.timestep = scene.option.timestep
        scene.attach(reduced, prefix="other/", frame=scene.worldbody.add_frame(pos=[1., 0., 0.]))
        m = scene.compile()
        d = mj.MjData(m)
        d.joint(f"string2_{GRID.index(.25)}_along").qpos[0] = 1.e-6
        d.joint(f"other/string2_{QUARTER}_along").qpos[0] = -3.e-6
        mj.mj_forward(m, d)
        for prefix, shift in (("", 1.e-6), ("other/", -3.e-6)):
            sensor = StringSensor(m, 2, prefix=prefix)
            self.assertAlmostEqual(sensor.read(d).axial_m, shift, delta=1.e-12)
