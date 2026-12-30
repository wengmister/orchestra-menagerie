"""Rotary instrument geometry and independent checks of the assumed mechanics."""
import math
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.generator.rotary import Action
from helpers import MODELS, advance, family, touches, xml


def actions():
    for name in family("rotary")+family("slide"):
        p = MODELS[name]
        for i in range(len(p["rotors_mm"])):
            yield name,i,Action(p,i)


def release(name,i,a,scale=1):
    """Zero gravity isolates the geared, underdamped oscillator from lever weight."""
    m = mj.MjModel.from_xml_string(xml(name,fixed=True,decoration=False))
    m.opt.gravity[:] = 0
    m.opt.timestep *= scale
    d = mj.MjData(m)
    q = d.joint(f"lever{i}").qpos
    rotor = d.joint(f"rotor{i}").qpos
    q[0],rotor[0] = a.stroke,math.pi/2
    data = []
    for _ in range(round(.20/m.opt.timestep)):
        mj.mj_step(m,d)
        data.append((d.time,q[0],rotor[0]))
    if d.warning.number.any() or not np.isfinite(data).all():
        raise ValueError("Unstable rotary release")
    t,q,rotor = np.array(data).T
    decay = a.damping/(2*a.effective)
    w = math.sqrt(a.rate/a.effective-decay**2)
    exact = ((a.stroke+a.preload)*np.exp(-decay*t)*
             (np.cos(w*t)+decay/w*np.sin(w*t))-a.preload)
    end = np.flatnonzero(q <= .1*a.stroke)[0]
    time = np.interp(.1*a.stroke,q[end:end-2:-1],t[end:end-2:-1])
    return (time,np.max(abs(q[:end]-exact[:end]))*a.radius,
            np.max(abs(rotor-a.ratio*q)), -min(q)*a.radius,
            max(abs(q[t>.16]))*a.radius)


class Rotary(unittest.TestCase):
    def test_geometry(self):
        spec = mj.MjSpec.from_string(xml("french_horn",fixed=True))
        m = spec.compile()
        d = mj.MjData(m)
        mj.mj_forward(m,d)
        self.assertEqual((m.neq,m.nv),(4,8))
        # Centers transcribed from Yamaha's view normalized to 3582 px wide.
        pts = [d.geom(f"pad{i}").xpos for i in range(3)]
        pts += [d.geom(f"case{i}").xpos for i in range(4)]
        pts += [d.site("mouthpiece").xpos,d.site("bell").xpos]
        uv = np.array(pts)[:,:2]*[6280,-6280]+[1620,960]
        np.testing.assert_allclose(uv,[(1015,342),(1128,278),(1244,211),
                                       (1177,829),(1366,720),(1556,610),(1729,481),
                                       (52,1154),(2610,2626)],atol=46)
        for name,i,a in actions():
            with self.subTest(name=name,lever=i):
                model = mj.MjModel.from_xml_string(xml(name,fixed=True))
                data = mj.MjData(model)
                mj.mj_forward(model,data)
                lever = model.joint(f"lever{i}")
                pad = data.geom(f"pad{i}").xpos
                at_rest = pad.copy()
                data.joint(f"lever{i}").qpos[0] = lever.range[1]
                data.joint(f"rotor{i}").qpos[0] = math.pi/2
                mj.mj_forward(model,data)
                self.assertLess(np.max(abs(data.efc_pos[:model.neq])),1e-8)
                travel = .0095 if name=="french_horn" else .045*math.sin(math.radians(14.32))
                self.assertAlmostEqual(abs(pad[2]-at_rest[2]),travel,places=7)
                self.assertAlmostEqual(lever.stiffness[0],2*206e9*.0008**4/(64*.006*7))
                self.assertAlmostEqual(model.body(f"plug{i}").mass[0],a.rotor_mass)
                self.assertEqual(data.ncon,0)

    def test_paddle_load(self):
        for name,i,a in actions():
            with self.subTest(name=name,lever=i):
                spec = mj.MjSpec.from_string(xml(name,fixed=True,decoration=False))
                if name=="french_horn" and i==3:
                    spec.body(name).quat = [0,1,0,0]
                m = spec.compile()
                d = mj.MjData(m)
                mj.mj_forward(m,d)
                ball = spec.worldbody.add_body(name="probe",pos=d.site(f"button{i}").xpos+[0,0,.006])
                ball.add_joint(name="press",type=mj.mjtJoint.mjJNT_SLIDE,axis=[0,0,-1],damping=3)
                ball.add_geom(name="ball",type=mj.mjtGeom.mjGEOM_SPHERE,size=[.005,0,0],mass=.075,
                              priority=2,condim=1)
                m = spec.compile()
                d = mj.MjData(m)
                advance(m,d,.9)
                q = d.joint(f"lever{i}").qpos
                self.assertEqual(touches(m,d),{frozenset(("ball",f"pad{i}"))})
                self.assertTrue(.2*a.stroke < q[0] < .9*a.stroke)
                self.assertAlmostEqual(d.joint(f"rotor{i}").qpos[0],q[0]*a.ratio,delta=.001)
                # Virtual work for a vertical guide touching the tilted pad.
                # Probe center height = (5 mm + pad half-height - R sin q) / cos q.
                jacobian = (a.radius-.0075*math.sin(q[0]))/math.cos(q[0])**2
                torque = a.hold(q[0])*a.radius*math.cos(q[0])
                self.assertAlmostEqual(torque/jacobian,.075*9.81,delta=.002)
                self.assertLess(abs(d.joint("press").qvel[0]),.0001)
                d.joint("press").qfrc_applied[0] = .7
                advance(m,d,.35)
                self.assertAlmostEqual(q[0],a.stroke,delta=.0005)
                self.assertAlmostEqual(d.joint(f"rotor{i}").qpos[0],math.pi/2,delta=.004)
                for j in range(m.neq):
                    if j != i:
                        self.assertLess(abs(d.joint(f"lever{j}").qpos[0]),.0001)
                d.joint("press").qfrc_applied[0] = -1
                advance(m,d,.25)
                self.assertEqual(d.ncon,0)
                self.assertLess(abs(q[0]),.0001)
                self.assertFalse(d.warning.number.any())

    def test_return(self):
        for name,i,a in actions():
            with self.subTest(name=name,lever=i):
                full = release(name,i,a)
                half = release(name,i,a,.5)
                self.assertLess(abs(full[0]-half[0]),.0001)
                self.assertLess(half[1],.65*full[1])
                for t,error,lag,overshoot,settled in (full,half):
                    self.assertTrue(0<t<.1)
                    self.assertLess(error,.00005)
                    self.assertLess(lag,.0006)
                    self.assertLess(overshoot,.0002)
                    self.assertLess(settled,.00001)

    def test_rims(self):
        for name,normal,inner,diameter in (("french_horn",(-.8,-.6,0),17.48,309),
                                           ("trombone",(-1,0,0),25.4,215.9),
                                           ("bass_trombone",(-1,0,0),27,241.3)):
            spec = mj.MjSpec.from_string(xml(name,fixed=True,decoration=False))
            ball = spec.worldbody.add_body(name="probe")
            ball.add_freejoint()
            ball.add_geom(name="ball",type=mj.mjtGeom.mjGEOM_SPHERE,size=[.005,0,0])
            m = spec.compile()
            d = mj.MjData(m)
            mj.mj_forward(m,d)
            mouth = d.site("mouthpiece").xpos.copy()
            d.qpos[-7:-4] = mouth
            mj.mj_forward(m,d)
            self.assertEqual(d.ncon,0)
            for i in range(32):
                label = "mouthpiece" if i==0 else f"mouthpiece{i}"
                midpoint = d.geom(label).xpos.copy()
                radius = m.geom(label).size[0]
                offset = midpoint-mouth+np.array(normal)*radius
                self.assertAlmostEqual(offset@normal,0)
                self.assertAlmostEqual((np.linalg.norm(offset)-radius)*2000,inner,places=5)
                d.qpos[-7:-4] = midpoint+np.array(normal)*(radius+.0049)
                mj.mj_forward(m,d)
                self.assertIn({"ball",label},touches(m,d))
            for i in range(48):
                key = f"rim{i}"
                edge = d.geom(key).xpos + d.geom(key).xmat.reshape(3,3)[:,2]*m.geom(key).size[1]
                r = np.linalg.norm(edge-d.site("bell").xpos)+m.geom(key).size[0]
                self.assertAlmostEqual(2000*r,diameter,places=5)
            d.qpos[-7:-4] = d.site("bell").xpos
            mj.mj_forward(m,d)
            self.assertEqual(d.ncon,0)

    def test_hand(self):
        spec = mj.MjSpec.from_string(xml("french_horn",fixed=True,decoration=False))
        probe = spec.worldbody.add_body(name="hand")
        probe.add_freejoint()
        probe.add_geom(name="ball",type=mj.mjtGeom.mjGEOM_SPHERE,size=[.02,0,0])
        m = spec.compile()
        d = mj.MjData(m)
        center = m.site("bell").pos
        axis = np.array([0,-math.sqrt(1-.21**2),-.21])
        for depth in np.linspace(0,.115,16):
            d.qpos[-7:-4] = center-axis*depth
            mj.mj_forward(m,d)
            self.assertEqual(d.ncon,0)
        for theta in np.linspace(0,math.tau,36,endpoint=False):
            radial = [math.cos(theta),axis[2]*math.sin(theta),-axis[1]*math.sin(theta)]
            d.qpos[-7:-4] = center-axis*.082+np.array(radial)*.026
            mj.mj_forward(m,d)
            self.assertTrue(any(label.startswith("wall") for pair in touches(m,d) for label in pair))
