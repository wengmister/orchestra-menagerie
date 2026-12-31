"""The movable third valve slide of the trumpet and its ring."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.audio import AcousticInstrument
from orchestra_menagerie.audio.brass import tube_ratio
from helpers import MODELS, advance, assert_stable, fixed, peak, touches, xml

P = MODELS["trumpet"]
STROKE = .001*P["travel_mm"]
PLACES = {"usual": None, "below": (-70, -113, 23)}


class ThirdSlide(unittest.TestCase):
    def test_nothing_changes_with_the_slide_in(self):
        # The budget of the plain box from before the slide existed.
        m = fixed("trumpet").compile()
        d = mj.MjData(m)
        mj.mj_forward(m, d)
        body = [0, m.body("trumpet").id, m.body("third_slide").id]
        mass = m.body_mass[body[1:]]
        self.assertAlmostEqual(mass.sum(), P["body_kg"])
        center = mass @ d.xipos[body[1:]]/mass.sum()
        np.testing.assert_allclose(center, (0, 0, -.065), atol=1e-9)
        total = np.zeros((3, 3))
        for b in body[1:]:
            turn, arm = d.ximat[b].reshape(3, 3), d.xipos[b]-center
            total += turn @ np.diag(m.body_inertia[b]) @ turn.T+m.body_mass[b]*(arm @ arm*np.eye(3)-np.outer(arm, arm))
        a, b, c = .48, .08, .12
        np.testing.assert_allclose(total, np.diag([b*b+c*c, a*a+c*c, a*a+b*b])*P["body_kg"]/12, atol=1e-9)
        self.assertEqual(m.joint(m.njnt-1).name, "slide")

    def test_holds(self):
        """Upright, level, and with the bell up or down while the valves trill at 10 Hz."""
        for label, quat in dict(level=(1, 0, 0, 0), up=(2**-.5, 0, 2**-.5, 0), down=(2**-.5, 0, -2**-.5, 0)).items():
            for start in (0., .017):
                with self.subTest(pose=label, start=start):
                    spec = fixed("trumpet")
                    spec.body("trumpet").quat = quat
                    m = spec.compile()
                    d = mj.MjData(m)
                    d.joint("slide").qpos[0] = start
                    for k in range(20):
                        for i in range(3):
                            d.joint(f"valve{i}").qfrc_applied[0] = 6.*(k % 2)
                        advance(m, d, .05)
                    self.assertAlmostEqual(d.joint("slide").qpos[0], start, delta=.0001)
                    assert_stable(d)

    def test_ring_takes_a_finger(self):
        """A 15 mm finger enters without touching, pulls the slide out to its stop and back."""
        for label, ring in PLACES.items():
            with self.subTest(ring=label):
                spec = mj.MjSpec.from_string(xml("trumpet", fixed=True, ring=ring))
                spec.option.gravity = [0, 0, 0]
                center = np.array(spec.site("ring").pos)
                finger = spec.worldbody.add_body(name="finger", pos=center)
                finger.add_joint(name="reach", type=mj.mjtJoint.mjJNT_SLIDE, axis=[-1, 0, 0])
                finger.add_geom(name="finger", type=mj.mjtGeom.mjGEOM_CAPSULE, size=[.0075, 0, 0],
                                fromto=[0, -.012, 0, 0, .012, 0], mass=.02)
                servo = spec.add_actuator(name="reach", target="reach", trntype=mj.mjtTrn.mjTRN_JOINT)
                servo.set_to_position(kp=3000, kv=30)
                m = spec.compile()
                d = mj.MjData(m)
                mj.mj_forward(m, d)
                self.assertEqual(d.ncon, 0)
                inside = min(np.linalg.norm(d.geom(f"ring{i}").xpos-center)-m.geom(f"ring{i}").size[0]
                             for i in range(16))
                width = ring[2] if ring else P["ring_inner_mm"]
                self.assertAlmostEqual(2000*inside, width, places=5)
                travel = m.joint("slide").range[1]
                for target, end in ((travel+.02, travel), (-.02, 0.)):
                    for t in np.linspace(0, 1, 60):
                        d.ctrl[0] = d.joint("reach").qpos[0]+t*(target-d.joint("reach").qpos[0])
                        advance(m, d, .005)
                    self.assertAlmostEqual(d.joint("slide").qpos[0], end, delta=.0003)
                    self.assertTrue(all(any(part.startswith("ring") for part in pair) for pair in touches(m, d)))
                assert_stable(d)

    def test_ring_place(self):
        m = mj.MjModel.from_xml_string(xml("trumpet", ring=(-60, -115, 24)))
        np.testing.assert_allclose(m.site("ring").pos, (-.060, 0, -.115))
        for name, ring in (("tuba", (-60, -115, 24)), ("trumpet", (-60, -83, 24)), ("trumpet", (-300, -113, 23)),
                           ("trumpet", (-60, -113)), ("trumpet", (-60, -113, 0)),
                           ("trumpet", (np.nan, -113, 23)), ("trumpet", (-60, -113, np.inf))):
            with self.assertRaises(ValueError):
                xml(name, ring=ring)
        with TemporaryDirectory() as scratch:
            command = [sys.executable, "-m", "orchestra_menagerie.generator", "--model", "trumpet",
                       "--ring", "-70", "-113", "23"]
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            subprocess.run([*command, "--out", scratch], check=True, capture_output=True)
            self.assertEqual((Path(scratch)/"trumpet.xml").read_text(encoding="utf8"),
                             xml("trumpet", ring=(-70., -113., 23.)))

    def test_tuning(self):
        """Tube length against equal temperament, for the two fingerings that are sharp."""
        def cents(slide, valves):
            semitones = np.dot(valves, (2, 1, 3))
            return 1200*np.log2(2**(semitones/12)/tube_ratio("trumpet", slide, valves))
        self.assertAlmostEqual(cents(0, (1, 0, 1)), 30.3, delta=.1)
        self.assertAlmostEqual(cents(0, (1, 1, 1)), 53.6, delta=.1)
        self.assertAlmostEqual(cents(.017, (1, 0, 1)), 0, delta=1.)
        self.assertAlmostEqual(cents(.032, (1, 1, 1)), 0, delta=1.)
        travel = np.linspace(0, .001*P["slide_mm"], 8)
        self.assertTrue(np.all(np.diff([cents(s, (1, 1, 1)) for s in travel]) < 0))
        # Without the third valve the air does not pass through the slide.
        for valves in ((), (1, 1), (0, 0, 0), (1, 1, 0)):
            self.assertEqual(tube_ratio("trumpet", .035, valves), tube_ratio("trumpet", 0, valves))

    def test_sound(self):
        def play(valves, slide=None, lip=235.):
            voice = AcousticInstrument("trumpet")
            move = {} if slide is None else dict(slide=slide)
            voice.step(dt=.02, pressure=3950., lip_hz=lip, pistons=STROKE*np.array(valves), **move)
            voice.step(dt=.6, pressure=3950.)
            return voice.step(dt=1., pressure=3950.)
        # Pushed in, the sound is that of the trumpet without a slide.
        np.testing.assert_array_equal(play((1, 1, 1)), play((1, 1, 1), 0.))
        np.testing.assert_array_equal(play((1, 1, 0)), play((1, 1, 0), .03))
        pitches = [peak(play((1, 1, 1), slide)) for slide in (0., .012, .022, .032)]
        self.assertTrue(np.all(np.diff(pitches) < 0), pitches)
        # The lips hold the note a little, so it drops by less than the 54 cents of the tube.
        self.assertAlmostEqual(1200*np.log2(pitches[0]/pitches[-1]), 45., delta=12.)
        voice = AcousticInstrument("trumpet")
        for bad in (.04, -.01, np.nan):
            with self.assertRaises(ValueError):
                voice.step(dt=.01, slide=bad)
        with self.assertRaises(ValueError):
            AcousticInstrument("tuba").step(dt=.01, slide=.01)


if __name__ == "__main__":
    unittest.main()
