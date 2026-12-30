"""Physical impulse, persistence and clock checks for the five percussion streams."""
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.audio import DamperContact, FS, ImpactContact
from orchestra_menagerie.audio.percussion import PERCUSSION, ImpactStream, bar_modes
from helpers import MODELS, fixed


def mallet(name, site):
    """A 25 g ball above a strike station, moving down without gravity."""
    spec = fixed(name)
    spec.option.gravity = [0., 0., 0.]
    rest = spec.compile()
    d = mj.MjData(rest)
    mj.mj_forward(rest, d)
    tip = spec.worldbody.add_body(name="tip", pos=d.site(site).xpos+[0., 0., .0103])
    tip.add_joint(name="drive", type=mj.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1])
    tip.add_geom(type=mj.mjtGeom.mjGEOM_SPHERE, size=[.01, 0, 0], mass=.025)
    return spec.compile()


def strike(bar, speed):
    """Midstep times and impulses of one collision with a glockenspiel bar."""
    m = mallet("glockenspiel", f"strike{bar}")
    d = mj.MjData(m)
    v = d.joint("drive").qvel
    v[0] = speed
    trace = [speed]
    for _ in range(round(.003/m.opt.timestep)):
        mj.mj_step(m, d)
        trace.append(v[0])
    impulse = -.025*np.diff(trace)
    active = np.flatnonzero(impulse)
    return (active+.5)*m.opt.timestep, impulse[active]


def ring(bar, times, impulses, samples):
    """Direct sum of the bar's modes for each impulse, sampled at n/FS."""
    t = np.arange(samples)/FS
    y = np.zeros(samples)
    for hz, loss, gain in bar_modes(MODELS["glockenspiel"]["midi_min"]+bar):
        w = np.sqrt((2*np.pi*hz)**2-loss**2)
        for start, impulse in zip(times, impulses, strict=True):
            age = t[t > start]-start
            y[t > start] += impulse*gain*np.exp(-loss*age)*(np.cos(w*age)-loss/w*np.sin(w*age))
    return y


class Percussion(unittest.TestCase):
    def test_clock(self):
        # Two impulses inside one sample, then another on an exact boundary.
        def render(name, split):
            stream = ImpactStream(name, seed=2, radiation="listening")
            result = []
            start = 0.
            for end in split:
                events = [ImpactContact(.021, offset=(t-start)/FS)
                          for t in (.125, .25, 11., 31.5) if start <= t < end]
                wire = end/1024 if name == "snare_drum" else None
                result.append(stream.step(dt=(end-start)/FS, impact_contacts=events,
                                          damper_contacts=[DamperContact(end/1024)],
                                          wire_velocity=wire))
                start = end
            return np.concatenate(result)

        for name in PERCUSSION:
            with self.subTest(name=name):
                x = render(name, [1024])
                y = render(name, [.25, .75, 1.5, 11., 31.75, 83., 1024])
                self.assertEqual(len(y), 1024)
                np.testing.assert_allclose(x, y, atol=1e-10)

    def test_bar_force(self):
        # Deliver every 160 kHz mallet impulse with its measured time. The
        # step clock returns t=1/FS .. n/FS, the batch clock starts at t=0.
        for bar in range(0, 32, 5):
            with self.subTest(bar=bar):
                stream = ImpactStream("glockenspiel")
                time, pulse = strike(bar, 2.52)
                events = [ImpactContact(j, bar, t) for t, j in zip(time, pulse, strict=True)]
                y = np.r_[stream.step(dt=.003, impact_contacts=events), stream.step(dt=.247)]
                expected = ring(bar, time, pulse, len(y)+1)[1:]
                np.testing.assert_allclose(y, expected, rtol=0., atol=1e-10)
                self.assertFalse(y[:int(time[0]*FS)].any())

    def test_bars(self):
        def play(bars, dampers):
            stream = ImpactStream("glockenspiel")
            start = stream.step(dt=.02, impact_contacts=[ImpactContact(.025, i) for i in bars])
            end = stream.step(dt=.2, damper_contacts=[DamperContact(3., i) for i in dampers])
            return np.r_[start, end]

        pair = play([0, 31], [0])
        np.testing.assert_allclose(pair, play([0], [0])+play([31], []), atol=1e-11)
        np.testing.assert_allclose(play([1, 1], []), 2*play([1], []), atol=1e-11)
        self.assertGreater(np.std(pair[-2000:]), 20*np.std(play([0, 31], [0, 31])[-2000:]))

    def test_wire_motion(self):
        # The head and real wire joint are separate excitations. Replay the
        # same supported rig with and without the measured wire velocity.
        m = mallet("snare_drum", "strike")
        d = mj.MjData(m)
        v = d.joint("drive").qvel
        v[0] = 1.
        dt = m.opt.timestep
        head, both = ImpactStream("snare_drum"), ImpactStream("snare_drum")
        a, b = [], []
        for _ in range(round(.008/dt)):
            before = v[0]
            mj.mj_step(m, d)
            j = m.body("tip").mass[0]*(before-v[0])
            event = [ImpactContact(j, offset=dt*.5)] if j else []
            wire = d.joint("wires").qvel[0]
            a.append(head.step(dt=dt, impact_contacts=event))
            b.append(both.step(dt=dt, impact_contacts=event, wire_velocity=wire))
        x, y = np.concatenate(a), np.concatenate(b)
        self.assertGreater(np.std(x), 1e-5)
        self.assertGreater(np.std(x-y), 1e-5)
        self.assertFalse(ImpactStream("snare_drum").step(dt=.02, wire_velocity=0.).any())

    def test_damping(self):
        for name in PERCUSSION:
            with self.subTest(name=name):
                stream = ImpactStream(name)
                self.assertFalse(stream.step(dt=.01).any())
                y = stream.step(dt=.015, impact_contacts=[ImpactContact(.024)])
                tail = stream.step(dt=.24)
                self.assertGreater(np.std(y), 1e-5)
                self.assertGreater(np.std(tail), 1e-5)
                stream.reset()
                stream.step(dt=.01)
                np.testing.assert_array_equal(y, stream.step(dt=.015, impact_contacts=[ImpactContact(.024)]))
                damper = [DamperContact(3.)]
                held = stream.step(dt=.24, damper_contacts=damper)
                self.assertLess(np.std(held[-2400:]), .01*np.std(tail[-2400:]))
                self.assertLess(np.std(stream.step(dt=.05)), .01*np.std(tail[-2400:]))

    def test_invalid(self):
        stream = ImpactStream("glockenspiel")
        good = ImpactContact(.02, 2)
        for bad in (ImpactContact(-.1), ImpactContact(float("nan")), ImpactContact(.1, 32),
                    ImpactContact(.1, False), ImpactContact(.1, offset=.2), ImpactContact(.2, 3.1)):
            with self.assertRaises(ValueError):
                stream.step(dt=.01, impact_contacts=[good, bad])
        with self.assertRaises(ValueError):
            stream.step(dt=.01, damper_contacts=[DamperContact(-1.)])
        with self.assertRaises(ValueError):
            stream.step(dt=.01, wire_velocity=.1)
        self.assertFalse(stream.step(dt=.01).any())
