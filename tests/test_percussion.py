"""Mechanical checks for the reduced percussion models. No audio or mallet controller."""
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import mujoco as mj
import numpy as np

from helpers import MODELS, family, touches, xml


def strikes(p):
    if "bar_mm" in p:
        for i, midi in enumerate(range(p["midi_min"], p["midi_max"]+1)):
            yield f"strike{i}", f"bar{i}", p["pitch_hz"]*2**((midi-69)/12)
    else:
        yield "strike", "head", p["pitch_hz"]


def released(m, speeds, duration):
    """Return free trajectories from a simultaneous velocity impulse at equilibrium."""
    d = mj.MjData(m)
    for joint, speed in speeds.items():
        d.joint(joint).qvel[0] = speed
    trace = np.empty((math.ceil(duration/m.opt.timestep), m.nq))
    for row in trace:
        mj.mj_step(m, d)
        row[:] = d.qpos
    if d.warning.number.any() or not np.all(np.isfinite(trace)):
        raise ArithmeticError("Invalid passive motion")
    return trace


def frequency(series, dt):
    i = np.flatnonzero((series[:-1] < 0) & (series[1:] >= 0))
    if len(i) < 5:
        raise AssertionError("Insufficient complete cycles")
    crossing = i - series[i]/(series[i+1]-series[i])
    return 1/(dt*np.mean(np.diff(crossing)))


class Percussion(unittest.TestCase):
    def test_geometry(self):
        diameters = {"timpani": 26, "snare_drum": 14, "bass_drum": 32, "cymbal": 18}
        keys = set(family("percussion"))
        self.assertTrue(keys.issuperset(set(diameters) | {"glockenspiel"}))
        for name in keys:
            p = MODELS[name]
            with self.subTest(model=name):
                decorated, m = (mj.MjModel.from_xml_string(xml(name, fixed=True, decoration=v))
                                for v in (True, False))
                self.assertAlmostEqual(m.body_mass.sum(), .001*p["mass_g"])
                np.testing.assert_allclose(m.body_mass, decorated.body_mass)
                np.testing.assert_allclose(m.body_inertia, decorated.body_inertia)
                self.assertTrue(np.all(m.body_mass[1:] > 0))
                self.assertEqual(m.nu, 0)
                d = mj.MjData(m)
                mj.mj_forward(m, d)
                # Only the snare wires rest on something.
                resting = {frozenset(("coupler", "resonant"))} if "wire_g" in p else set()
                self.assertLessEqual(touches(m, d), resting)
                for site, joint, hz in strikes(p):
                    self.assertEqual(m.site(site).bodyid[0], m.joint(joint).bodyid[0])
                    self.assertEqual(m.geom(joint).bodyid[0], m.site(site).bodyid[0])
                    self.assertAlmostEqual(d.site(site).xpos[2], 0)
                    self.assertEqual(m.geom(joint).contype[0], 2)
                if name in diameters:
                    r = diameters[name]*.0127
                    self.assertAlmostEqual(.0005*p["span_mm"], r)
                    if name == "cymbal":
                        self.assertAlmostEqual(d.site("strike").xpos[0], .82*r)
                    else:
                        self.assertAlmostEqual(m.geom("head").size[0], r)
                        if name == "timpani":
                            self.assertAlmostEqual(d.site("strike").xpos[1], .1-r)
                            self.assertAlmostEqual(d.geom("wheel0").xpos[2]-.035, -.85)
                        else:
                            self.assertAlmostEqual(d.site("bottom").xpos[2], -.001*p["depth_mm"])
                if name == "glockenspiel":
                    self.assertEqual(m.nv, 32)
                    bounds = []
                    for i in range(32):
                        pos, size = d.geom(f"bar{i}").xpos, m.geom(f"bar{i}").size
                        np.testing.assert_allclose(size[[0, 2]], [.0155, .0039])
                        self.assertTrue(np.all(abs(pos[:2])+size[:2] < [.389, .237]))
                        for other_pos, other_size in bounds:
                            self.assertTrue(np.any(abs(pos[:2]-other_pos[:2]) > size[:2]+other_size[:2]))
                        bounds.append((pos, size))

    def test_modes(self):
        for name in family("percussion"):
            p = MODELS[name]
            # The published frequencies are those of the heads without the wires.
            m = mj.MjModel.from_xml_string(xml(name, fixed=True, **({"strainer": "off"} if "wire_g" in p else {})))
            m.opt.gravity[:] = 0
            modes = list(strikes(p))
            # In-phase head motion gives zero volume change and no coupling force.
            speeds = {joint: .01 for _,joint,_ in modes}
            if "upper_hz" in p:
                speeds["resonant"] = .01
            trace = released(m, speeds, 8/modes[0][2])
            for _, joint, hz in modes:
                with self.subTest(model=name, strike=joint):
                    y = trace[:, m.joint(joint).qposadr[0]]
                    self.assertAlmostEqual(frequency(y, m.opt.timestep)/hz, 1, delta=.003)
                    self.assertLess(np.max(abs(y[len(y)//2:])), np.max(abs(y[:len(y)//2])))
            if "upper_hz" in p:
                # Mass-balanced impulses isolate the out-of-phase mode.
                ratio = m.body("head").mass[0]/m.body("resonant").mass[0]
                y = released(m, {"head": .01, "resonant": -.01*ratio}, 8/p["upper_hz"])
                with self.subTest(model=name, mode="opposed"):
                    self.assertAlmostEqual(frequency(y[:, 0], m.opt.timestep)/p["upper_hz"],
                                           1, delta=.003)
                    np.testing.assert_allclose(y[:, 1], -ratio*y[:, 0], atol=2e-9)

    def test_strainer(self):
        """The wires rest on the lower head, follow soft strokes and stay silent once released."""
        p = MODELS["snare_drum"]

        def stroke(speed, strainer="on", release=False):
            spec = mj.MjSpec.from_string(xml("snare_drum", fixed=True, strainer=strainer))
            stick = spec.worldbody.add_body(name="stick", pos=[0, 0, .0103], gravcomp=1)
            stick.add_joint(name="drive", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1])
            stick.add_geom(type=mj.mjtGeom.mjGEOM_SPHERE, size=[.010, 0, 0], mass=.1)
            m = spec.compile()
            d = mj.MjData(m)
            if release:
                m.qpos_spring[m.joint("wires").qposadr[0]] = .001*p["wire_gap_mm"]
                m.qpos_spring[m.joint("resonant").qposadr[0]] = 0
            d.joint("drive").qpos[0] = -.05
            mj.mj_step(m, d, nstep=round(.15/m.opt.timestep))
            rest = [wrench(m, d), abs(d.joint("wires").qvel[0])]
            d.joint("drive").qpos[0], d.joint("drive").qvel[0] = 0, speed
            speeds, loads = [], []
            for _ in range(round(.12/m.opt.timestep)):
                mj.mj_step(m, d)
                speeds.append(d.joint("wires").qvel[0])
                loads.append(wrench(m, d))
            self.assertFalse(d.warning.number.any())
            return rest, np.reshape(speeds, (-1, 800)).std(1), np.array(loads)  # 5 ms blocks

        def wrench(m, d):
            force, total = np.zeros(6), 0.
            for k, contact in enumerate(d.contact):
                if m.geom("coupler").id in contact.geom:
                    mj.mj_contactForce(m, d, k, force)
                    total += force[0]
            return total

        # Momentum of 0.01 and 0.1 N s, from the softest to the hardest strokes of a march.
        (load, drift), soft, _ = stroke(.05)
        self.assertAlmostEqual(load, p["wire_load_N"], delta=.05)
        self.assertLess(drift, .001)
        self.assertGreater(soft.max(), .01)
        _, loud, loads = stroke(.5)
        self.assertGreater(loud.max(), .1)
        self.assertTrue((loads[:8000] == 0).any())  # Hard strokes throw the wires off the head.
        for wires in (soft, loud):
            self.assertGreater(np.flatnonzero(wires > .1*wires.max())[-1], 12)  # 60 ms
        for off in (dict(strainer="off"), dict(release=True)):
            _, wires, loads = stroke(3., **off)
            self.assertFalse(loads.any())
            self.assertLess(wires.max(), .001)

    def test_strainer_option(self):
        for name, strainer in (("bass_drum", "off"), ("snare_drum", "half")):
            with self.assertRaises(ValueError):
                xml(name, strainer=strainer)
        with TemporaryDirectory() as scratch:
            command = [sys.executable, "-m", "orchestra_menagerie.generator", "--strainer", "off"]
            run = lambda *more: subprocess.run([*command, *more], capture_output=True, text=True).returncode
            self.assertEqual(run("--model", "snare_drum", "--out", scratch), 0)
            self.assertEqual((Path(scratch)/"snare_drum.xml").read_text(encoding="utf8"),
                             xml("snare_drum", strainer="off"))
            for bad in (("--model", "snare_drum"), ("--out", scratch), ("--model", "timpani", "--out", scratch)):
                self.assertNotEqual(run(*bad), 0)

    def test_impact(self):
        for name in family("percussion"):
            p = MODELS[name]
            scene = xml(name, fixed=True)
            resting = mj.MjModel.from_xml_string(scene)
            sites = mj.MjData(resting)
            mj.mj_forward(resting, sites)
            for site, joint, hz in strikes(p):
                with self.subTest(model=name, site=site):
                    spec = mj.MjSpec.from_string(scene)
                    pos = sites.site(site).xpos+[0, 0, .0103]
                    probe = spec.worldbody.add_body(name="probe", pos=pos)
                    probe.add_joint(name="drive", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1])
                    probe.add_geom(name="tip", type=mj.mjtGeom.mjGEOM_SPHERE,
                                   size=[.010, 0, 0], mass=.025)
                    m = spec.compile()
                    m.opt.gravity[:] = 0
                    d = mj.MjData(m)
                    d.joint("drive").qvel[0] = 1
                    contacts = set()
                    peak = np.zeros(m.nq)
                    for _ in range(math.ceil((.003 if hz > 500 else .016)/m.opt.timestep)):
                        mj.mj_step(m, d)
                        contacts.update(touches(m, d))
                        np.maximum(peak, np.abs(d.qpos), out=peak)
                    self.assertFalse(d.warning.number.any())
                    self.assertIn(frozenset(("tip", joint)), contacts)
                    self.assertLess(d.joint("drive").qvel[0], 0)
                    index = m.joint(joint).qposadr[0]
                    self.assertGreater(peak[index], 1e-6)
                    if "bar_mm" in p:
                        self.assertEqual(np.count_nonzero(peak[:-1]), 1)
                    if "upper_hz" in p:
                        self.assertGreater(peak[m.joint("resonant").qposadr[0]], 1e-5)
                    if "wire_g" in p:
                        self.assertIn(frozenset(("coupler", "resonant")), contacts)
                        self.assertGreater(peak[m.joint("wires").qposadr[0]], 1e-5)
