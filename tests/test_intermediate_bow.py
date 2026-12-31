"""A real bow and a guided finger on each intermediate instrument."""
import unittest

from benchmarks import training_strings as rig
from orchestra_menagerie.generator.bowed import INTERMEDIATE_DT


class IntermediateBow(unittest.TestCase):
    def test_attached_bow_keeps_instrument_step(self):
        for name in rig.NAMES:
            model, _, _ = rig.player(name, 2, 5, training=False, intermediate=True)
            self.assertEqual(model.opt.timestep, INTERMEDIATE_DT)

    def test_stopped_strokes(self):
        for name in rig.NAMES:
            for i in range(4):
                for semitones in (2, 7):
                    with self.subTest(name=name, string=i, semitones=semitones):
                        run = rig.play(name, i, semitones, training=False, intermediate=True)
                        self.assertTrue(run["stable"] and run["on_top"])
                        self.assertGreater(run["stopped"], .95)
                        self.assertGreater(run["contact"], .5)
                        self.assertAlmostEqual(run["hair"], rig.HAIR[name], delta=.15*rig.HAIR[name])
                        self.assertAlmostEqual(run["finger"], run["load"], delta=.05)

    def test_rough_stroke_on_thin_e(self):
        # At a coarse step the bow can pass through the thin E string.
        for case in (dict(press=2.5), dict(drop=.005), dict(press=2.5, drop=.005)):
            with self.subTest(**case):
                run = rig.play("violin", 3, 5, training=False, intermediate=True, **case)
                self.assertTrue(run["stable"] and run["on_top"])
                self.assertLess(run["peak_hair"], 20.)
                self.assertAlmostEqual(run["hair"], case.get("press", 1.), delta=.25)
