"""Inspect compiled geometry and the physical stopping contact."""
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.generator.bowed import GRID
from helpers import MODELS, advance, courses, family, fixed, touches


class Setup(unittest.TestCase):
    def test_restoring_energy(self):
        """The passive force must include bending in both directions."""
        for name in family("bowed"):
            m = fixed(name).compile()
            d = mj.MjData(m)
            for i,s in enumerate(courses(name,MODELS[name])):
                h = np.diff(GRID)*s.length
                for axis in ("down","side"):
                    with self.subTest(model=name,course=i,axis=axis):
                        d.qpos[:] = 0
                        # A small localized kink at a point between unequal spans.
                        j = 3
                        d.joint(f"string{i}_{j}_{axis}").qpos[0] = .0001
                        mj.mj_forward(m,d)
                        displacement = np.zeros(len(GRID))
                        displacement[j] = .0001
                        slopes = np.diff(displacement)/h
                        length = np.hypot(h, np.diff(displacement))
                        load = s.tension + s.rigidity*(length/h-1)
                        tension = np.sum(load*np.diff(displacement)**2/length)
                        bending = s.bending*np.sum(np.diff(slopes)**2/(.5*(h[:-1]+h[1:])))
                        work = -np.dot(d.qpos,d.qfrc_passive)
                        self.assertAlmostEqual((work-tension)/bending,1.,delta=1e-5)

    def test_geometry(self):
        for name in family("bowed"):
            with self.subTest(model=name):
                p = MODELS[name]
                m = fixed(name).compile()
                d = mj.MjData(m)
                mj.mj_forward(m,d)
                for end,span in zip(("nut","bridge"),p["span_mm"]):
                    y = [d.site(f"string{i}_{end}").xpos[1] for i in range(4)]
                    np.testing.assert_allclose(np.diff(y)*1000,span/3,atol=1e-6)
                for i,s in enumerate(courses(name,p)):
                    a = d.site(f"string{i}_nut").xpos
                    b = d.site(f"string{i}_bridge").xpos
                    self.assertAlmostEqual(np.linalg.norm(a-b),s.length)
                    self.assertAlmostEqual(m.flex_radius[i],s.radius)
                    # Cast through the actual contact mesh, 0.1 mm inside each edge.
                    for x in (.1, .5*p["board_mm"], p["board_mm"]-.1):
                        u = x/p["board_mm"]
                        pt = a+(b-a)*(.001*x/b[0])
                        hit = np.array([-1],dtype=np.int32)
                        dist = mj.mj_ray(m,d,pt,np.array([0.,0.,-1.]),
                                         np.array([0,1,0,0,0,0],dtype=np.uint8),True,-1,hit)
                        self.assertGreaterEqual(hit[0],0)
                        self.assertTrue(m.geom(hit[0]).name.startswith("fingerboard"))
                        target = (1-u)*p["nut_gap_mm"] + u*np.interp(i,[0,3],p["action_mm"])
                        target += 4*u*(1-u)*p["scoop_mm"]
                        self.assertAlmostEqual(1000*(dist-s.radius),target,delta=.01)

    def test_stop_and_release(self):
        for name in family("bowed"):
            with self.subTest(model=name):
                spec = fixed(name)
                pt = .75*spec.site("string1_nut").pos + .25*spec.site("string1_bridge").pos
                b = spec.worldbody.add_body(name="probe",pos=pt+[0,0,.0039])
                b.add_joint(name="press",type=mj.mjtJoint.mjJNT_SLIDE,axis=[0,0,-1],damping=14)
                b.add_geom(name="ball",type=mj.mjtGeom.mjGEOM_SPHERE,size=[.0025,0,0],mass=.65)
                m = spec.compile()
                d = mj.MjData(m)
                advance(m,d,.15)
                contacts = touches(m,d)
                self.assertIn({"ball","string1"}, contacts)
                self.assertTrue(any("string1" in pair and any(g.startswith("fingerboard") for g in pair)
                                    for pair in contacts),contacts)
                self.assertFalse(any("string1" not in pair for pair in contacts),contacts)
                for c in d.contact:
                    if m.geom(c.geom[0]).name.startswith("fingerboard"):
                        self.assertGreater(c.frame[2],.9)
                # Lift the guide away, leaving the released string free to vibrate.
                d.joint("press").qpos[0] = -.2
                d.joint("press").qvel[0] = 0
                advance(m,d,.08)
                self.assertEqual(d.ncon,0)
                self.assertFalse(d.warning.number.any())
