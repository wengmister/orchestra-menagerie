"""The two f-holes must stay open in every catalog soundboard."""
import unittest

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from helpers import MODELS, family


class CarvedPlates(unittest.TestCase):
    def test_closed_plate_with_two_passages(self):
        for name in family("bowed"):
            with self.subTest(instrument=name):
                m = om.load(name, name)
                i = m.mesh("belly").id
                start = m.mesh_faceadr[i]
                triangles = m.mesh_face[start:start + m.mesh_facenum[i]]
                directed = np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]],
                                           triangles[:, [2, 0]]])
                # Every edge must have exactly one incident face in each direction.
                self.assertEqual(len(np.unique(directed, axis=0)), len(directed))
                edges, counts = np.unique(np.sort(directed, axis=1), axis=0, return_counts=True)
                self.assertTrue(np.all(counts == 2))
                self.assertEqual(m.mesh_vertnum[i] - len(edges) + len(triangles), -2)

    def test_eyes_and_stems_open_into_the_body(self):
        # Only ray-cast the decorative layer. The convex contact hulls remain solid.
        layers = np.array([0, 0, 1, 0, 0, 0], dtype=np.uint8)
        down = np.array([0., 0., -1.])
        for name in family("bowed"):
            m = om.load(name, name)
            d = mj.MjData(m)
            mj.mj_forward(m, d)
            p = MODELS[name]
            unit = p["body_mm"] / 356_000
            # Longitudinal and lateral positions in mm on the 356 mm reference body.
            for side in (-1, 1):
                for x, opening, solid in ((-33, 21, 31.7), (0, 34, 24.8), (35.5, 47.4, 54)):
                    for y, expected in ((opening, "lining"), (solid, "belly")):
                        with self.subTest(instrument=name, x=x, y=y*side):
                            eye = np.array([p["scale_mm"]*.001 + unit*x, side*unit*y, 0.])
                            geom = np.array([-1], dtype=np.int32)
                            self.assertGreater(mj.mj_ray(m, d, eye, down, layers, True, -1, geom), 0)
                            self.assertEqual(m.mesh(int(m.geom_dataid[geom[0]])).name, expected)
