"""The full-key woodwinds: levers under fingertips, tuning and speed of the registers."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from benchmarks import full_keys as rig
from orchestra_menagerie._data import MODELS_DIR
from orchestra_menagerie.audio import AcousticInstrument, FS
from orchestra_menagerie.generator.keywork import catalog, travels
from orchestra_menagerie.keywork import KEYWORK, MAIN, key_names
from helpers import advance, assert_stable, peak, periodicity, touches, xml

COUNTS = {"piccolo": (10, 12), "flute": (12, 14), "oboe": (14, 15),
          "clarinet": (16, 18), "bassoon": (18, 18)}
FINGERTIP = .008


def variant(name, **options):
    return mj.MjModel.from_xml_string(xml(name, full_keys=True, **options))


class Linkages(unittest.TestCase):
    def test_tone_holes(self):
        self.assertEqual(KEYWORK.keys(), COUNTS.keys())
        for name, (keys, holes) in COUNTS.items():
            with self.subTest(name=name):
                model = KEYWORK[name]
                names = key_names(name)
                self.assertEqual(len(names), keys)
                self.assertEqual(len(set(names)), keys)
                self.assertEqual(names[:7], MAIN)
                self.assertEqual(len(model["holes"]), holes)
                self.assertLessEqual(set(model.get("vents", [])), set(names))
                for i, hole in enumerate(model["holes"]):
                    self.assertEqual(hole["midi"], model["lowest"] + i + 1)
                    self.assertNotEqual("shut" in hole, "opens" in hole)
                    linked = set(hole.get("shut") or hole["opens"])
                    down = set(hole["tuned_with"])
                    self.assertTrue(linked)
                    self.assertLessEqual(linked | down, set(names))
                    self.assertEqual(bool(linked & down), "opens" in hole)


class Levers(unittest.TestCase):
    def test_structure(self):
        for name in KEYWORK:
            with self.subTest(name=name):
                n = len(key_names(name))
                m, seven = variant(name), om.load(name, name)
                self.assertEqual((m.nv, m.nu, m.neq), (6+n, 0, 0))
                self.assertAlmostEqual(m.body_mass.sum(), seven.body_mass.sum())
                np.testing.assert_allclose(m.jnt_range[1:, 1], travels(name))
                for tag in ("mouthpiece", "bell", "thumb"):
                    np.testing.assert_allclose(m.site(tag).pos[1:], seven.site(tag).pos[1:])
                # The first seven keys keep their action.
                if "stations_mm" not in KEYWORK[name]:
                    for i in range(int(name == "oboe"), 7):
                        for field in ("range", "stiffness", "damping"):
                            np.testing.assert_array_equal(getattr(m.joint(f"key{i}"), field),
                                                          getattr(seven.joint(f"key{i}"), field))
                d = mj.MjData(m)
                advance(m, d, .05)
                self.assertEqual(d.ncon, 0)
                assert_stable(d)

    def test_spacing(self):
        # A fingertip in the middle of one touch leaves every other touch alone.
        for name in KEYWORK:
            m = variant(name, fixed=True)
            d = mj.MjData(m)
            d.qpos[:] = m.jnt_range[:, 1]
            mj.mj_forward(m, d)
            names = key_names(name)
            for i in range(m.nv):
                for j in range(m.nv):
                    a, b = (d.site(f"button{k}").xpos for k in (i, j))
                    if i == j or a[2]*b[2] < 0:
                        continue
                    gap = np.linalg.norm((a-b)[:2])-m.geom(f"cap{j}").size[0]
                    with self.subTest(name=name, finger=names[i], other=names[j]):
                        self.assertGreater(gap, FINGERTIP+.0015)

    def test_fingertips(self):
        # Press one key after another with a guided fingertip. The key must reach its
        # stop, stay the only one that moves, spring back and need the stated force.
        for name in KEYWORK:
            p = catalog(name)
            forces = p["key_force_gf"]+[key["force_gf"] for key in KEYWORK[name]["keys"]]
            for step in (.000125, .001):
                spec = mj.MjSpec.from_string(xml(name, full_keys=True, fixed=True, decoration=False))
                spec.option.gravity = [0, 0, 0]
                spec.option.timestep = step
                m = spec.compile()
                d = mj.MjData(m)
                n = m.nv
                d.qpos[:] = .5*m.jnt_range[:, 1]
                mj.mj_forward(m, d)
                for i, force in enumerate(forces):
                    face = np.sign(d.site(f"button{i}").xpos[2])
                    jac = np.zeros((3, n))
                    mj.mj_jacSite(m, d, jac, None, m.site(f"button{i}").id)
                    self.assertLess(jac[2, i]*face, 0)
                    self.assertAlmostEqual(d.qfrc_passive[i]/(jac[2, i]*face), force*.00980665, places=6)
                    tip = spec.worldbody.add_body(name=f"tip{i}", pos=d.site(f"button{i}").xpos+[0, 0, .012*face])
                    tip.add_joint(name=f"press{i}", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -face], damping=2.)
                    tip.add_geom(name=f"ball{i}", type=mj.mjtGeom.mjGEOM_SPHERE, size=[FINGERTIP, 0, 0], mass=.015)
                m = spec.compile()
                d = mj.MjData(m)
                for i, force in enumerate(forces):
                    with self.subTest(name=name, key=key_names(name)[i], step=step):
                        mj.mj_resetData(m, d)
                        d.qfrc_applied[n+i] = 3*force*.00980665
                        advance(m, d, .15)
                        share = d.qpos[:n]/m.jnt_range[:n, 1]
                        self.assertGreater(share[i], .95)
                        self.assertLess(np.abs(np.delete(share, i)).max(), .02)
                        self.assertEqual(touches(m, d), {frozenset((f"ball{i}", f"cap{i}"))})
                        d.qfrc_applied[n+i] = -.3
                        advance(m, d, .15)
                        self.assertLess(np.abs(d.qpos[:n]/m.jnt_range[:n, 1]).max(), .02)
                        assert_stable(d)

    def test_command_line(self):
        with TemporaryDirectory() as scratch:
            subprocess.run([sys.executable, "-m", "orchestra_menagerie.generator", "--full-keys",
                            "--fixed", "--out", scratch], check=True, capture_output=True, cwd=MODELS_DIR.parent)
            written = {path.stem: path.read_text(encoding="utf8") for path in Path(scratch).glob("*.xml")}
            self.assertEqual(written, {name: xml(name, full_keys=True, fixed=True) for name in KEYWORK})
        bare = subprocess.run([sys.executable, "-m", "orchestra_menagerie.generator", "--full-keys"],
                              capture_output=True, cwd=MODELS_DIR.parent)
        self.assertEqual(bare.returncode, 2)
        for name in ("trumpet", "saxophone"):
            with self.assertRaises(ValueError):
                xml(name, full_keys=True)
            with self.assertRaises(ValueError):
                AcousticInstrument(name, full_keys=True)
        for name in KEYWORK:
            self.assertEqual(xml(name), om.get(name).xml().read_text(encoding="utf8"))


class Sound(unittest.TestCase):
    def test_tuning(self):
        for name in KEYWORK:
            voice = AcousticInstrument(name, full_keys=True)
            self.assertEqual(voice.key_names, key_names(name))
            np.testing.assert_allclose(voice.key_limits, variant(name, fixed=True).jnt_range[:, 1])
            for hole, harmonic, target, _, state in rig.probes(voice):
                with self.subTest(name=name, hole=hole, harmonic=harmonic):
                    voice.reset()
                    voice.step(dt=.3, **state)
                    y = voice.step(dt=.5, **state)
                    heard = min((peak(y)/k for k in range(1, 6)), key=lambda f: abs(f/target-1))
                    self.assertLess(abs(1200*np.log2(heard/target)), 15.)
                    self.assertGreater(periodicity(y, heard), .9)

    def test_half_pressed_keys_bend_the_pitch(self):
        for name in KEYWORK:
            voice = AcousticInstrument(name, full_keys=True)

            def length(keys):
                voice.step(dt=.001, keys=keys)
                voice.step(dt=.001, keys=keys)
                return voice.last_length[-1]

            states = [state["keys"] for _, h, _, _, state in rig.probes(voice) if h == 1]
            tested = 0
            for a, b in zip(states, states[1:]):
                if np.count_nonzero(a != b) == 1:
                    middle = length(b+.9*(a-b))
                    self.assertLess(length(b), middle)
                    self.assertLess(middle, length(a))
                    tested += 1
            self.assertGreater(tested, 0)

    def test_register_transitions(self):
        for name in KEYWORK:
            voice = AcousticInstrument(name, full_keys=True)
            for hole, harmonic, target, low, high in rig.probes(voice):
                if harmonic == 1:
                    continue
                with self.subTest(name=name, hole=hole, harmonic=harmonic):
                    up = rig.steady(voice, high, target)
                    down = rig.steady(voice, low, target/harmonic)
                    self.assertLess(rig.speaking_time(voice, low, high, target, up), .06)
                    self.assertLess(rig.speaking_time(voice, high, low, target/harmonic, down), .12)

    def test_extremes(self):
        rng = np.random.default_rng(4)
        for name in KEYWORK:
            voice = AcousticInstrument(name, full_keys=True)
            flute = name in ("flute", "piccolo")
            for i in range(120):
                keys = rng.choice([0., 1., rng.uniform()], len(voice.key_limits))*voice.key_limits
                y = voice.step(dt=rng.choice([1/FS, .003, .05]), pressure=rng.uniform(0, 2)*voice._scale, keys=keys,
                               jet_time=rng.choice([1/FS, .0004, .08]) if flute and i % 2 else None)
                self.assertTrue(np.isfinite(y).all())
                self.assertLess(np.abs(voice.last_pressure).max(), 40.)
                self.assertLess(np.abs(y).max(initial=0.), 40.)

    def test_replay_and_rejection(self):
        voice = AcousticInstrument("clarinet", full_keys=True, seed=3, radiation="listening")
        play = dict(keys=.7*voice.key_limits, pressure=4000.)
        split = np.concatenate([voice.step(dt=n/FS, **play) for n in (73.75, 519, 4000.25)])
        voice.reset()
        np.testing.assert_array_equal(voice.step(dt=.25/FS, **play), [])
        voice.reset()
        self.assertEqual(len(split), 4593)
        again = np.concatenate([voice.step(dt=n/FS, **play) for n in (73.75, 519, 4000.25)])
        np.testing.assert_array_equal(split, again)
        for bad in (dict(keys=np.zeros(7)), dict(keys=1.6*voice.key_limits), dict(pressure=np.nan),
                    dict(pressure=13000.), dict(jet_time=.001)):
            with self.assertRaises(ValueError):
                voice.step(dt=.01, **bad)


if __name__ == "__main__":
    unittest.main()
