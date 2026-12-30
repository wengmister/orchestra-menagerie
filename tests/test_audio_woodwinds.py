"""Woodwind streams driven only by joint motion and breath."""
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.audio import FS
from orchestra_menagerie.audio.woodwinds import CHART, WIND, WindStream
from helpers import fixed, peak, periodicity


def pitch(note):
    return 440*2**((note-69)/12)


class Woodwinds(unittest.TestCase):
    def test_vents(self):
        for name, (kind, *_) in WIND.items():
            with self.subTest(name=name):
                voice = WindStream(name)
                np.testing.assert_array_equal(voice.key_limits, fixed(name).compile().jnt_range[:, 1])
                closed = voice.key_limits.copy()
                if kind:
                    closed[6] = 0.  # Thumb released means register sealed.

                def length(keys):
                    self.assertFalse(voice.step(dt=1/FS, keys=keys).any())
                    return voice.last_length[-1]

                full = length(closed)
                self.assertAlmostEqual(343/(4 if kind == 1 else 2)/full, pitch(CHART[name][6]))
                for i in range(6 if kind else 7):
                    q = closed.copy()
                    q[i] /= 2
                    half = length(q)
                    self.assertLess(half, full)
                    q[i] = 0.
                    self.assertLess(length(q), half)
                # A proximal leak bypasses more of the tube than a distal one.
                self.assertLess(length(closed*[0,1,1,1,1,1,1]),
                                length(closed*[1,1,1,1,1,0,1]))

    def test_fingerings(self):
        # Hear each plain fingering, then check that a leaking pad stays out of tune.
        for name, (kind, _, _, scale, _) in WIND.items():
            def play(keys):
                voice = WindStream(name)
                y = voice.step(dt=.02, pressure=scale*(.63 if kind else 1.15), keys=keys)
                y = voice.step(dt=1.3, pressure=scale*(.63 if kind else 1.15), keys=keys)
                return y[-FS:]

            limits = WindStream(name).key_limits
            for closed, note in enumerate(CHART[name]):
                with self.subTest(name=name, closed=closed):
                    keys = np.r_[limits[:closed], np.zeros(6-closed), limits[6]*(kind == 0)]
                    y = play(keys)
                    ratios = np.arange(1, 6)
                    fundamental = min((peak(y)/k for k in ratios), key=lambda f: abs(f/pitch(note)-1))
                    self.assertLess(abs(1200*np.log2(fundamental/pitch(note))), 12.)
                    self.assertGreater(periodicity(y, fundamental), .85)
            keys = np.r_[limits[:2], .93*limits[2], np.zeros(3), limits[6]*(kind == 0)]
            voice = WindStream(name)
            voice.step(dt=.01, keys=keys)
            hz = 343/(4 if kind == 1 else 2)/voice.last_length[-1]
            self.assertTrue(1.005*pitch(CHART[name][3]) < hz < .995*pitch(CHART[name][2]))
            if not kind:
                # Lifting the thumb raises the first-finger note by a semitone.
                voice.step(dt=.01, keys=np.r_[limits[0], np.zeros(6)])
                self.assertAlmostEqual(343/2/voice.last_length[-1], pitch(CHART[name][1]+1), delta=.5)

    def test_return(self):
        # Feed raw spring motion through the nominal stop. A brief negative
        # hinge displacement should give the same opening as a released cap.
        spec = fixed("oboe")
        spec.option.gravity = [0., 0., 0.]
        m = spec.compile()
        d = mj.MjData(m)
        d.qpos[:] = m.jnt_range[:, 1]
        raw, bounded = WindStream("oboe"), WindStream("oboe")
        a, b = [], []
        for _ in range(round(.02/m.opt.timestep)):
            mj.mj_step(m, d)
            a.append(raw.step(dt=m.opt.timestep, pressure=5400., keys=d.qpos))
            b.append(bounded.step(dt=m.opt.timestep, pressure=5400.,
                                  keys=np.clip(d.qpos, 0., bounded.key_limits)))
        np.testing.assert_array_equal(np.concatenate(a), np.concatenate(b))
        self.assertAlmostEqual(343/2/raw.last_length[-1], pitch(CHART["oboe"][0]), delta=.5)

    def test_breath_and_register(self):
        for name, (kind, _, _, scale, _) in WIND.items():
            with self.subTest(name=name):
                voice = WindStream(name)
                keys = voice.key_limits*[1, 1, 1, 0, 0, 0, int(kind == 0)]
                pressure = scale*(.63 if kind else 1.15)
                voice.step(dt=.01, keys=keys)
                voice.step(dt=.02, pressure=pressure, keys=keys)
                y = voice.step(dt=.78, pressure=pressure, keys=keys)
                length = voice.last_length[-1]
                hz = 343/(4 if kind == 1 else 2)/length
                self.assertGreater(y[-12000:].std(), .05)
                self.assertGreater(periodicity(y[-12000:], hz), .85)
                if kind:
                    # Reduce the first impedance peak without retuning
                    # the air column. Cylinders then favor the third harmonic.
                    keys[6] = voice.key_limits[6]
                    voice.step(dt=.012, pressure=pressure, keys=keys)
                    voice.step(dt=.65, pressure=pressure, keys=keys)
                    self.assertEqual(length, voice.last_length[-1])
                    ratio = peak(voice.last_pressure[-12000:])/hz
                    self.assertAlmostEqual(ratio, 3 if kind == 1 else 2, delta=.05)
                voice.step(dt=.002, keys=keys)
                tail = voice.step(dt=.7, keys=keys)
                self.assertGreater(tail[:500].std(), 1e-6)
                self.assertLess(tail[-2000:].std(), .01*y[-12000:].std())

    def test_extremes(self):
        for name, (kind, _, _, scale, _) in WIND.items():
            with self.subTest(name=name):
                voice = WindStream(name)
                for end, lag in ((.0, 1/FS), (1., .08), (.0, None)):
                    keys = end*voice.key_limits
                    # Blow through a one-sample jump in the tube and register,
                    # then hold the maximum pressure. A reed can choke.
                    voice.step(dt=1/FS, pressure=.63*scale, keys=keys,
                               jet_time=None if kind else lag)
                    for duration in (1/FS, .14):
                        y = voice.step(dt=duration, pressure=2*scale, keys=keys,
                                       jet_time=None if kind else lag)
                        self.assertLess(np.max(abs(y)), 20.)
                        self.assertLess(np.max(abs(voice.last_pressure)), 20.)

    def test_replay_and_rejection(self):
        voice = WindStream("piccolo", seed=37)
        keys = .5*voice.key_limits
        burst = dict(keys=keys, pressure=880., jet_time=.00024)
        self.assertFalse(voice.step(dt=.25/FS, **burst).size)
        for bad in (dict(keys=[0]*6), dict(keys=voice.key_limits*1.6),
                    dict(keys=[0]*6+[np.nan]), dict(pressure=1601.),
                    dict(pressure=np.nan), dict(jet_time=0.), dict(jet_time=.1)):
            with self.assertRaises(ValueError):
                voice.step(dt=.01, **bad)
        split = np.concatenate([voice.step(dt=n/FS, **burst) for n in (73.75, 519, 9000)])
        voice.reset()
        voice.step(dt=.25/FS, **burst)
        np.testing.assert_array_equal(split, voice.step(dt=9592.75/FS, **burst))
        voice.reset()
        voice.step(dt=.25/FS, **burst)
        self.assertFalse(np.array_equal(split, voice.step(dt=9592.75/FS, pressure=880., keys=keys)))
        with self.assertRaises(ValueError):
            WindStream("bassoon").step(dt=.01, jet_time=.003)
