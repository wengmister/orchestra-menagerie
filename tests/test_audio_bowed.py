"""Physical and timing invariants of the continuous bowed instrument."""
import unittest

import numpy as np

from orchestra_menagerie.audio import AcousticInstrument, BowContact, FingerContact, FS
from orchestra_menagerie.audio.bow_radiation import BODY
from benchmarks import bow_tone
from helpers import MODELS, courses, periodicity

D = BowContact(1, .22, .31, .036)
A = BowContact(2, .19, .22, .035)


def draw(name, string, speed, force, position, stop=0., finger_force=2.):
    """One gesture given sample by sample, bypassing the control interpolation."""
    series = np.broadcast_arrays(speed, force, position, finger_force, stop)
    frames = np.zeros((series[0].size, 4, 5))
    frames[:, string] = np.column_stack(series)
    frames[frames[:, :, 4] == 0., 3] = 0.
    return AcousticInstrument(name)._run(frames)


class Bowed(unittest.TestCase):
    def test_unloaded_endpoint(self):
        instrument = AcousticInstrument("violin")
        zero = BowContact(1, 0., 0., .04)
        instrument.step(dt=.005, bow_contacts=[zero],
                        finger_contacts=[FingerContact(1, .059, 0.)])
        y = instrument.step(dt=.02, bow_contacts=[D],
                            finger_contacts=[FingerContact(1, .061, 2.)])
        a = np.arange(1, 961)/960
        expected = draw("violin", 1, D.velocity*a, D.force*a,
                        .04+a*(D.position-.04), .059+a*(.061-.059), finger_force=2.*a)
        np.testing.assert_allclose(y, expected, atol=1e-12)

    def test_clock_and_reversal(self):
        # A control may last less than one sample. Endpoints interpolate at
        # actual sample times, including the fractional first interval.
        for rate in (32000, 44100, 48000, 96000):
            instrument = AcousticInstrument("violin", rate)
            self.assertEqual(len(instrument.step(dt=.5/rate, bow_contacts=[D])), 0)
            block = instrument.step(dt=200.5/rate, bow_contacts=[D])
            self.assertEqual(len(block), 201)
            self.assertTrue(block.any())
            instrument.reset()
            audio = [instrument.step(dt=1/375, bow_contacts=[A]) for _ in range(375)]
            self.assertEqual(sum(map(len, audio)), rate)
        # A linear reversal, split into uneven control frames.
        def reversal(ends):
            instrument = AcousticInstrument("violin")
            instrument.step(dt=.005, bow_contacts=[D])
            chunks = []
            start = 0
            for end in ends:
                contact = BowContact(1, D.velocity*(1-2*end/1024), D.force, D.position)
                chunks.append(instrument.step(dt=(end-start)/FS, bow_contacts=[contact]))
                start = end
            return np.concatenate(chunks)
        reference = reversal([1024])
        np.testing.assert_allclose(reversal([127, 512, 576, 1024]), reference, atol=1e-12)
        self.assertGreater(reference[480:545].std(), 1e-6)

    def test_open_and_stopped_family(self):
        # Low E on bass lies below the range of the isolated-note YIN test.
        for name in BODY:
            for i, s in enumerate(courses(name, MODELS[name])):
                for fraction in (0., .2):
                    with self.subTest(name=name, string=i, stopped=fraction):
                        # Allow at least 40 periods for bass capture.
                        v = .22*np.minimum(1., np.arange(FS*3//2)/FS/.035)
                        force = 4.6*np.sqrt(s.density*s.tension)*v
                        y = draw(name, i, v, force, .119*s.length*(1-fraction), fraction*s.length)
                        self.assertTrue(np.isfinite(y).all())
                        self.assertGreater(y.std(), 1e-5)
                        self.assertGreater(periodicity(y[FS:], s.hz/(1-fraction)), .78)

    def test_violin_bow_noise(self):
        # Medians over eight even strokes. The middle half of 22 mezzo-forte violin recordings
        # spans 12 to 17 dB above 3 kHz and 22 to 30 dB from 1 to 3 kHz. The lower limits
        # leave room for the seed. A 7 mm contact gives 3 to 7 dB above 3 kHz.
        rows = [bow_tone.play("violin", *note, "medium") for note in bow_tone.notes("violin")]
        high, mid = (np.median([row[k] for row in rows]) for k in ("high", "mid"))
        self.assertTrue(8. < high < 17., f"{high:.1f} dB above 3 kHz")
        self.assertTrue(20. < mid < 30., f"{mid:.1f} dB from 1 to 3 kHz")

    def test_bridge_round_trip(self):
        def ring(damped):
            instrument = AcousticInstrument("violin")
            finger = [FingerContact(0, .05, .15)] if damped else []
            y = instrument.step(dt=.015, bow_contacts=[D], finger_contacts=finger)
            return y, instrument.last_incident
        y, waves = ring(False)
        self.assertEqual(waves.shape, (len(y), 4))
        # The unbowed strings must return an actual travelling wave, delayed
        # by their own round trip. A copy of a downstream filter fails this.
        arrivals = np.argmax(abs(waves)>1e-13, axis=0)
        for i, s in enumerate(courses("violin", MODELS["violin"])):
            if i != 1:
                self.assertAlmostEqual(arrivals[i]-arrivals[1], FS/s.hz, delta=4)
                self.assertGreater(waves[:, i].std(), 1e-6)
        _, damped = ring(True)
        np.testing.assert_array_equal(damped[:120, 1], waves[:120, 1])
        self.assertGreater((damped[:, 1]-waves[:, 1]).std(), 1e-9)

    def test_release_and_double_stop(self):
        ins = AcousticInstrument("violin")
        finger = FingerContact(1, .065, 3.)
        self.assertFalse(ins.step(dt=.015, finger_contacts=[finger]).any())
        together = dict(bow_contacts=[D, A], finger_contacts=[finger])
        ins.step(dt=.005, **together)
        y = ins.step(dt=.38, **together)
        self.assertTrue((ins.last_incident.std(axis=0)[1:3] > .01).all())
        # Reverse the order, lift one bow, move the finger and let go.
        ins.step(dt=.005, bow_contacts=[A, D], finger_contacts=[finger])
        ins.step(dt=.005, bow_contacts=[A], finger_contacts=[FingerContact(1, .067, .3)])
        ins.step(dt=.005)
        tail = ins.step(dt=2.)
        self.assertGreater(tail[FS//6:FS//4].std(), 1e-4*y.std())
        self.assertLess(tail[-FS//8:].std(), .04*y.std())
        self.assertTrue(np.isfinite(tail).all())
        ins.reset()
        self.assertFalse(ins.step(dt=.05).any())

    def test_radiation(self):
        instrument = AcousticInstrument("violin")
        y = instrument.step(dt=.005, bow_contacts=[D])
        z = instrument.step(dt=.02, bow_contacts=[D])
        force = np.r_[np.arange(1, 241)*D.force/240, np.full(960, D.force)]
        def render(speed):
            return draw("violin", 1, np.full(1200, speed), force, D.position)
        np.testing.assert_allclose(render(D.velocity), np.r_[y, z], atol=1e-12)
        np.testing.assert_array_equal(render(-D.velocity), -render(D.velocity))
        self.assertFalse(render(0.).any())
        instrument.reset()
        np.testing.assert_array_equal(instrument.step(dt=.005, bow_contacts=[D]), y)
        other = AcousticInstrument("violin", seed=1)
        self.assertFalse(np.array_equal(other.step(dt=.005, bow_contacts=[D]), y))
        for bad in (dict(radiation="corpus"), dict(ribbon_width=.03)):
            with self.assertRaises(ValueError):
                AcousticInstrument("violin", **bad)

    def test_invalid_frame_is_atomic(self):
        instrument = AcousticInstrument("violin")
        reference = AcousticInstrument("violin")
        for obj in (instrument, reference):
            obj.step(dt=.005, bow_contacts=[A])
        # A malformed batch must never reach the native pointer interface.
        with self.assertRaises(ValueError):
            instrument._run(np.zeros((20, 1)))
        for kwargs in (dict(dt=-1.), dict(dt=np.inf), dict(dt=.005, bow_contacts=[A, A]),
                       dict(dt=.005, bow_contacts=[BowContact(2, np.nan, .2, .04)]),
                       dict(dt=.005, bow_contacts=[BowContact(-1, .1, .2, .04)]),
                       dict(dt=.005, finger_contacts=[FingerContact(2, .4, 2.)]),
                       dict(dt=.005, finger_contacts=[FingerContact(3, .04, -1.)])):
            with self.assertRaises(ValueError):
                instrument.step(**kwargs)
        np.testing.assert_array_equal(instrument.step(dt=.01), reference.step(dt=.01))
        with self.assertRaises(ValueError):
            AcousticInstrument("violin", 0)
        with self.assertRaises(ValueError):
            AcousticInstrument("violin_bow")
