"""Persistent hammer and harp state from physical motion, including failures."""
import unittest

import mujoco as mj
import numpy as np

from scipy.signal import sosfilt

from orchestra_menagerie.audio import AcousticInstrument, FS, HarpContact, KeyContact
from orchestra_menagerie.audio.frames import Soundboard
from orchestra_menagerie.audio.keys import HARP_BOARD, PIANO_BOARD, HarpStream, KeyStream, harp_modes, key_modes
from orchestra_menagerie.audio.listening import response
from helpers import MODELS, fixed


def ring(modes, samples, board=None):
    """Direct sum of decaying modes, starting at the sample after release."""
    hz, loss, cosine, sine = np.array(modes).T
    keep = hz < .46*FS
    t = np.arange(samples)[:, None]/FS
    angle = 2*np.pi*hz[keep]*t
    y = (np.exp(-loss[keep]*t)*(cosine[keep]*np.cos(angle)+sine[keep]*np.sin(angle))).sum(axis=1)
    return y if board is None else Soundboard(*board).run(y)


class Keys(unittest.TestCase):
    def test_public_compass(self):
        for name in ("piano", "celesta", "harp"):
            native = AcousticInstrument(name)
            listener = AcousticInstrument(name, radiation="listening")
            count = MODELS[name]["strings" if name == "harp" else "keys"]
            for i in range(count):
                if name == "harp":
                    contact = dict(harp_contacts=[HarpContact(i, .001)])
                else:
                    contact = dict(key_contacts=[KeyContact(i, .048, 1.3)])

                def play(stream):
                    stream.reset()
                    return np.concatenate([stream.step(dt=.024, **contact),
                                           stream.step(dt=.007), stream.step(dt=.047)])

                dry, wet = play(native), play(listener)
                self.assertEqual(len(dry), 3744)
                self.assertGreater(dry.std(), 1e-6)
                np.testing.assert_allclose(sosfilt(response(name), dry), wet, atol=1e-11)

    def test_crown_and_free_motion(self):
        for name in ("piano", "celesta"):
            # Observe one real action of the fixed asset under a constant load.
            # Only measured height and crown velocity reach the acoustic stream.
            model = fixed(name).compile()
            d = mj.MjData(model)
            mj.mj_forward(model, d)
            index = 69 - MODELS[name]["first_midi"]
            crown = d.site("hammer69_crown").xpos
            rest = crown[2]
            strike = .94*.001*MODELS[name]["blow_mm"]
            speed = None
            d.joint("key69").qfrc_applied[0] = -4.*model.site("key69_touch").pos[1]
            stream = KeyStream(name)
            frames = []
            for _ in range(round(.095/model.opt.timestep)):
                z = crown[2]
                mj.mj_step(model, d)
                contact = KeyContact(index, crown[2]-rest, (crown[2]-z)/model.opt.timestep)
                if speed is None and contact.rise >= strike:
                    speed = contact.velocity
                frames.append(stream.step(dt=model.opt.timestep, key_contacts=[contact]))
            y = np.concatenate(frames)
            self.assertGreater(np.std(y), 1e-5)
            self.assertFalse(y[:100].any())
            # A key held down at that speed rings as a plain sum of its modes.
            stream.reset()
            c = KeyContact(index, .048, speed)
            stream.step(dt=1/FS, key_contacts=[c])
            actual = stream.step(dt=.08, key_contacts=[c])
            expected = ring(key_modes(name, 69, speed), len(actual)+1,
                            PIANO_BOARD if name == "piano" else None)
            np.testing.assert_allclose(actual, expected[1:], atol=1e-9)

    def test_hysteresis_and_dampers(self):
        for name in ("piano", "celesta"):
            def stroke(lift, sustain=0.):
                stream = KeyStream(name)
                down = KeyContact(12, .048, 2.)
                self.assertFalse(stream.step(dt=.01, key_contacts=[KeyContact(12, .04, 1.)]).any())
                stream.step(dt=.005, key_contacts=[down], sustain=sustain)
                # A rebound near the top must not fire another attack.
                end = [KeyContact(12, .042, -1.)] if lift else [down]
                stream.step(dt=.003, key_contacts=end, sustain=sustain)
                ring = stream.step(dt=.05, key_contacts=[down], sustain=sustain)
                stream.step(dt=.008, sustain=sustain)
                tail = stream.step(dt=.4, sustain=sustain)
                repeat = stream.step(dt=.015, key_contacts=[down], sustain=sustain)
                return ring, tail, repeat
            a, b, c = stroke(False)
            np.testing.assert_allclose(a, stroke(True)[0], atol=1e-12)
            self.assertGreater(a.std(), 100*b[-1000:].std())
            self.assertGreater(c[-40:].std(), 10*b[-1000:].std())
            if name == "piano":
                sustained = stroke(False, .18)[1]
                self.assertGreater(sustained[-1000:].std(), 100*b[-1000:].std())

    def test_polyphony_and_clock(self):
        samples = 1201

        def chords(keys, ends):
            instrument = KeyStream("piano")
            start = 0.
            chunks = []
            for t in ends:
                contacts = [KeyContact(i, .048*t/samples, .048*FS/samples) for i in keys]
                chunks.append(instrument.step(dt=(t-start)/FS, key_contacts=contacts))
                start = t
            chunks.append(instrument.step(dt=.05))
            return np.concatenate(chunks)
        together = chords([0, 87], [samples])
        separate = chords([0], [samples]) + chords([87], [samples])
        np.testing.assert_allclose(together, separate, atol=1e-11)
        # The crossing at 1128.94 occurs in a frame yielding zero samples.
        split = chords([87, 0], [7.25, 389, 1128.5, 1128.99, samples])
        np.testing.assert_allclose(split, together, atol=1e-11)
        k = KeyStream("celesta")
        self.assertFalse(k.step(dt=.02, key_contacts=[KeyContact(0, .048, -1.)]).any())

    def test_restrike_with_pedal(self):
        def repeat(first, second):
            k = KeyStream("piano")
            k.step(dt=.01, sustain=.18)
            for speed in (first, second):
                strike = KeyContact(np.uint8(7), .048, speed)
                k.step(dt=.02, key_contacts=[strike], sustain=.18)
                k.step(dt=.012, sustain=.18)
            return k.step(dt=.07, sustain=.18)

        first, second = repeat(1., 0.), repeat(0., 3.)
        self.assertGreater(first.std(), 1e-5)
        self.assertGreater(second.std(), first.std())
        np.testing.assert_allclose(repeat(1., 3.), first+second, atol=1e-11)

    def test_harp_release(self):
        # A4 is the 27th natural course, numbered from zero.
        s = HarpStream("harp")
        self.assertFalse(s.step(dt=.02, harp_contacts=[HarpContact(26, .001)]).any())
        self.assertFalse(s.step(dt=.02, harp_contacts=[HarpContact(26, -.002, .32)]).any())
        y = np.concatenate([s.step(dt=n/FS) for n in (.25, 654.75, 3185)])
        np.testing.assert_allclose(y, ring(harp_modes(s._courses[26], -.002, .32), len(y), HARP_BOARD),
                                   atol=1e-8)
        # Touch suppresses an existing tail. Zero deflection cannot repluck.
        s.step(dt=.1, harp_contacts=[HarpContact(26, 0.)])
        self.assertLess(s.step(dt=.02).std(), .001*y.std())
        s.reset()
        self.assertFalse(s.step(dt=.02).any())

    def test_harp_chord_and_repluck(self):
        low, high = HarpContact(0, .001), HarpContact(46, -.001)
        def play(contacts):
            instrument = HarpStream("harp")
            instrument.step(dt=.02, harp_contacts=contacts)
            return instrument.step(dt=.07)
        np.testing.assert_allclose(play([high, low]), play([low])+play([high]), atol=1e-9)
        s = HarpStream("harp")
        s.step(dt=.02, harp_contacts=[low])
        s.step(dt=.025)
        s.step(dt=.12, harp_contacts=[low])
        np.testing.assert_allclose(s.step(dt=.07), play([low]), atol=1e-4)

    def test_invalid_rejected_before_motion(self):
        k = KeyStream("celesta")
        down = KeyContact(0, .048, 2.)
        for bad in (KeyContact(56, .048, 2.), KeyContact(1, .5, 2.),
                    KeyContact(1, .048, np.nan), down):
            with self.assertRaises(ValueError):
                k.step(dt=.02, key_contacts=[down, bad])
        with self.assertRaises(ValueError):
            k.step(dt=.02, sustain=.12, key_contacts=[down])
        self.assertFalse(k.step(dt=.02).any())
        h = HarpStream("harp")
        c = HarpContact(4, .001)
        h.step(dt=.02, harp_contacts=[c])
        for bad in (HarpContact(-1, .001), HarpContact(5, np.inf),
                    HarpContact(2, .001, 1.), c):
            with self.assertRaises(ValueError):
                h.step(dt=.02, harp_contacts=[c, bad])
        self.assertTrue(h.step(dt=.02).any())
