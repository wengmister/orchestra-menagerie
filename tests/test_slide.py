"""Passive handslide travel, drag, contacts and mass transport."""
import math
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.generator.handslide import Handslide
from helpers import MODELS, advance, touches, xml


def glide(angle, name="trombone"):
    """Seconds for the unlocked slide to run out on an incline, or None."""
    m = mj.MjModel.from_xml_string(xml(name,fixed=True))
    tilt = math.radians(angle)
    m.opt.gravity[:] = (9.81*math.sin(tilt),0,-9.81*math.cos(tilt))
    d = mj.MjData(m)
    target = .99*m.joint("slide").range[1]
    q = d.joint("slide").qpos
    for _ in range(round(3/m.opt.timestep)):
        mj.mj_step(m,d)
        if d.warning.number.any() or not math.isfinite(q[0]):
            raise ValueError("Invalid slide simulation")
        if q[0] >= target:
            return d.time
    return None


class Slide(unittest.TestCase):
    name, mass, slide, stocking = "trombone",1.857,.262,.578

    def setUp(self):
        self.p = MODELS[self.name]
        self.spec = mj.MjSpec.from_string(xml(self.name,fixed=True,decoration=False))
        self.m = self.spec.compile()
        self.d = mj.MjData(self.m)

    def test_travel(self):
        m,d = self.m,self.d
        self.assertAlmostEqual(m.body("handslide").mass[0],self.slide)
        self.assertAlmostEqual(m.body_mass.sum()-m.body("mouthpiece_body").mass[0],self.mass)
        self.assertAlmostEqual(m.body_mass.sum(),self.mass+.15972)
        self.assertAlmostEqual(m.joint("slide").stiffness[0],0)
        np.testing.assert_allclose(m.joint("slide").range,(0,.610))
        self.assertAlmostEqual(m.geom("stocking0").size[0]*2000,self.stocking*25.4)
        self.assertAlmostEqual(m.geom("outer0").size[0]*2000,self.stocking*25.4+2*(.1+.25))
        mj.mj_forward(m,d)
        com = d.subtree_com[0].copy()
        # Capsule support along X includes the segment's projected half-length.
        back = min(d.geom_xpos[i,0]-m.geom_size[i,0]-abs(d.geom_xmat[i,2])*m.geom_size[i,1]
                   for i in range(m.ngeom)
                   if m.geom(i).name.startswith("tuning"))
        # Both sets of measured task positions from Ekdahl, not physical detents.
        for position in (110,190,200,275,285,375,390,480,490,605,610,720):
            q = (position-110)*.001
            d.joint("slide").qpos[0] = q
            mj.mj_forward(m,d)
            self.assertEqual(d.ncon,0)
            np.testing.assert_allclose(d.site("grip").xpos,(position*.001,0,-.053),atol=1e-9)
            np.testing.assert_allclose(d.site("mouthpiece").xpos,(0,0,0))
            np.testing.assert_allclose(d.site("support").xpos,(.065,0,-.053))
            np.testing.assert_allclose(d.subtree_com[0]-com,(q*self.slide/(self.mass+.15972),0,0),atol=1e-9)
            self.assertAlmostEqual(d.site("tip").xpos[0]-back,1.158+q)
            for i in (0,1):
                outer,inner = (d.geom(f"{key}{i}") for key in ("outer","stocking"))
                np.testing.assert_allclose(outer.xpos[1:],inner.xpos[1:])
                overlap = inner.xpos[0]+m.geom(inner.id).size[1]-(outer.xpos[0]-m.geom(outer.id).size[1])
                self.assertAlmostEqual(overlap,.7-q)
                self.assertGreaterEqual(overlap,.09-1e-9)
        for change in (dict(travel_mm=700),dict(gap_mm=0),dict(slide_g=150),dict(wet_fraction=2)):
            with self.assertRaises(ValueError):
                Handslide(dict(self.p,**change))

    def test_force(self):
        m,d = self.m,self.d
        joint = d.joint("slide")
        damping = 2*math.pi*self.stocking*.0254*.05*800*13.5e-6/.0001
        for speed in (-1,-.1,.1,1):
            for q in (.01,.25,.59):
                joint.qpos[0],joint.qvel[0] = q,speed
                mj.mj_forward(m,d)
                drag = speed*damping+math.copysign(.04*self.slide*9.81,speed)
                self.assertAlmostEqual(-self.slide*joint.qacc[0],drag,places=7)
        for sign in (-1,1):
            mj.mj_resetData(m,d)
            joint.qpos[0] = .305
            joint.qfrc_applied[0] = sign*1.5
            advance(m,d,.65)
            self.assertAlmostEqual(joint.qpos[0],.61 if sign>0 else 0,delta=.0001)
            self.assertFalse(d.warning.number.any())

    def test_contact(self):
        for sign in (-1,1):
            spec = mj.MjSpec.from_string(xml(self.name,fixed=True))
            probe = spec.worldbody.add_body(name="probe",pos=[.41-sign*.012,0,-.053])
            probe.add_joint(name="push",type=mj.mjtJoint.mjJNT_SLIDE,axis=[sign,0,0])
            probe.add_geom(type=mj.mjtGeom.mjGEOM_SPHERE,name="ball",size=[.006,0,0],mass=.05)
            m = spec.compile()
            d = mj.MjData(m)
            d.joint("slide").qpos[0] = .3
            d.joint("push").qfrc_applied[0] = 1.
            advance(m,d,.18)
            self.assertEqual(touches(m,d),{frozenset(("handle","ball"))})
            self.assertGreater(sign*(d.joint("slide").qpos[0]-.3),.035)
            self.assertLess(abs(d.joint("lever0").qpos[0]),.0001)

    def test_incline(self):
        self.assertIsNone(glide(0,self.name))
        self.assertIsNone(glide(-7.5,self.name))
        # With constant guide friction the down-slope force at 7.5° is
        # sufficient to start. Check the simulated time against free sliding.
        t = glide(7.5,self.name)
        s = Handslide(self.p)
        speed = (s.mass*9.81*math.sin(math.radians(7.5))-s.loss)/s.damping
        tau = s.mass/s.damping
        self.assertIsNotNone(t)
        distance = speed*(t-tau*(1-math.exp(-t/tau)))
        self.assertAlmostEqual(distance,.99*s.travel,delta=.0002)

    def test_coast(self):
        s = Handslide(self.p)
        for sign in (-1,1):
            for scale in (1,.5):
                m,d = self.m,self.d
                mj.mj_resetData(m,d)
                m.opt.timestep = .000125*scale
                joint = d.joint("slide")
                joint.qpos[0],joint.qvel[0] = .305,sign*.35
                advance(m,d,.25)
                # Saturated dry friction plus viscous drag, before stopping.
                v = s.loss/s.damping
                x = (.35+v)*s.mass/s.damping*(1-math.exp(-s.damping*d.time/s.mass))-v*d.time
                self.assertAlmostEqual(joint.qpos[0],.305+sign*x,delta=.000025*scale)
                advance(m,d,.75)
                stopped = joint.qpos[0]
                self.assertLess(abs(joint.qvel[0]),1e-6)
                advance(m,d,.2)
                self.assertAlmostEqual(joint.qpos[0],stopped,places=7)
                self.assertGreater(sign*(stopped-.305),x)


class BassSlide(Slide):
    name, mass, slide, stocking = "bass_trombone",2.4,.266,.592
