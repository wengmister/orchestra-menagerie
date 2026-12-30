"""Loaded and freely vibrating strings against stiff-string theory."""
import unittest

import numpy as np

from helpers import MODELS, courses, family
from string_rig import frequencies, static_load


class Strings(unittest.TestCase):
    def test_free_vibration(self):
        for name in family("bowed"):
            hz = [s.hz for s in courses(name, MODELS[name])]
            np.testing.assert_allclose(frequencies(name), hz, rtol=.005)


def _load_test(name, fraction):
    def test(self):
        errors, ripple = static_load(name, fraction).T
        self.assertLess(max(abs(errors)), .015 if fraction in (.25, .5) else .062)
        self.assertLess(max(ripple), .03)
    return test


# Separate tests so that a parallel runner can spread these slow simulations.
for _name in family("bowed"):
    for _fraction in (.10, .25, .5, .875):
        setattr(Strings, f"test_load_{_name}_{_fraction*1000:.0f}", _load_test(_name, _fraction))
