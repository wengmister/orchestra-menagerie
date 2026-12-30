"""Check the supported piston mechanisms and the free horn's physical envelope."""
import unittest
from itertools import product
from statistics import median

import mujoco as mj
import numpy as np

from orchestra_menagerie.generator import VALVE_ACTIONS, parameters
from orchestra_menagerie.generator.pistons import GRAVITY, Valve
from helpers import MODELS, family, touches, xml
from valve_rig import comparisons, supported


class Pistons(unittest.TestCase):
    def test_force_sweep(self):
        for name,action in product(family("piston"),VALVE_ACTIONS):
            p = parameters(name,action)
            v = Valve(p)
            for pose, g in GRAVITY.items():
                m = supported(name,pose,action)
                d = mj.MjData(m)
                for i in range(p["valves"]):
                    with self.subTest(model=name, action=action, pose=pose, valve=i):
                        for fraction in (.01,.25,.5,.75,.99):
                            q = v.stroke*fraction
                            for speed in (-.25,0,.25):
                                mj.mj_resetData(m,d)
                                joint = d.joint(f"valve{i}")
                                joint.qpos[0], joint.qvel[0] = q, speed
                                mj.mj_forward(m,d)
                                required = v.hold(q,g) + speed*v.damping
                                self.assertAlmostEqual(-v.mass*joint.qacc[0], required, places=7)
                                self.assertEqual(d.ncon, 0)

    def test_passive_return(self):
        for name,action,pose in product(family("piston"),VALVE_ACTIONS,GRAVITY):
            runs = list(comparisons(name,pose,action))
            self.assertEqual(len(runs), MODELS[name]["valves"])
            for i, exact, full, half in runs:
                with self.subTest(model=name, action=action, pose=pose, valve=i):
                    self.assertLess(abs(full.t90-exact), .00006)
                    self.assertLess(full.trajectory_error, .000055)
                    self.assertLess(abs(half.t90-exact), .6*abs(full.t90-exact))
                    self.assertLess(half.trajectory_error, .6*full.trajectory_error)
                    for result in (full,half):
                        self.assertLess(result.neighbor_motion, .000003)
                        self.assertLess(result.overshoot, .00025)
                        self.assertTrue(result.t90 < result.settled < .1)
                    self.assertLess(abs(half.settled-full.settled), .004)
                    self.assertLess(abs(half.overshoot-full.overshoot), .0001)

    def test_actions(self):
        rates = {"trumpet": (61.233,71.030,83.456), "tuba": (89.981,109.063,132.195)}
        for name,expected in rates.items():
            original = MODELS[name].copy()
            for action,rate in zip(VALVE_ACTIONS,expected,strict=True):
                v = Valve(parameters(name,action))
                m = supported(name,"down",action)
                self.assertAlmostEqual(v.rate,rate,delta=.001)
                self.assertGreater(v.hold(0),0)
                self.assertGreater(v.compressed,v.solid)
                for i in range(original["valves"]):
                    joint = m.joint(f"valve{i}")
                    self.assertAlmostEqual(joint.stiffness[0],rate,delta=.001)
                    self.assertAlmostEqual(m.body(f"piston{i}").mass[0]*1000,original["piston_g"])
                    self.assertAlmostEqual(joint.range[1]*1000,original["travel_mm"])
                    self.assertAlmostEqual(-1000*m.qpos_spring[joint.qposadr[0]],original["preload_mm"])
            self.assertEqual(original,MODELS[name])
        for name,action in (("tuba","soft"),("violin","light")):
            with self.assertRaises(ValueError):
                xml(name,valve_action=action)

    def test_springs(self):
        # Recalculate from reference dimensions in mm and N/mm² (docs/modeling/piston_valves.md).
        reference = {
            "trumpet": (median([1070,1075,1080]), (33+39)/2+2+5, 16,
                        68500*.65**4/(8*15.10**3*6.25)),
            "tuba": (10000, 95+15, round(65/64*25.4,1),
                     68500*.8**4/(8*15.90**3*8)),
        }
        for name in family("piston"):
            p = MODELS[name]
            total, grams, stroke, rate = reference[name]
            v = Valve(p)
            self.assertGreater(v.compressed, v.solid)
            self.assertGreater(v.hold(0), 0)
            self.assertAlmostEqual(v.rate, 1000*rate)
            self.assertAlmostEqual(v.stroke*1000, stroke)
            for invalid in (dict(preload_mm=1), dict(spring_free_mm=stroke+p["preload_mm"]+2),
                            dict(active_turns=p["turns"]+1), dict(damping_Ns_m=float("nan"))):
                with self.assertRaises(ValueError):
                    Valve(dict(p, **invalid))
            m = mj.MjModel.from_xml_string(xml(name))
            self.assertAlmostEqual(m.body_mass.sum()*1000, total)
            for i in range(p["valves"]):
                self.assertAlmostEqual(m.body(f"piston{i}").mass[0]*1000, grams)

    def test_clearance(self):
        for name in family("piston"):
            p = MODELS[name]
            m = mj.MjModel.from_xml_string(xml(name, fixed=True))
            d = mj.MjData(m)
            for i in range(p["valves"]):
                with self.subTest(name=name, valve=i):
                    x,y = (1-i)*p["spacing_mm"]*.001,0.
                    if i == 3:
                        x,y = p["fourth_x_mm"]*.001,p["fourth_y_mm"]*.001
                    for fraction in (0, .5, 1):
                        d.qpos[:] = 0
                        q = fraction*p["travel_mm"]*.001
                        d.joint(f"valve{i}").qpos[0] = q
                        mj.mj_forward(m, d)
                        cap, stem, case = [m.geom(f"{g}{i}") for g in ("cap","stem","case")]
                        z = lambda g: d.geom_xpos[g.id,2]
                        site = d.site(f"button{i}").xpos
                        np.testing.assert_allclose(site, (x,y,-q), atol=1e-10)
                        for g in (cap, stem, case):
                            self.assertEqual((g.contype[0],g.conaffinity[0]), (2,1))
                            np.testing.assert_allclose(d.geom_xpos[g.id,:2], (x,y))
                        for j in range(i):
                            other = m.geom(f"case{j}")
                            delta = d.geom_xpos[case.id,:2]-d.geom_xpos[other.id,:2]
                            self.assertGreater(np.linalg.norm(delta), case.size[0]+other.size[0])
                            self.assertGreater(np.linalg.norm(delta), cap.size[0]+m.geom(f"cap{j}").size[0])
                        self.assertAlmostEqual(cap.size[0]*1000, p["radius_mm"])
                        self.assertAlmostEqual(z(cap)+cap.size[1], site[2])
                        self.assertAlmostEqual(z(stem)+stem.size[1], z(cap)-cap.size[1])
                        top = z(case)+case.size[1]
                        self.assertGreater(z(cap)-cap.size[1]-top, .0019)
                        self.assertLess(z(stem)-stem.size[1], top)
                        com = d.body(f"piston{i}").xipos[2]
                        self.assertTrue(top-2*case.size[1] < com < top)
                        if fraction == 1:
                            # Cylinder top abuts stem. Reflect it about the COM for the lower end.
                            base = 2*com-(z(stem)-stem.size[1])
                            space = base-(top-2*case.size[1])
                            self.assertAlmostEqual(space,.006+(Valve(p).compressed if name=="tuba" else 0))
                        if name == "trumpet":
                            self.assertGreater(d.site("mouthpiece").xpos[0], x)

    def test_mouthpiece(self):
        for name in family("piston"):
            spec = mj.MjSpec.from_string(xml(name, fixed=True, decoration=False))
            ball = spec.worldbody.add_body(name="probe")
            ball.add_freejoint()
            ball.add_geom(name="ball", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.005,0,0])
            m = spec.compile()
            d = mj.MjData(m)
            center = m.site("mouthpiece").pos
            normal = np.array([0,-1,0] if name=="tuba" else [1,0,0])
            # A small probe can enter the opening, then touches each rim segment.
            d.qpos[-7:-4] = center
            mj.mj_forward(m,d)
            self.assertEqual(d.ncon,0)
            for i in range(32):
                label = "mouthpiece" if i == 0 else f"mouthpiece{i}"
                g = m.geom(label)
                pos = d.geom_xpos[g.id].copy()
                offset = pos-center+normal*g.size[0]
                self.assertAlmostEqual(offset @ normal,0.)
                opening = 2000*(np.linalg.norm(offset)-g.size[0])
                self.assertAlmostEqual(opening,32.06 if name=="tuba" else 16.46,places=5)
                d.qpos[-7:-4] = pos+normal*(.0049+g.size[0])
                mj.mj_forward(m,d)
                self.assertIn({"ball",label}, touches(m,d))

    def test_projection(self):
        # Reproject the compiled sites into the two source images (docs/modeling/piston_valves.md).
        # Tolerances check transcription and signs, not photographic accuracy.
        for name in family("piston"):
            m = mj.MjModel.from_xml_string(xml(name,fixed=True))
            d = mj.MjData(m)
            mj.mj_forward(m,d)
            tuba = name == "tuba"
            buttons = ([(265,417),(229,417),(194,417),(167,423)] if tuba else
                       [(736,146),(813,146),(890,146)])
            points = [d.site(f"button{i}").xpos for i in range(len(buttons))]
            rim = np.mean([d.geom(f"rim{i}").xpos for i in range(48)],axis=0)
            points.extend([rim, d.site("mouthpiece").xpos])
            x,y,z = (np.array(points)*1000).T
            if tuba:
                u,v = 229+x*464/443, 417-(.98*z+.20*y)*1063/1018
                target = buttons+[(444,87),(601,535)]
                g = m.geom("bottom_bow")
                self.assertAlmostEqual(1000*(g.size[0]-d.geom_xpos[g.id,2]),700)
            else:
                u,v = 813-x*387/123, 146-(.933*z-.36*y)*387/123
                target = buttons+[(1792,212),(54,262)]
                self.assertAlmostEqual(m.geom("stem0").size[1]*2000,23.1+1.3)
            np.testing.assert_allclose(np.column_stack((u,v)),target,atol=10)

    def test_bell(self):
        for name in family("piston"):
            p = MODELS[name]
            spec = mj.MjSpec.from_string(xml(name, fixed=True))
            ball = spec.worldbody.add_body(name="probe")
            ball.add_freejoint()
            ball.add_geom(name="ball", type=mj.mjtGeom.mjGEOM_SPHERE, size=[.005,0,0])
            m = spec.compile()
            d = mj.MjData(m)
            mj.mj_forward(m,d)
            # Recover the actual segment endpoints in world coordinates.
            ends = []
            for i in range(48):
                g = m.geom(f"rim{i}")
                offset = d.geom_xmat[g.id].reshape(3,3)[:,2]*g.size[1]
                ends.extend([d.geom_xpos[g.id]-offset, d.geom_xpos[g.id]+offset])
            lip = g.size[0]
            axis = 2 if name == "tuba" else 0
            widths = np.ptp(ends,axis=0) + 2*lip
            np.testing.assert_allclose(np.delete(widths,axis)*1000, p["bell_mm"], atol=1e-5)
            if name == "tuba":
                bottom = m.geom("bottom_bow")
                low = d.geom_xpos[bottom.id,2]-bottom.size[0]
                self.assertAlmostEqual((ends[0][2]+lip-low)*1000, p["height_mm"])
            else:
                self.assertLess(ends[0][0], d.site("button2").xpos[0])
            # The visible flare edge must pass through the rim centerline.
            mesh = m.mesh("bell")
            geom = np.flatnonzero((m.geom_type == mj.mjtGeom.mjGEOM_MESH) &
                                  (m.geom_dataid == mesh.id)).item()
            vertices = m.mesh_vert[mesh.vertadr[0]:mesh.vertadr[0]+mesh.vertnum[0]]
            world = vertices @ d.geom_xmat[geom].reshape(3,3).T + d.geom_xpos[geom]
            for point in ends:
                self.assertLess(np.linalg.norm(world-point,axis=1).min(), 2e-7)
            # Probe the lip from outside and then the hole at its center.
            d.qpos[-7:-4] = d.geom("rim0").xpos
            d.qpos[-7+axis] += (lip+.0049)*(1 if name=="tuba" else -1)
            mj.mj_forward(m,d)
            self.assertIn({"ball","rim0"}, touches(m,d))
            d.qpos[-7:-4] = np.mean(ends,axis=0)
            mj.mj_forward(m,d)
            self.assertEqual(d.ncon, 0)
