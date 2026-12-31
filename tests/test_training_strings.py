"""Sprung strings for training, checked against the catalog, the full strings and rough handling."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from benchmarks import training_strings as rig
from orchestra_menagerie.generator.bowed import Layout, TRAINING_DT
from helpers import MODELS, advance, assert_stable, courses, family, touches, xml

NAMES = family("bowed")


def variant(name, **options):
    return mj.MjModel.from_xml_string(xml(name, training_strings=True, **options))


class TrainingStrings(unittest.TestCase):
    def test_structure(self):
        for name in NAMES:
            with self.subTest(model=name):
                m, full = variant(name), om.load(name, name)
                self.assertEqual((m.nv, m.nflex, m.ntendon, m.neq, m.nu), (6+16, 0, 0, 0, 0))
                self.assertEqual(m.opt.timestep, TRAINING_DT)
                self.assertAlmostEqual(m.body_mass.sum(), full.body_mass.sum())
                for i in range(4):
                    for end in ("nut", "bridge"):
                        np.testing.assert_array_equal(m.site(f"string{i}_{end}").pos, full.site(f"string{i}_{end}").pos)
                d = mj.MjData(m)
                advance(m, d, .1)
                self.assertEqual(d.ncon, 0)
                self.assertAlmostEqual(d.qpos[2], -.5*9.81*.1*(.1+m.opt.timestep), delta=2e-6)
                assert_stable(d)

    def test_springs_follow_the_catalog(self):
        for name in NAMES:
            m = variant(name, fixed=True)
            strings = courses(name, MODELS[name])
            layout = Layout(MODELS[name], strings)
            for i, s in enumerate(strings):
                with self.subTest(model=name, course=i):
                    down = m.joint(f"string{i}_stopped_down")
                    closing = down.stiffness[0]*down.range[1]
                    split = layout.board/layout.lines[i][1][0]
                    piece = m.geom(f"string{i}_stopped")
                    start = m.body(f"string{i}_stopped").pos+piece.pos
                    along = np.empty(3)
                    mj.mju_rotVecQuat(along, np.array([0., 0., 1.]), piece.quat)
                    for semitones in range(1, 13):
                        u = rig.stop(semitones)
                        gap = layout.gap(i, u/split)
                        self.assertAlmostEqual(closing/(s.stiffness(u)*gap), 1., delta=.25)
                        # Pressed down, the piece lies on the board along the first octave.
                        nut, bridge = map(np.array, layout.lines[i])
                        x = u*bridge[0]
                        pressed = (start+along*(x-start[0])/along[0])[2]-down.range[1]
                        board = ((1-u)*nut+u*bridge)[2]-gap
                        self.assertAlmostEqual(1000*(pressed-board), 0., delta=.3)
                    for axis in ("down", "side"):
                        rate = m.joint(f"string{i}_bowed_{axis}").stiffness[0]
                        self.assertAlmostEqual(rate/s.stiffness(rig.bowing_point(name)), 1., delta=.005)

    def test_bow_reaches_every_string(self):
        """The hidden surface has its crest at the height of the real string and misses its neighbours."""
        for name in NAMES:
            for i in range(4):
                with self.subTest(model=name, course=i):
                    m, d, _ = rig.player(name, i, 5, True)
                    for lift, expected in ((-.00015, True), (.00005, False)):
                        # The rig starts the hair 0.1 mm above the string.
                        d.joint("press").qpos[0] = -lift
                        mj.mj_forward(m, d)
                        hair = {pair for pair in touches(m, d) if "bow/hair" in pair}
                        self.assertEqual(hair, {frozenset(("bow/hair", f"string{i}_bowed"))} if expected else set())

    def test_light_finger_does_not_stop_the_string(self):
        for name in NAMES:
            with self.subTest(model=name):
                spec = rig.instrument(name, True)
                point, _ = rig.line(spec, 1, rig.stop(5))
                finger = spec.worldbody.add_body(name="finger", pos=point+[0, 0, .006], gravcomp=1)
                finger.add_joint(name="finger", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1], damping=5)
                finger.add_geom(name="finger", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.005, 0, 0], mass=.02)
                m = spec.compile()
                d = mj.MjData(m)
                string = m.joint("string1_stopped_down")
                closing = string.stiffness[0]*string.range[1]
                for share in (.8, 1.3):
                    d.joint("finger").qfrc_applied[0] = share*closing
                    advance(m, d, 1.)
                    self.assertIn({"finger", "string1_stopped"}, touches(m, d))
                    board = rig.on_board(m, d, 1, True)
                    if share < 1:
                        self.assertEqual(board, 0)
                    else:
                        self.assertAlmostEqual(board, (share-1)*closing, delta=.03*closing)
                d.joint("finger").qpos[0] = -.1
                d.joint("finger").qvel[0] = 0
                d.joint("finger").qfrc_applied[0] = 0
                advance(m, d, .1)
                self.assertLess(abs(d.joint("string1_stopped_down").qpos[0]), .0002)
                assert_stable(d)

    def test_finger_and_bow_stay_in_place(self):
        cases = [dict(semitones=s) for s in (1, 7, 12)]
        cases += [dict(semitones=5, press=2.5), dict(semitones=5, speed=.8), dict(semitones=5, drop=.005),
                  dict(semitones=5, press=2.5, drop=.005)]
        for name in NAMES:
            for i in range(4):
                for case in cases:
                    with self.subTest(model=name, course=i, **case):
                        run = rig.play(name, i, training=True, **case)
                        self.assertTrue(run["stable"] and run["on_top"])
                        self.assertEqual(run["stopped"], 1)
                        self.assertGreater(run["contact"], .5)

    def test_options(self):
        with self.assertRaises(ValueError):
            xml("violin", rigid_strings=True, training_strings=True)
        self.assertEqual(xml("trumpet", training_strings=True), xml("trumpet"))
        with TemporaryDirectory() as scratch:
            command = [sys.executable, "-m", "orchestra_menagerie.generator", "--training-strings"]
            run = lambda *more: subprocess.run([*command, *more], capture_output=True, text=True)
            self.assertEqual(run("--out", scratch, "--fixed").returncode, 0)
            self.assertEqual({p.stem for p in Path(scratch).iterdir()}, set(NAMES))
            self.assertEqual((Path(scratch)/"viola.xml").read_text(encoding="utf8"),
                             xml("viola", fixed=True, training_strings=True))
            for bad in ((), ("--out", scratch, "--model", "trumpet"), ("--out", scratch, "--rigid-strings")):
                self.assertNotEqual(run(*bad).returncode, 0)


def _agreement(name):
    def test(self):
        training, full = (rig.closing(name, 5, t) for t in (True, False))
        np.testing.assert_allclose(training[:, 2], full[:, 2], rtol=.2)
        np.testing.assert_allclose(training[:, 1], full[:, 1], atol=.0003)
        for axis in ("down", "side"):
            training, full = (rig.stiffness(name, .5, axis, t) for t in (True, False))
            np.testing.assert_allclose(training, full, rtol=.1)
    return test


# Separate tests so that a parallel runner can spread the slow full strings.
for _name in NAMES:
    setattr(TrainingStrings, f"test_agreement_{_name}", _agreement(_name))
