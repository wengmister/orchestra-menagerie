"""One construction and timing contract for all 28 instruments."""
import inspect
import unittest

import numpy as np
from scipy.signal import sosfilt

from orchestra_menagerie.audio import AcousticInstrument, FS, instruments
from orchestra_menagerie.audio.bow_radiation import BODY
from orchestra_menagerie.audio.gestures import gestures, voice
from orchestra_menagerie.audio.listening import response
from helpers import MODELS, family


class ContactAPI(unittest.TestCase):
    def test_inventory_and_silence(self):
        self.assertEqual(set(instruments()), set(MODELS)-set(family("bow")))
        for name in instruments():
            with self.subTest(name=name):
                a = AcousticInstrument(name, sample_rate=FS)
                self.assertEqual(a.sample_rate, FS)
                inputs = inspect.signature(a.step).parameters
                self.assertFalse({"note", "midi", "pitch", "score", "duration"} & inputs.keys())
                self.assertFalse(a.step(dt=.5/FS).size)
                with self.assertRaises(ValueError):
                    a.step(dt=0.)
                y = np.concatenate([a.step(dt=n/FS) for n in (8.6, .05, 7.85, 23., 1000.25)])
                self.assertEqual((y.shape, y.dtype), ((1040,), np.float64))
                self.assertFalse(y.any())
                a.reset()
                self.assertEqual(len(a.step(dt=.8/FS)), 0)
                if name not in BODY:
                    with self.assertRaises(ValueError):
                        AcousticInstrument(name, sample_rate=44100)
        with self.assertRaises(ValueError):
            AcousticInstrument("violin_bow")

    def test_playing(self):
        # The listening response filters the same vibration. It never feeds back.
        for name in instruments():
            with self.subTest(name=name):
                a, b = AcousticInstrument(name), AcousticInstrument(**voice(name))
                dry, wet = [np.concatenate([v.step(dt=.01, **f) for f in gestures(name, 480)])
                            for v in (a, b)]
                self.assertEqual(len(dry), FS)
                self.assertTrue(np.isfinite(dry).all() and np.isfinite(wet).all())
                self.assertGreater(dry.std(), 1e-7)
                if name not in BODY:
                    sos = response(name)
                    expected = dry if sos is None else sosfilt(sos, dry)
                    np.testing.assert_allclose(wet, expected, atol=1e-9)
                b.reset()
                self.assertFalse(b.step(dt=.02).any())
