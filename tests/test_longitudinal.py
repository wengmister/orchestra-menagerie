"""Checks of the distributed instruments with no benchmark fingertip or audio."""
from copy import copy
import unittest

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from helpers import MODELS, advance, assert_stable, courses, family, fixed, touches
from orchestra_menagerie.generator.bowed import GRID
from orchestra_menagerie.mechanics import StringSensor


def shear_trial(name):
    """Press four rigid tips at quarter scale, then fork the same state for opposite pulls."""
    spec = fixed(name)
    spec.option.gravity[:] = 0.
    for i, s in enumerate(courses(name, MODELS[name])):
        a, b = (spec.site(f"string{i}_{end}").pos for end in ("nut", "bridge"))
        along = (b-a)/s.length
        down = spec.joint(f"string{i}_9_down").axis
        pos = .75*a + .25*b - down*(s.radius+.002501)
        body = spec.worldbody.add_body(name=f"slider{i}", pos=pos)
        for key, axis in (("press", down), ("pull", along)):
            body.add_joint(name=f"{key}{i}", type=mj.mjtJoint.mjJNT_SLIDE, axis=axis, damping=2.)
        body.add_geom(name=f"tip{i}", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.0025, 0, 0],
                      mass=.002, conaffinity=2)
    m = spec.compile()
    initial = mj.MjData(m)
    for i in range(4):
        initial.joint(f"press{i}").qfrc_applied[0] = .35
    advance(m, initial, .012)
    for sign in (-1, 1):
        d = copy(initial)
        for i in range(4):
            d.joint(f"pull{i}").qfrc_applied[0] = sign*.04
        advance(m, d, .02)
        nodes = [d.joint(f"string{i}_9_along") for i in range(4)]
        samples = []
        for _ in range(80):
            advance(m, d, .0002)
            samples.append([(node.qpos[0], node.qfrc_constraint[0]) for node in nodes])
        assert_stable(d)
        yield sign, touches(m, d), np.mean(samples, axis=0)


class Longitudinal(unittest.TestCase):
    def test_rigid_contact(self):
        for name in family("bowed"):
            with self.subTest(model=name):
                motion = []
                for sign, contacts, samples in shear_trial(name):
                    for i in range(4):
                        self.assertIn({f"tip{i}", f"string{i}"}, contacts)
                    np.testing.assert_allclose(samples[:, 1], sign*.04, atol=.003)
                    motion.append(samples[:, 0])
                # Opposite pulls cancel the axial shift from the vertical press.
                expected = [.08 * .25 * .75 * s.length/s.rigidity
                            for s in courses(name, MODELS[name])]
                np.testing.assert_allclose(motion[1]-motion[0], expected, rtol=.025, atol=0.)

    def test_moving_instrument(self):
        # The hand or instrument may be anywhere in a larger scene.
        scene = mj.MjSpec()
        source = om.get("violin").spec()
        for key in ("timestep", "ccd_tolerance", "ccd_iterations", "impratio", "cone"):
            setattr(scene.option, key, getattr(source.option, key))
        frame = scene.worldbody.add_frame()
        scene.attach(source, prefix="left/", frame=frame)
        m = scene.compile()
        d = mj.MjData(m)
        sensor = StringSensor(m, 2, prefix="left/")
        d.joint("left/root").qpos[:] = [1.2, -.3, .8, .5, -.5, -.5, .5]
        d.joint("left/string2_9_along").qpos[0] = 1.e-6
        mj.mj_forward(m, d)
        reading = sensor.read(d, .081525)
        self.assertAlmostEqual(reading.axial_m, 1.e-6, delta=1.e-12)
        self.assertLess(reading.sound_stop_m, .081525)
        self.assertEqual(sensor.read(d).sound_stop_m, 0.)
        with self.assertRaises(ValueError):
            sensor.read(d, .4)

    def test_axial_step(self):
        # For semi-implicit Euler with explicit edge drag, 4M-2dt*C-dt²*K
        # must be positive definite about the straight initial configuration.
        D = np.diff(np.pad(np.eye(27), ((1, 1), (0, 0))), axis=0)
        for name in family("bowed"):
            model = fixed(name).compile()
            dt = model.opt.timestep
            for i in range(4):
                ids = [model.tendon(f"string{i}_span_{j}").id for j in range(28)]
                mass = model.body_mass[model.flex_vertbodyid.reshape(4, 29)[i, 1:-1]]
                drag = model.tendon_damping[ids] + model.flex_edgedamping[i]
                terms = 2*dt*drag + dt**2*model.tendon_stiffness[ids]
                margin = 4*np.diag(mass) - D.T @ (terms[:, None]*D)
                self.assertGreater(np.linalg.eigvalsh(margin)[0], 0., (name, i))

    def test_loaded_spans(self):
        for name in family("bowed"):
            m = fixed(name).compile()
            d = mj.MjData(m)
            self.assertEqual(m.nv, 4*27*3)
            self.assertEqual(m.nu, 0)
            mj.mj_forward(m, d)
            np.testing.assert_allclose(d.qfrc_passive, 0., atol=1.e-7)
            for i, s in enumerate(courses(name, MODELS[name])):
                with self.subTest(model=name, course=i):
                    # Impose the axial equilibrium shape under 1 N at quarter scale.
                    # The bridge span loses 0.25 N and the nut span gains 0.75 N.
                    shift = .25*.75*s.length/s.rigidity
                    for j, u in enumerate(GRID[1:-1], 1):
                        d.joint(f"string{i}_{j}_along").qpos[0] = shift*min(u/.25, (1-u)/.75)
                    mj.mj_forward(m, d)
                    reading = StringSensor(m, i).read(d, .25*s.length)
                    self.assertAlmostEqual(reading.axial_m, shift, delta=1.e-10)
                    self.assertAlmostEqual(reading.bridge_tension_N, s.tension-.25, delta=1.e-7)
                    self.assertLess(reading.sound_stop_m, .25*s.length)
                    node = m.joint(f"string{i}_9_along").dofadr[0]
                    self.assertAlmostEqual(d.qfrc_passive[node], -1., delta=1.e-7)
                    for j, change in ((0, .75), (27, -.25)):
                        k = m.tendon(f"string{i}_span_{j}").id
                        extension = d.ten_length[k] - m.tendon_lengthspring[k, 1]
                        self.assertAlmostEqual(m.tendon_stiffness[k]*extension,
                                               s.tension+change, delta=1.e-7)
