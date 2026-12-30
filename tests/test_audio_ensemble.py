"""Check numerical equivalence and stream isolation without timing assertions."""
import math
import unittest
import weakref

import numpy as np
from scipy.signal import lfilter, sosfilt

from orchestra_menagerie.audio import AcousticInstrument, Ensemble, FS, instruments
from orchestra_menagerie.audio.engine import Array, solver
from orchestra_menagerie.audio.frames import Sections, Soundboard
from orchestra_menagerie.audio.gestures import gestures, voice
from orchestra_menagerie.audio.listening import response


class Ensembles(unittest.TestCase):
    def test_buffer_lifetime(self):
        matrix = np.zeros((4, 5), np.float64)
        for invalid in (matrix.T, matrix[0], matrix.astype(np.float32), []):
            with self.assertRaises(TypeError):
                Array.from_param(invalid)
        ref = weakref.ref(matrix)
        ptr = Array.from_param(matrix)
        self.assertEqual(ptr.value, matrix.ctypes.data)
        del matrix
        self.assertIsNotNone(ref())
        self.assertIsNone(ptr._objects)
        del ptr
        self.assertIsNone(ref())

    def test_rosin(self):
        # The fast friction search must equal a direct evaluation exactly.
        rng = np.random.default_rng(13)
        u = np.geomspace(1e-13, 12., 1024)
        load = u*rng.uniform(.01, .95, len(u))
        # Include loads placing a midpoint close to a change of branch.
        point = u[::2]*.75
        load[::2] = (u[::2]-point)/(.35+.45*np.exp(-10*point)+.4*np.exp(-100*point))*(1.+1e-11)
        out = np.empty((len(u), 1))
        solver().friction_run(len(u), np.column_stack((u, load)), out)
        expected = []
        for speed, force in zip(u.tolist(), load.tolist()):
            if speed <= 1.2*force:
                expected.append(speed)
                continue
            lo, hi = 0., speed
            for _ in range(19):
                x = .5*(lo+hi)
                if x+force*(.35+.45*math.exp(-10*x)+.4*math.exp(-100*x))>speed:
                    hi = x
                else:
                    lo = x
            expected.append(speed-.5*(lo+hi))
        np.testing.assert_array_equal(out[:, 0], expected)

    def test_filters(self):
        x = np.random.default_rng(17).normal(size=5149)
        sos = response("tuba")
        board = Soundboard([(135., 5., .6), (455., 7., .3)], .12)
        expected = board._direct*x
        for row in board._bank:
            expected += lfilter(row[:2], row[3:6], x)
        for proc, y in ((Sections(sos), sosfilt(sos, x)), (board, expected)):
            z = np.concatenate([proc.run(block) for block in np.split(x, [1, 2, 15, 160, 492])])
            np.testing.assert_allclose(y, z, rtol=1e-10, atol=2e-11)

    def test_mix(self):
        names = instruments()
        specs = {n:voice(n) for n in names}
        solo = {n:AcousticInstrument(**cfg) for n, cfg in specs.items()}
        frames = {n:iter(gestures(n, 480)) for n in names}
        with Ensemble(specs, workers=3) as mix:
            for _ in range(25):
                controls = {n:next(gen) for n, gen in frames.items()}
                output = mix.step(dt=.01, controls=controls)
                stems = [solo[n].step(dt=.01, **controls[n]) for n in names]
                for n, stem in zip(names, stems, strict=True):
                    np.testing.assert_array_equal(mix.stems[n], stem)
                np.testing.assert_array_equal(output, sum(stems))

    def test_ensemble_reset(self):
        specs = dict(first=dict(name="trumpet"), second=dict(name="trumpet"), bass=dict(name="cello"))
        with Ensemble(specs, gains=dict(second=-1.)) as mix:
            a = dict(pressure=3400., lip_hz=304.)
            self.assertEqual(len(mix.step(dt=.5/FS, controls={})), 0)
            y = mix.step(dt=.07, controls=dict(first=a, second=a))
            self.assertFalse(y.any())
            self.assertGreater(mix.stems["first"].std(), 0.)
            with self.assertRaises(ValueError):
                mix.step(dt=.007, controls=dict(first=dict(pressure=-4.)))
            with self.assertRaises(RuntimeError):
                mix.step(dt=.007, controls={})
            mix.reset()
            self.assertFalse(mix.step(dt=.07, controls={}).any())
            with self.assertRaises(ValueError):
                mix.step(dt=.01, controls=dict(missing={}))
        with self.assertRaises(RuntimeError):
            mix.step(dt=.01, controls={})
