"""Mechanical conformance checks. No player, controller or musical score."""
import unittest

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie.generator.bowed import SEGMENTS
from orchestra_menagerie.generator.pistons import Valve
from helpers import MODELS, advance, assert_stable, courses, family, touches, xml


def press(spec, pos, mass=.06):
    """A gravity-loaded spherical probe sliding vertically at a known point."""
    body = spec.worldbody.add_body(name="probe", pos=np.asarray(pos)+[0,0,.006])
    body.add_joint(name="press", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0,0,-1])
    body.add_geom(name="ball", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.005,0,0], mass=mass)
    m = spec.compile()
    d = mj.MjData(m)
    advance(m, d, 4.)
    return m, d


def withdraw(m, d):
    # Launch only the test probe. The mechanism has to return on its own.
    d.joint("press").qvel[0] = -1.6
    advance(m, d, .15)


class Models(unittest.TestCase):
    def test_distribution(self):
        for name, p in MODELS.items():
            with self.subTest(model=name):
                self.assertEqual(om.get(name).xml().read_text(encoding="utf8"), xml(name))
                m = om.load(name, name)
                self.assertEqual((m.nu, m.nmocap), (0,0))
                self.assertEqual(m.joint("root").type[0], mj.mjtJoint.mjJNT_FREE)
                if "mass_g" in p:
                    mass = p["mass_g"]/1000
                    if p["family"] == "slide":
                        mass += p["mouth_mass_g"]/1000
                elif p["family"] == "piston":
                    mass = p["body_kg"] + p["piston_g"]*.001*p["valves"]
                else:
                    mass = p["body_kg"] + sum(s.mass for s in courses(name,p))
                    self.assertEqual(m.nflex, 4)
                    self.assertEqual(m.ntendon, 4*(5*SEGMENTS-2))
                self.assertAlmostEqual(m.body_mass.sum(), mass)
                d = mj.MjData(m)
                advance(m,d,.1)
                # The strainer presses the snare wires against the lower head.
                self.assertEqual(d.ncon, int(name == "snare_drum"))
                self.assertAlmostEqual(d.qpos[2], -.5*9.81*.1*(.1+m.opt.timestep), delta=2e-6)
                assert_stable(d)

    def test_rigid_scale(self):
        for name in family("bowed"):
            m = mj.MjModel.from_xml_string(xml(name, fixed=True, rigid_strings=True))
            self.assertEqual((m.nv, m.neq), (0,0))
            for i in range(4):
                self.assertAlmostEqual(m.geom(f"string{i}").size[1]*2, MODELS[name]["scale_mm"]/1000)

    def test_all_valves(self):
        for name in family("piston"):
            v = Valve(MODELS[name])
            for i in range(MODELS[name]["valves"]):
                for mass in (.060, .100, .140) if name == "trumpet" else (.060, .180, .300):
                    with self.subTest(model=name, valve=i, kg=mass):
                        spec = mj.MjSpec.from_string(xml(name, fixed=True))
                        center = spec.body(f"piston{i}").pos + spec.site(f"button{i}").pos
                        m, d = press(spec, center, mass)
                        self.assertEqual(touches(m,d), {frozenset(("ball",f"cap{i}"))})
                        expected = np.zeros(MODELS[name]["valves"])
                        expected[i] = (mass+v.mass)*9.81/v.rate - v.preload
                        self.assertTrue(0 < expected[i] < v.stroke)
                        valves = [m.joint(f"valve{j}").qposadr[0] for j in range(len(expected))]
                        np.testing.assert_allclose(d.qpos[valves], expected, atol=.00001)
                        np.testing.assert_allclose(d.qvel, 0, atol=.0001)
                        np.testing.assert_allclose(m.joint(f"valve{i}").range, (0,v.stroke))
                        assert_stable(d)
                        withdraw(m, d)
                        self.assertEqual(d.ncon, 0)
                        np.testing.assert_allclose(d.qpos[:-1], 0, atol=.00001)  # and the slide
                        assert_stable(d)

    def test_valve_stops(self):
        for name in family("piston"):
            for i in range(MODELS[name]["valves"]):
                with self.subTest(model=name, valve=i):
                    spec = mj.MjSpec.from_string(xml(name, fixed=True, decoration=False))
                    m, d = press(spec, spec.body(f"piston{i}").pos, mass=.18 if name == "trumpet" else .40)
                    self.assertIn({"ball", f"cap{i}"}, touches(m, d))
                    self.assertAlmostEqual(d.joint(f"valve{i}").qpos[0],
                                           MODELS[name]["travel_mm"]/1000, delta=.00001)
                    assert_stable(d)

    def test_support_release(self):
        for name in ("violin", "viola"):
            spec = om.get(name).spec()
            rest = spec.worldbody.add_body(name="rest", mocap=True)
            for site in ("thumb", "shoulder_rest"):
                center = np.asarray(spec.site(site).pos)-[0,0,.0055]
                rest.add_geom(name=site+"_pad", type=mj.mjtGeom.mjGEOM_BOX,
                              size=[.018,.045,.005], pos=center, solref=[.005,1])
            m = spec.compile()
            d = mj.MjData(m)
            advance(m,d,.5)
            self.assertIn({"neck","thumb_pad"}, touches(m, d))
            self.assertIn({"shoulder_rest","shoulder_rest_pad"}, touches(m, d))
            self.assertLess(np.linalg.norm(d.qpos[:3]), .001)
            z = d.qpos[2]
            d.mocap_pos[0,2] -= .4
            advance(m,d,.1)
            self.assertAlmostEqual(z-d.qpos[2], .5*9.81*.1*(.1+m.opt.timestep), delta=.0002)
            self.assertEqual(d.ncon, 0)
            assert_stable(d)

    def test_endpin(self):
        for name in ("cello", "double_bass"):
            spec = om.get(name).spec()
            # Rotate the long axis toward the floor. The endpin should be first to hit.
            spec.body(name).quat = [2**-.5,0,2**-.5,0]
            spec.body(name).pos = [0,0,spec.site("endpin_tip").pos[0]+.001]
            spec.worldbody.add_geom(name="floor", type=mj.mjtGeom.mjGEOM_PLANE, size=[0,0,.05])
            m = spec.compile()
            d = mj.MjData(m)
            for _ in range(round(.03/m.opt.timestep)):
                mj.mj_step(m, d)
                if d.ncon:
                    break
            self.assertIn({"endpin","floor"}, touches(m, d))
            assert_stable(d)

    def test_bow_attachment(self):
        scene = mj.MjSpec.from_string(xml("violin", fixed=True))
        frame = scene.worldbody.add_frame(pos=[.29,.22,.027])
        scene.attach(om.get("violin_bow").spec(), prefix="bow/", frame=frame)
        m = scene.compile()
        d = mj.MjData(m)
        observed = set()
        for _ in range(round(.075/m.opt.timestep)):
            mj.mj_step(m,d)
            observed.update(touches(m,d))
        for i in (1,2):
            self.assertIn({"bow/hair",f"string{i}"}, observed)
        assert_stable(d)
