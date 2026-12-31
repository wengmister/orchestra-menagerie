"""Persistent lip, bore and flight tests. No player, reference audio or score."""
import unittest

import mujoco as mj
import numpy as np

from scipy.signal import lfilter, sosfilt

from orchestra_menagerie.audio import AcousticInstrument, FS
from orchestra_menagerie.audio.brass import BETA, BORES, BRASS, C, RHO, STAGES, tube_ratio
from orchestra_menagerie.audio.listening import response
from helpers import MODELS, fixed, peak


def highpass(x, hz):
    g = np.tan(np.pi*hz/FS)
    return lfilter([1/(1+g), -1/(1+g)], [1., (g-1)/(1+g)], x)


def propagate(name, voice, pressure, flow, stretch):
    """Plain NumPy version of the tube: wall loss, steepening, flight, wall loss."""
    share, _ = BORES[name]
    length = C/(2*BRASS[name][0])
    path = length*(share+(share if name == "french_horn" else 1.)*(stretch-1.))
    rate = BETA*FS*path/(RHO*C**3*STAGES)
    wave = lfilter(voice._kernel[0], [1.], highpass(.5*(pressure+voice._z*flow), 10.))
    for _ in range(STAGES):
        ahead = np.r_[wave[1:], 0.]
        behind = np.r_[0., wave[:-1]]
        wave = wave+.5*rate*(np.maximum(ahead, 0.)**2-np.minimum(behind, 0.)**2-wave*abs(wave))
    i = np.arange(len(wave))
    wave = np.interp(i-FS*length*stretch/C, i, wave, left=0.)
    return highpass(lfilter(voice._kernel[0], [1.], wave), BRASS[name][1])


class Brass(unittest.TestCase):
    def test_pistons(self):
        # Actual three- and four-piston qpos from passive spring compression
        # and recoil. Removing pressure must silence the same motion.
        for name, lip, pressure in (("trumpet", 308., 3700.), ("tuba", 103., 4100.)):
            spec = fixed(name)
            spec.option.gravity = [0., 0., 0.]
            model = spec.compile()
            data = mj.MjData(model)
            p = MODELS[name]
            voice = AcousticInstrument(name)
            muted = AcousticInstrument(name)
            voice.step(dt=.02, pressure=pressure, lip_hz=lip)
            voice.step(dt=.48, pressure=pressure)
            dry = voice.last_pressure.copy()
            self.assertGreater(dry.std(), 100.)
            # First valve lowers the second resonance and all higher modes.
            force = model.joint("valve0").stiffness[0]*.001*(p["preload_mm"]+p["travel_mm"])
            for index in range(p["valves"]):
                load = data.joint(f"valve{index}").qfrc_applied
                for pressed in (True, False):
                    load[0] = 1.5*force if pressed else 0.
                    positions = []
                    for _ in range(round(.08/(model.opt.timestep*8))):
                        mj.mj_step(model, data, nstep=8)
                        positions.append(data.qpos[index])
                        inputs = dict(dt=8*model.opt.timestep, pistons=data.qpos[:p["valves"]])
                        self.assertFalse(muted.step(**inputs).any())
                        y = voice.step(pressure=pressure, **inputs)
                        self.assertTrue(np.isfinite(y).all())
                    travel = .001*p["travel_mm"]
                    self.assertAlmostEqual(positions[-1]/travel, float(pressed), delta=.025)
                    self.assertTrue(any(.1 < x/travel < .9 for x in positions))
                    if index == 0 and pressed:
                        voice.step(dt=.035, pressure=pressure, lip_hz=lip*.89)
                        voice.step(dt=.55, pressure=pressure)
                        ratio = peak(voice.last_pressure[-12000:])/peak(dry[-12000:])
                        self.assertAlmostEqual(ratio, 2**(-2/12), delta=.035)

    def test_propagation(self):
        # Move every mechanism during a breath and compare the native tube with
        # the plain version, driven by the same mouthpiece pressure and flow.
        for name, lip in (("trumpet", 308.), ("tuba", 103.), ("trombone", 205.),
                          ("bass_trombone", 103.), ("french_horn", 192.)):
            with self.subTest(name=name):
                p = MODELS[name]
                piston = p["family"] == "piston"
                limit = p["travel_mm"]*.001 if piston else np.pi/2
                count = p["valves"] if piston else len(p["rotors_mm"])
                voice = AcousticInstrument(name)
                previous = np.zeros(1+count)
                rows, blocks = [], []
                for n, mouth, move in ((960, 3900., 0.), (8761, 3900., 0.), (717, 3640., .55),
                                       (2500, 3640., 1.), (715, 0., .8), (5500, 0., .8)):
                    end = np.r_[.27*move*(p["family"] == "slide"), move*np.linspace(1., .3, count)]
                    inputs = {"pistons" if piston else "rotors": end[1:]*limit}
                    if p["family"] == "slide":
                        inputs["slide"] = end[0]
                    blocks.append(voice.step(dt=n/FS, pressure=mouth, lip_hz=lip*(1-.08*move), **inputs))
                    q = previous+(end-previous)*(np.arange(1, n+1)/n)[:, None]
                    rows.append(np.column_stack((voice.last_pressure, voice.last_flow,
                                                 tube_ratio(name, q[:, 0], q[:, 1:].T))))
                    previous = end
                expected = propagate(name, voice, *np.concatenate(rows).T)
                np.testing.assert_allclose(np.concatenate(blocks), expected, atol=1e-6)

    def test_clock_and_release(self):
        for name, lip in (("trumpet", 308.), ("tuba", 103.)):
            instrument = AcousticInstrument(name)
            def play(a, sizes):
                attack = a.step(dt=.5/FS, pressure=3300., lip_hz=lip)
                self.assertEqual(attack.size, 0)
                breath = [a.step(dt=n/FS, pressure=3300.) for n in sizes]
                off = a.step(dt=.01)
                tail = a.step(dt=.8)
                self.assertGreater(tail[:2000].std(), 1.)
                self.assertLess(tail[-2000:].std(), .01*tail[:2000].std())
                return np.concatenate([*breath, off, tail])
            x = play(instrument, [63.25, .25, 37, 4201, 24500])
            self.assertEqual(len(x), 28802+38880)
            self.assertFalse(x[:int(FS/(2*BRASS[name][0]))].any())
            instrument.reset()
            np.testing.assert_array_equal(x, play(instrument, [28801.5]))
            b = AcousticInstrument(name, radiation="listening")
            np.testing.assert_allclose(sosfilt(response(name), x), play(b, [203., 28598.5]), atol=1e-9)

    def test_extreme_stiffness(self):
        # Repeated abrupt lip stiffness changes can pump the mechanical
        # oscillator. A stop bounds its displacement even on this bad input.
        for name in BRASS:
            a = AcousticInstrument(name)
            limit = .001*MODELS[name]["mouth_inner_mm"]
            for i in range(50):
                y = a.step(dt=.002, pressure=15000., lip_hz=12. if i%2 else 1500.)
                self.assertTrue(np.isfinite(y).all())
                self.assertLessEqual(np.max(abs(a.last_opening)), limit)

    def test_rejected_frame(self):
        a, b = AcousticInstrument("trumpet"), AcousticInstrument("trumpet")
        for ins in (a, b):
            ins.step(dt=.009, pressure=3600., lip_hz=309.)
        for bad in (dict(dt=-.1), dict(dt=np.nan), dict(pressure=-10.), dict(lip_hz=0.),
                    dict(pistons=[.1,0,0]), dict(rotors=[0.]), dict(slide=.1),
                    dict(pistons=[0.,0.,np.inf]), dict(pistons=[.01])):
            with self.assertRaises(ValueError):
                a.step(**(dict(dt=.001)|bad))
        inputs = dict(dt=.04, pressure=3430., pistons=(.012, 0., .0015))
        np.testing.assert_array_equal(a.step(**inputs), b.step(**inputs))
        a.reset()
        with self.assertRaises(ValueError):
            a.step(pressure=2000., dt=.005)
        self.assertFalse(a.step(dt=.12).any())
