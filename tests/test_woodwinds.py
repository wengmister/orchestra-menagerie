"""Check every principal woodwind touch, passive spring and bell."""
import math
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.generator.woodwinds import BOCALS, FLUTES, NECKS, outline, plane, turned
from helpers import MODELS, advance, family, touches, xml


def sharpest(name):
    """Largest change of direction along the tube, in degrees."""
    points,_ = outline(name,MODELS[name])
    steps = np.diff([pt[:2] for pt in points],axis=0)
    steps /= np.linalg.norm(steps,axis=1)[:,None]
    return np.degrees(np.arccos(np.clip((steps[1:]*steps[:-1]).sum(1),-1,1))).max()


class Woodwinds(unittest.TestCase):
    def test_geometry(self):
        for name in family("woodwind"):
            with self.subTest(name=name):
                p = MODELS[name]
                points,_ = outline(name,p)
                length = sum(math.dist(a[:2],b[:2]) for a,b in zip(points,points[1:]))
                self.assertAlmostEqual(length,p["tube_mm"])
                self.assertAlmostEqual(2*points[-1][2],p["bell_mm"])
                # MuJoCo raycasts skip transparent contact proxies. The plain
                # build exposes the same collidable flare sectors to rays.
                m = mj.MjModel.from_xml_string(xml(name,fixed=True,decoration=False))
                full = mj.MjModel.from_xml_string(xml(name,fixed=True))
                def vertices(model, key):
                    index = model.geom(key).dataid[0]
                    self.assertEqual(model.geom(key).contype[0],2)
                    start = model.mesh_vertadr[index]
                    return model.mesh_vert[start:start+model.mesh_vertnum[index]]
                for index in range(m.nmesh):
                    key = m.mesh(index).name
                    if key.startswith("flare"):
                        np.testing.assert_allclose(vertices(m,key),vertices(full,key))
                d = mj.MjData(m)
                mj.mj_forward(m,d)
                self.assertEqual((m.nu,m.nv,m.neq),(0,7,0))
                self.assertAlmostEqual(sum(m.body_mass),p["mass_g"]*.001)
                for tag in ("thumb","grip","mouthpiece","bell","bore"):
                    self.assertTrue(np.isfinite(d.site(tag).xpos).all())
                # The central ray has a clear path through the collidable flare,
                # and hits a wall when sent radially from just inside the rim.
                bore = d.site("bore").xpos
                bell = d.site("bell").xpos
                start = .995*bell+.005*bore
                axis = (bore-bell)/np.linalg.norm(bore-bell)
                geom = np.zeros(1,np.int32)
                groups = np.array([1,1,0,1,0,0],np.uint8)
                def ray(direction):
                    return mj.mj_ray(m,d,start,direction,groups,True,-1,geom)
                depth = ray(axis)
                self.assertTrue(depth<0 or depth>.97*np.linalg.norm(start-bore))
                # Aim at the center of a sector, accounting for the chord.
                across = np.array(turned(plane(name,points[-1]),(0,0,1)))
                normal = np.cross(across,axis)
                theta = math.pi/12
                direction = math.sin(theta)*normal + math.cos(theta)*across
                self.assertAlmostEqual(ray(direction)/math.cos(theta),p["bell_mm"]*.0005,delta=.0015)
                # At the far edge of the hole measure clearance to the tangent
                # plane of the pad face. A reed register vent opens in reverse.
                for end in (0,1):
                    d.qpos[:] = m.jnt_range[:,end]
                    mj.mj_forward(m,d)
                    for i,opening in enumerate(p["key_lift_mm"]):
                        vent = i==6 and name not in FLUTES
                        hole = d.site(f"hole{i}").xpos
                        seat = d.site(f"seat{i}").xpos
                        if end!=vent:
                            np.testing.assert_allclose(seat,hole,atol=2e-10)
                        else:
                            normal = d.geom(f"pad{i}").xmat.reshape(3,3)[:,2]
                            edge = hole.copy()
                            edge[0 if vent else 1] += (1 if i==6 and not vent else -1)*m.geom(f"chimney{i}").size[0]
                            gap = abs(np.dot(normal,seat-edge)/normal[2])
                            self.assertAlmostEqual(gap,opening*.001,places=8)

    def test_folded_layout(self):
        # The neck leads back to the player and the bell opens in front.
        for name in NECKS:
            with self.subTest(name=name):
                self.assertLess(sharpest(name),15.01)
                m = mj.MjModel.from_xml_string(xml(name,fixed=True,decoration=False))
                d = mj.MjData(m)
                mj.mj_forward(m,d)
                mouth,bell = d.site("mouthpiece").xpos,d.site("bell").xpos
                self.assertLess(mouth[2],-.1)
                self.assertGreater(bell[2],.1)
                self.assertAlmostEqual(mouth[1],0)
                # The reed is on the lower side of the beak, toward the bell.
                beak = d.geom("binding0").xpos-mouth
                reed = d.geom("reed").xpos-mouth
                self.assertGreater((reed-beak*(reed@beak)/(beak@beak))[0],.003)
                # Hands reach the touches between the body, neck and bell.
                shell = [g for g in range(m.ngeom) if m.geom(g).name.startswith("flare")]
                for i in range(6):
                    touch = m.geom(f"cap{i}").id
                    self.assertGreater(min(mj.mj_geomDistance(m,d,touch,g,1.,None) for g in shell),.05)

    def test_bocals(self):
        for name in BOCALS:
            self.assertLess(sharpest(name),15.01)
        # The bocal of the cor anglais leads back to the player, with the flat
        # sides of the reed against the lips.
        m = mj.MjModel.from_xml_string(xml("cor_anglais",fixed=True))
        d = mj.MjData(m)
        mj.mj_forward(m,d)
        np.testing.assert_allclose(d.site("mouthpiece").xpos,(-.119,0,-.049),atol=1e-9)
        self.assertAlmostEqual(d.site("bell").xpos[2],0)
        for blade in ("reed","reed_top"):
            width = d.geom(blade).xmat.reshape(3,3)[:,1]
            self.assertAlmostEqual(abs(width[1]),1)

    def test_action(self):
        for name in family("woodwind"):
            with self.subTest(name=name):
                p = MODELS[name]
                m = mj.MjModel.from_xml_string(xml(name,fixed=True,decoration=False))
                m.opt.gravity[:] = 0
                d = mj.MjData(m)
                d.qpos[:] = .5*m.jnt_range[:,1]
                mj.mj_forward(m,d)
                # Static force by virtual work through each measured button.
                for i,force in enumerate(p["key_force_gf"]):
                    jac = np.zeros((3,m.nv))
                    mj.mj_jacSite(m,d,jac,None,m.site(f"button{i}").id)
                    lever = jac[2,i]*(1 if i==6 else -1)
                    self.assertGreater(lever,0)
                    self.assertAlmostEqual(-d.qfrc_passive[i]/lever,force*.00980665,places=7)
                    self.assertGreater(m.body(f"lever{i}").mass[0],0)
                # Simultaneously release the keys in zero gravity. No finger,
                # feedback or active torque assists the return.
                d.qpos[:] = m.jnt_range[:,1]
                advance(m,d,.12)
                self.assertLess(max(abs(d.qpos/m.jnt_range[:,1])),.015)
                self.assertFalse(d.warning.number.any())

    def test_contact(self):
        for name in family("woodwind"):
            with self.subTest(name=name):
                spec = mj.MjSpec.from_string(xml(name,fixed=True,decoration=False))
                m = spec.compile()
                d = mj.MjData(m)
                d.qpos[:] = .5*m.jnt_range[:,1]
                mj.mj_forward(m,d)
                pairs = set()
                for i in range(7):
                    # Opposed guided spherical fingertips. Press along the
                    # stock normal with enough load to engage the bottom stops.
                    axis = np.array([0.,0.,1. if i==6 else -1.])
                    pos = d.site(f"button{i}").xpos-.010*axis
                    tip = spec.worldbody.add_body(name=f"tip{i}",pos=pos)
                    tip.add_joint(name=f"press{i}",type=mj.mjtJoint.mjJNT_SLIDE,
                                  axis=axis,damping=1.5)
                    tip.add_geom(name=f"ball{i}",type=mj.mjtGeom.mjGEOM_SPHERE,
                                 size=[.004,0,0],mass=.012)
                    pairs.add(frozenset((f"ball{i}",f"cap{i}")))
                m = spec.compile()
                m.opt.gravity[:] = 0
                d = mj.MjData(m)
                d.qfrc_applied[7:] = 3*.00980665*np.array(MODELS[name]["key_force_gf"])
                advance(m,d,.2)
                self.assertEqual(touches(m,d),pairs)
                np.testing.assert_allclose(d.qpos[:7],m.jnt_range[:7,1],rtol=.02)
                d.qfrc_applied[7:] = -.2
                advance(m,d,.15)
                self.assertEqual(d.ncon,0)
                self.assertLess(max(abs(d.qpos[:7]/m.jnt_range[:7,1])),.015)
                self.assertFalse(d.warning.number.any())
