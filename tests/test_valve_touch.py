"""Check the valve experiment from its exported touch and sound recordings."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import wave

import numpy as np

from helpers import peak

SCRIPT = Path(__file__).resolve().parents[1] / "benchmarks" / "valve_touch.py"


def measure(name, miss):
    with TemporaryDirectory() as output:
        args = [sys.executable, str(SCRIPT), name, "--out", output]
        if miss:
            args.append("--miss")
        subprocess.run(args, check=True)
        stem = Path(output) / (name + ("_miss" if miss else ""))
        trace = np.loadtxt(stem.with_suffix(".csv"), delimiter=",", skiprows=1)
        with wave.open(str(stem.with_suffix(".wav")), "rb") as file:
            audio = np.frombuffer(file.readframes(file.getnframes()), dtype="<i2")
            rate = file.getframerate()
    np.testing.assert_allclose(trace[:, 0], np.arange(1, 3601) / 1000, atol=1e-8)
    # Measure the last quarter second of each plateau independently of the printed table.
    freqs = [peak(audio[end - rate // 4:end], rate)
             for end in (round(rate * .6 * i) for i in range(1, 7))]
    return trace, np.array(freqs)


class ValveTouch(unittest.TestCase):
    def test_contact_and_miss(self):
        for name, stroke, halfway in (("trumpet", 16., 1.), ("tuba", 25.8, 1.96)):
            with self.subTest(instrument=name):
                hit, sound = measure(name, False)
                miss, baseline = measure(name, True)
                np.testing.assert_allclose(hit[:, 1], miss[:, 1])
                np.testing.assert_allclose(miss[:, 2:], 0., atol=.005)
                self.assertGreater(baseline[0], 0.)
                np.testing.assert_allclose(baseline, baseline[0], atol=.5)
                force, travel = hit.reshape(6, 600, 4)[:, -250:, 2:].mean(axis=1).T
                np.testing.assert_allclose(force[[0, 5]], 0., atol=.001)
                self.assertGreater(force[1], .1)
                self.assertAlmostEqual(force[2], halfway, delta=.05)
                self.assertGreater(force[4] - force[3], .8)
                np.testing.assert_allclose(travel, [0., 0., stroke / 2, stroke, stroke, 0.], atol=.2)
                np.testing.assert_allclose(sound[[0, 1, 5]], baseline[0], atol=.5)
                self.assertGreater(sound[1], sound[2])
                self.assertGreater(sound[2], sound[3])
                self.assertAlmostEqual(sound[3], sound[4], delta=.5)
