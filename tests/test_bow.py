"""Mass, balance, swing weight and reach of the four bows."""
import unittest

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
import bow_loads as study
import bow_tilt
from helpers import MODELS, advance, assert_stable, courses, family, fixed, touches


class Bow(unittest.TestCase):
    def test_redistribution(self):
        np.testing.assert_allclose(study.predict("A"),[60.05,195.,4.92])
        np.testing.assert_allclose(study.predict("A",journal=True),[60.05,195.,4.95])
        self.assertEqual(set(study.HELD),set("BCDE"))
        for journal in (False,True):
            for config,errors in study.errors(journal=journal).items():
                with self.subTest(journal=journal,config=config):
                    self.assertTrue(np.all(errors<=[5.,5.,10.]),errors)
        # Reusing A without moving the masses fails on independent properties.
        reference = study.predict("A")
        self.assertGreater(abs(reference[1]-study.HELD["E"][1]),5)
        self.assertGreater(abs(reference[2]/study.HELD["C"][2]-1),.10)

    def test_balance(self):
        # Hang each bow from a hinge at the frog end of the hair, as in a
        # pendulum measurement, and read off its first and second moments.
        for name in family("bow"):
            with self.subTest(name=name):
                p = MODELS[name]
                mass, balance, swing = .001*p["mass_g"], .001*p["balance_mm"], .001*p["pivot_inertia_g_m2"]
                spec = fixed(name)
                pivot = spec.site("hair_start").pos
                spec.body(name).add_joint(type=mj.mjtJoint.mjJNT_HINGE, axis=[1,0,0], pos=pivot)
                m = spec.compile()
                d = mj.MjData(m)
                mj.mj_forward(m, d)
                self.assertAlmostEqual(m.body_mass.sum(), mass)
                self.assertAlmostEqual(pivot[1]-d.xipos[1,1], balance)
                np.testing.assert_allclose(d.site("balance").xpos, d.xipos[1], atol=1e-9)
                inertia = np.zeros(1)
                mj.mj_mulM(m, d, inertia, np.ones(1))
                self.assertAlmostEqual(inertia[0], swing)
                self.assertAlmostEqual(d.qacc[0], 9.81*mass*balance/swing)

    def test_dimensions(self):
        for name in family("bow"):
            with self.subTest(name=name):
                p = MODELS[name]
                m = fixed(name).compile()
                d = mj.MjData(m)
                mj.mj_forward(m, d)
                # The margin rounds the edges and completes the published size.
                hair = m.geom("hair").size+m.geom("hair").margin
                self.assertAlmostEqual(2000*hair[1], p["hair_mm"])
                self.assertAlmostEqual(2000*hair[0], p["hair_width_mm"])
                nose = m.site("hair_end").pos[1]-.001*p["head_mm"]
                self.assertAlmostEqual(1000*(m.site("stick_origin").pos[1]-nose), p["length_mm"])
                if p["head_mm"]:
                    tip = m.geom("tip")
                    vertices = m.mesh_vert[:m.mesh_vertnum[0]]
                    y = d.geom_xpos[tip.id,1]+(vertices @ d.geom_xmat[tip.id].reshape(3,3).T)[:,1]
                    self.assertAlmostEqual(y.min(), nose, places=6)

    def test_resting_force(self):
        # Hold the frog loosely and rest the hair on a rod 40 cm away. The lever
        # rule gives the force, which grows with the weight and balance point.
        for name in family("bow"):
            with self.subTest(name=name):
                p = MODELS[name]
                spec = fixed(name)
                spec.option.timestep = .0001
                pivot = spec.site("hair_start").pos
                spec.body(name).add_joint(type=mj.mjtJoint.mjJNT_HINGE, axis=[1,0,0], pos=pivot, damping=.01)
                spec.worldbody.add_geom(name="rod", type=mj.mjtGeom.mjGEOM_CAPSULE, size=[.001,0,0],
                                        fromto=[-.05,pivot[1]-.4,pivot[2]-.0015,.05,pivot[1]-.4,pivot[2]-.0015])
                m = spec.compile()
                d = mj.MjData(m)
                advance(m, d, 1.)
                self.assertEqual(touches(m, d), {frozenset(("hair","rod"))})
                self.assertLess(abs(d.qvel[0]), 1e-4)
                force = np.zeros(6)
                total = 0.
                for k in range(d.ncon):
                    mj.mj_contactForce(m, d, k, force)
                    total += force[0]
                expected = 9.81*p["mass_g"]*p["balance_mm"]/400*.001
                self.assertAlmostEqual(total/expected, 1., delta=.01)

    def test_string_selection(self):
        # Each bow must reach every string of its instrument without touching another.
        for name in family("bowed"):
            tool = f"{name}_bow"
            scene = fixed(name)
            scene.attach(om.get(tool).spec(), prefix="bow/", frame=scene.worldbody.add_frame())
            m = scene.compile()
            d = mj.MjData(m)
            hair = m.geom("bow/hair")
            for i,s in enumerate(courses(name,MODELS[name])):
                with self.subTest(model=name,course=i):
                    a = m.site(f"string{i}_nut").pos
                    b = m.site(f"string{i}_bridge").pos
                    pt = .1*a+.9*b
                    angle = -np.arcsin(pt[1]*1000/MODELS[name]["crown_radii_mm"][1])
                    norm = np.array([0,-np.sin(angle),np.cos(angle)])
                    along = np.array([0,np.cos(angle),np.sin(angle)])
                    # Tilt to the crown tangent and advance the hair surface by 50 µm.
                    middle, height = -hair.pos[1], hair.size[2]+hair.margin[0]-hair.pos[2]
                    q = d.joint("bow/root").qpos
                    q[:3] = pt+along*middle+norm*(height+s.radius-.00005)
                    q[3:] = [np.cos(.5*angle),np.sin(.5*angle),0,0]
                    mj.mj_forward(m,d)
                    self.assertEqual(touches(m,d),{frozenset(("bow/hair",f"string{i}"))})

    def test_tilted_bow(self):
        # A sharp edge knocks the bow along a thin string once the string sinks in deeper than its
        # radius. The transverse strings at their coarser step sink in that far.
        soft = dict(longitudinal=False)
        for name, i, how in (("violin", 3, dict(soft)), ("violin", 3, dict(soft, press=1., drop=.003)),
                             ("viola", 3, dict(soft, drop=.003)),
                             ("violin", 3, dict(press=5., drop=.005, intermediate_strings=True))):
            with self.subTest(name=name, course=i, **how):
                knock, load, contact = bow_tilt.play(name, i, 15, sharp=True, **how)
                # MuJoCo 4.2 also resolves the sharp control without a knock.
                # Require the original failure only on the affected engine.
                if mj.__version__ == "4.0.1":
                    self.assertGreater(knock, 20.)
                rounded = bow_tilt.play(name, i, 15, **how)
                self.assertLess(rounded[0], 6.)
                self.assertAlmostEqual(rounded[1]/load, 1., delta=.03)
                self.assertGreater(rounded[2], contact-.01)

    def test_drop(self):
        # Let the free bow fall a few millimetres onto the two middle strings.
        for name in family("bowed"):
            with self.subTest(name=name):
                scene = fixed(name)
                bow = om.get(f"{name}_bow").spec()
                hair = bow.geom("hair").pos.copy()
                x = .9*.001*MODELS[name]["scale_mm"]
                crown = max(scene.site(f"string{i}_bridge").pos[2] for i in range(4))
                frame = scene.worldbody.add_frame(pos=[x, -bow.site("balance").pos[1], crown-hair[2]+.004])
                scene.attach(bow, prefix="bow/", frame=frame)
                m = scene.compile()
                d = mj.MjData(m)
                seen = set()
                for _ in range(round(.05/m.opt.timestep)):
                    mj.mj_step(m, d)
                    if d.ncon:
                        seen |= touches(m, d)
                assert_stable(d)
                self.assertTrue(seen & {frozenset(("bow/hair",f"string{i}")) for i in (1,2)})
                self.assertTrue(all("bow/hair" in pair for pair in seen), seen)
