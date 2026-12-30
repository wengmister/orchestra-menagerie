"""Check reference units, tuning and mechanism-independent predictions."""
import unittest

from helpers import MODELS, courses
from orchestra_menagerie.generator.strings import TABLE


class Reference(unittest.TestCase):
    def test_reference_tensions(self):
        self.assertEqual(set(TABLE["instruments"]), {k for k,p in MODELS.items() if p["family"]=="bowed"})
        for name in TABLE["instruments"]:
            for s in courses(name, MODELS[name]):
                with self.subTest(model=name, midi=s.midi):
                    published_hz = (s.reference_tension / s.density)**.5 / (2*s.reference_length)
                    self.assertLess(abs(published_hz/s.hz - 1), .0005)
                    self.assertGreater(s.radius, .0001)
                    self.assertLess(s.radius, .0015)
                    self.assertAlmostEqual(s.stiffness(.1), s.stiffness(.9))
                    self.assertGreater(s.stiffness(.5), 4*s.tension/s.length)
                    self.assertGreater(s.stiffness(.25)/s.stiffness(.5), 4/3)
                    self.assertAlmostEqual(s.mode_hz(1),s.hz)
                    self.assertGreater(s.mode_hz(2),2*s.hz)

    def test_violin(self):
        g,d,a,e = courses("violin", MODELS["violin"])
        self.assertAlmostEqual(g.stiffness(.5), 558.73, places=2)
        self.assertAlmostEqual(e.stiffness(.5), 930.54, places=2)
        self.assertAlmostEqual(a.mass*1000, .234)
        self.assertAlmostEqual(e.radius*2000, .33)
        with self.assertRaises(ValueError):
            d.stiffness(0)
