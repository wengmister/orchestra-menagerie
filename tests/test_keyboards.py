"""Exercise real passive contacts, moment balances and harp free vibration."""
import math
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.generator.keyboards import harp_courses, piano_length, unisons
from helpers import MODELS, xml


def family(kind):
    return [name for name,p in MODELS.items() if p["family"] == kind]


def model_for(name):
    m = mj.MjModel.from_xml_string(xml(name,fixed=True))
    d = mj.MjData(m)
    mj.mj_forward(m,d)
    return m,d


def steps(m, d, time):
    mj.mj_step(m,d,nstep=round(time/m.opt.timestep))
    if d.warning.number.any() or not np.isfinite(d.qpos).all():
        raise AssertionError("Unstable integration")


def pairs(m,d):
    return {frozenset(m.geom(i).name for i in c.geom) for c in d.contact}


def ball(spec, name, pos, mass):
    probe = spec.worldbody.add_body(name=name,pos=np.asarray(pos)+[0,0,.004])
    probe.add_joint(name=name,type=mj.mjtJoint.mjJNT_SLIDE,axis=[0,0,-1])
    probe.add_geom(name=name,type=mj.mjtGeom.mjGEOM_SPHERE,size=[.004,0,0],mass=mass)


def check_pedals(case, name, labels):
    m,d = model_for(name)
    spec = mj.MjSpec.from_string(xml(name,fixed=True,decoration=False))
    keys = ["pedal_"+label for label in labels]
    for key in keys:
        ball(spec,"foot_"+key,d.site(key+"_touch").xpos,1.4)
    m = spec.compile()
    d = mj.MjData(m)
    steps(m,d,.12)
    case.assertEqual(pairs(m,d),{frozenset((k,"foot_"+k)) for k in keys})
    for key in keys:
        case.assertAlmostEqual(d.joint(key).qpos[0],.18,delta=.002)
        d.joint("foot_"+key).qvel[0] = -2
    steps(m,d,.12)
    case.assertEqual(d.ncon,0)
    for key in keys:
        case.assertAlmostEqual(d.joint(key).qpos[0],0,delta=.0001)


class Harp(unittest.TestCase):
    def test_courses(self):
        for name in family("harp"):
            p = MODELS[name]
            m,d = model_for(name)
            courses = harp_courses(p)
            self.assertEqual((len(courses),m.ntendon),(47,47))
            self.assertEqual([c.midi for c in courses],
                             [i for i in range(24,104) if i%12 in (0,2,4,5,7,9,11)])
            for c in courses:
                key = f"string{c.midi}"
                bridge,nut,center = (d.site(key+"_"+s).xpos for s in ("bridge","nut","touch"))
                np.testing.assert_allclose(nut-bridge,[0,0,c.length],atol=2e-9)
                np.testing.assert_allclose(center,bridge+(nut-bridge)*(11/30),atol=2e-9)
                self.assertAlmostEqual(m.geom(key).size[0],c.radius)
                k = c.tension*(1/(center[2]-bridge[2])+1/(nut[2]-center[2]))
                self.assertAlmostEqual(m.joint(f"pluck{c.midi}").stiffness[0]/k,1,delta=1e-7)
                # Undo the half-step disk to compare with the published D-flats.
                if c.midi%12==2 and 50<=c.midi<=86:
                    i = (c.midi-50)//12
                    self.assertAlmostEqual(c.length*2**(1/12),(.975,.542,.310,.176)[i])
                    self.assertEqual(c.tension,(260,168,129,86)[i])

    def test_frequency(self):
        for name in family("harp"):
            m,d = model_for(name)
            courses = harp_courses(MODELS[name])
            indices = [m.joint(f"pluck{c.midi}").qposadr[0] for c in courses]
            d.qpos[indices] = .001
            record = []
            for _ in range(round(.11/m.opt.timestep)):
                mj.mj_step(m,d)
                record.append(d.qpos[indices])
            self.assertFalse(d.warning.number.any())
            for midi,signal in zip([c.midi for c in courses],np.array(record).T):
                i, = np.where((signal[:-1]<0)&(signal[1:]>=0))
                crossing = i-signal[i]/(signal[i+1]-signal[i])
                self.assertGreaterEqual(len(crossing),2)
                hz = 1/(np.diff(crossing).mean()*m.opt.timestep)
                self.assertAlmostEqual(hz/(440*2**((midi-69)/12)),1,delta=.003)

    def test_pluck(self):
        for name in family("harp"):
            m,d = model_for(name)
            courses = harp_courses(MODELS[name])
            spec = mj.MjSpec.from_string(xml(name,fixed=True,decoration=False))
            for c in courses:
                pos = d.site(f"string{c.midi}_touch").xpos-[0,.004+c.radius,0]
                probe = spec.worldbody.add_body(name=f"pick{c.midi}",pos=pos,mocap=True)
                probe.add_geom(name=f"pick{c.midi}",type=mj.mjtGeom.mjGEOM_SPHERE,
                               size=[.004,0,0],mass=.005)
            m = spec.compile()
            d = mj.MjData(m)
            n = round(.04/m.opt.timestep)
            start = d.mocap_pos[:,1].copy()
            for j in range(n):
                d.mocap_pos[:,1] = start+.0005*(1-math.cos(math.pi*(j+1)/n))
                mj.mj_step(m,d)
            steps(m,d,.02)
            expected = {frozenset((f"pick{c.midi}",f"string{c.midi}")) for c in courses}
            self.assertEqual(pairs(m,d),expected)
            for c in courses:
                s = d.joint(f"pluck{c.midi}")
                self.assertAlmostEqual(s.qpos[0],.001,delta=2e-5)
                force = d.qfrc_constraint[m.joint(f"pluck{c.midi}").dofadr[0]]
                load = .001*c.tension/(c.length*(11/30)*(19/30))
                self.assertAlmostEqual(force/load,1,delta=.02)
            d.mocap_pos[:,1] -= .02
            steps(m,d,.009)
            self.assertEqual(d.ncon,0)
            self.assertLess(d.joint("pluck24").qpos[0],0)

    def test_pedals(self):
        for name in family("harp"):
            check_pedals(self,name,"DCBEFGA")


class Keyboard(unittest.TestCase):
    def test_geometry(self):
        for name in family("keyboard"):
            p = MODELS[name]
            m,d = model_for(name)
            notes = range(p["first_midi"],p["first_midi"]+p["keys"])
            self.assertEqual(len(notes),m.neq)
            self.assertEqual((notes.start,notes[-1]),(21,108) if name=="piano" else (60,115))
            previous = None
            for note in notes:
                point = d.site(f"key{note}_touch").xpos
                sharp = note%12 in (1,3,6,8,10)
                self.assertAlmostEqual(point[2],.752 if sharp else .74)
                if not sharp:
                    if previous is not None:
                        self.assertAlmostEqual(point[0]-previous,.0236)
                    previous = point[0]
                impact = d.site(f"strike{note}").xpos
                self.assertAlmostEqual(impact[2]-d.site(f"hammer{note}_crown").xpos[2],.048)
                if name=="piano":
                    a,b = (d.site(f"string{note}_"+end).xpos for end in ("nut","bridge"))
                    for i in range(unisons(note)):
                        wire = m.geom(f"string{note}_{i}")
                        self.assertAlmostEqual(wire.size[1]*2,piano_length(p,note))
                    self.assertLess(np.linalg.norm(np.cross(impact-a,b-a)),2e-9)
                else:
                    bar = m.geom(f"plate{note}")
                    self.assertAlmostEqual(bar.pos[2]-bar.size[2],impact[2])

    def test_force(self):
        for name in family("keyboard"):
            p = MODELS[name]
            m,d = model_for(name)
            notes = range(p["first_midi"],p["first_midi"]+p["keys"])
            for i,note in enumerate(notes):
                # The 4 mm gauge depth falls slightly short of 40% of a stroke.
                theta = m.joint(f"key{note}").range[1]*4/10.25
                d.joint(f"key{note}").qpos[0] = theta
                d.joint(f"hammer{note}").qpos[0] = theta*m.eq_data[i,1]
            mj.mj_forward(m,d)
            for i,note in enumerate(notes):
                j = m.joint(f"key{note}").dofadr[0]
                h = m.joint(f"hammer{note}").dofadr[0]
                arm = -m.site(f"key{note}_touch").pos[1]
                slope = m.eq_data[i,1]
                lever = d.body(f"key{note}").xpos[1]-d.site(f"key{note}_touch").xpos[1]
                force = (d.qfrc_bias[j]+slope*d.qfrc_bias[h])/lever
                self.assertAlmostEqual(force/9.81,.001*p["downweight_g"][5*i//p["keys"]],
                                       delta=.00001)
                # Twice the kinetic energy at unit contact speed.
                v = np.zeros(m.nv)
                v[j], v[h] = 1/arm,slope/arm
                momentum = np.zeros_like(v)
                mj.mj_mulM(m,d,momentum,v)
                self.assertAlmostEqual(v@momentum,.308)

    def test_stroke(self):
        for name in family("keyboard"):
            p = MODELS[name]
            m,d = model_for(name)
            notes = range(p["first_midi"],p["first_midi"]+p["keys"])
            for parity in (0,1):
                spec = mj.MjSpec.from_string(xml(name,fixed=True,decoration=False))
                for note in notes:
                    ball(spec,f"finger{note}",d.site(f"key{note}_touch").xpos,
                         .14 if note%2==parity else .03)
                loaded = spec.compile()
                state = mj.MjData(loaded)
                steps(loaded,state,.27)
                self.assertEqual(pairs(loaded,state),{frozenset((f"finger{i}",f"key{i}"))
                                                      for i in notes})
                for note in notes:
                    key,hammer = f"key{note}_touch",f"hammer{note}_crown"
                    dip = d.site(key).xpos[2]-state.site(key).xpos[2]
                    rise = state.site(hammer).xpos[2]-d.site(hammer).xpos[2]
                    active = note%2==parity
                    self.assertAlmostEqual(dip,.01025*active,delta=.00004)
                    self.assertAlmostEqual(rise,.048*active,delta=.0002)
                    state.joint(f"finger{note}").qvel[0] = -2
                steps(loaded,state,.22)
                self.assertEqual(state.ncon,0)
                self.assertLess(abs(state.qpos[:m.nq]).max(),1e-4)

    def test_pedals(self):
        for name in family("keyboard"):
            labels = ("soft","sostenuto","sustain") if name=="piano" else ("soft",)
            check_pedals(self,name,labels)
