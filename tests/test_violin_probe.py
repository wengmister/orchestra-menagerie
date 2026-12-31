"""Rigid contact, independent of the vibrato pad and audio model."""
import json
import unittest

import mujoco as mj
import numpy as np

from benchmarks.violin_probe import _material, probes
from helpers import MODELS, courses, xml
from orchestra_menagerie.generator.bowed import GRID, INTERMEDIATE_GRID


class ViolinProbe(unittest.TestCase):
    def test_interpolated_material_point(self):
        for intermediate, grid in ((False, GRID), (True, INTERMEDIATE_GRID)):
            m = mj.MjModel.from_xml_string(xml("violin", fixed=True, intermediate_strings=intermediate))
            d = mj.MjData(m)
            mj.mj_forward(m, d)
            a, b = (np.array([d.site(f"string{i}_{end}").xpos for i in range(4)])
                    for end in ("nut", "bridge"))
            along = (b-a)/np.linalg.norm(b-a, axis=1)[:, None]
            fraction = .1875
            track = _material(m, d, a+fraction*(b-a), along)
            # Impose a linear displacement field across the bracketing span.
            # Tracking the nearest node or the deformed location would be wrong.
            j = np.searchsorted(grid, fraction)
            for i in range(4):
                for k in (j-1, j):
                    d.joint(f"string{i}_{k}_along").qpos[0] = grid[k]*1.e-4
            mj.mj_forward(m, d)
            np.testing.assert_allclose(track(d), fraction*1.e-4*along, atol=1.e-11)

    def test_press_pull_slide_and_release(self):
        strings = courses("violin", MODELS["violin"])
        for u in (.25, .1875):
            for training in (False, True):
                with self.subTest(fraction=u, training=training):
                    spec = mj.MjSpec.from_string(xml("violin", fixed=True, training_strings=training,
                                                    intermediate_strings=not training))
                    result = probes(spec, u)
                    json.dumps(result, allow_nan=False)
                    # Both variants transmit similar force, even though only
                    # one has longitudinal strain. Use the pinned string as
                    # an independent scale for the short compliance windows.
                    np.testing.assert_allclose(result["pull_mN"], 50., atol=4.)
                    np.testing.assert_allclose(result["slide_mN"], .35*400., atol=40.)
                    self.assertLess(max(result["pull_slip_mm_s"]), .2)
                    np.testing.assert_allclose(result["slide_slip_mm_s"], 50., atol=10.)
                    self.assertGreater(min(result["slide_contact_fraction"]), .6)
                    self.assertLess(max(result["release_um"]), 100.)
                    if training:
                        np.testing.assert_allclose(result["axial_um_N"], 0., atol=1.e-6)
                    else:
                        axial = [1.e6*u*(1-u)*s.length/s.rigidity for s in strings]
                        down = [1.e3/s.stiffness(u) for s in strings]
                        np.testing.assert_allclose(result["axial_um_N"], axial, rtol=.15)
                        np.testing.assert_allclose(result["normal_mm_N"], down, rtol=.13)
