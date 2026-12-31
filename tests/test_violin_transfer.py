"""Transfer means replaying the same commands. The measured forces can differ."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from benchmarks import violin_transfer as transfer, violin_vibrato as vib


class ViolinTransfer(unittest.TestCase):
    def test_short_report(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            report = transfer.replay("roll", ["training"], .01, folder, paced=True)
            json.dumps(report, allow_nan=False)
            run = report["models"]["training"]
            self.assertEqual(run["finish_ms"]["blocks"], 41)
            self.assertIsNone(run["measurements"]["voiced_fraction"])
            self.assertIsNone(run["measurements"]["string_shear_cycle_N"])
            trace = np.genfromtxt(folder/"roll-training.csv", names=True, delimiter=",")
            self.assertFalse(set(transfer.UNAVAILABLE).intersection(trace.dtype.names))
            self.assertEqual(len(trace), 410)
        with self.assertRaises(ValueError):
            transfer.trial("intermediate", "roll", .015)

    def test_rolling_and_sliding(self):
        results = {}
        for case in ("roll", "slide"):
            trace, audio, cost, g = transfer.trial("intermediate", case, .8)
            self.assertEqual(cost["blocks"], 120)
            self.assertEqual((g.step, g.updates), (.0002, 5))
            np.testing.assert_allclose(trace["time_s"], np.arange(1, 1201)*.001)
            np.testing.assert_array_equal(audio, vib.render(trace)[:len(audio)])
            scores, _ = transfer.measures(trace, audio, g.rate)
            json.dumps(scores, allow_nan=False)
            results[case] = scores
            self.assertGreater(scores["contact_fraction"], .95)
            self.assertGreater(scores["voiced_fraction"], .95)
            self.assertGreater(scores["axial_pp_um"], 1.)
            if case == "roll":
                command = trace["drive_m"]
            else:
                np.testing.assert_array_equal(trace["drive_m"], command)
                np.testing.assert_array_equal(trace["drive_rad"], 0.)

        # Full-model roll at this preload. Compare force cycles, not outliers.
        roll = results["roll"]
        self.assertEqual(roll["contact_fraction"], 1.)
        self.assertAlmostEqual(roll["string_shear_cycle_N"], .92, delta=.15)
        self.assertAlmostEqual(roll["tip_along_cycle_N"], 1.9, delta=.25)
        self.assertAlmostEqual(roll["along_median_pp_N"], 1.81, delta=.2)
        self.assertAlmostEqual(roll["down_median_pp_N"], .45, delta=.08)
        self.assertAlmostEqual(roll["rate_hz"], 5.2, delta=.15)
        self.assertAlmostEqual(roll["width_cents"], 41., delta=4.)
        self.assertAlmostEqual(roll["slip_mm_s"], 1.42, delta=.35)
        self.assertLess(roll["axial_pp_um"], 12.)
        self.assertEqual(results["slide"]["contact_fraction"], 1.)
        self.assertAlmostEqual(results["slide"]["slip_mm_s"], 9.64, delta=1.5)
        self.assertAlmostEqual(results["slide"]["width_cents"], 11., delta=2.)
        self.assertAlmostEqual(results["slide"]["string_shear_cycle_N"], 4.6, delta=.2)
        self.assertGreater(results["slide"]["axial_pp_um"], 3*roll["axial_pp_um"])
        self.assertGreater(results["slide"]["string_shear_cycle_N"], 2*roll["string_shear_cycle_N"])

    def test_training_controls(self):
        for name, updates in (("training", 1), ("training_matched", 5)):
            trace, audio, _, g = transfer.trial(name, "roll", .8)
            self.assertEqual(g.updates, updates)
            self.assertAlmostEqual(g.step*updates, vib.DT)
            # Check the final command in each sensor interval against the
            # continuous trajectory, including the slower control's half step.
            held = trace[vib.START:]
            s = np.sin(2*np.pi*g.rate*(held["time_s"]-g.step/2-.2))
            np.testing.assert_allclose(held["drive_m"], g.stroke*s, atol=1.e-12)
            np.testing.assert_allclose(held["drive_rad"], g.angle*s, atol=1.e-12)
            np.testing.assert_array_equal(trace["sound_stop_m"], trace["stop_m"])
            self.assertFalse(set(transfer.UNAVAILABLE).intersection(trace.dtype.names))
            result, _ = transfer.measures(trace, audio, g.rate)
            self.assertNotIn("board_N", result)
            self.assertNotIn("bridge_tension_N", result)
            self.assertEqual(result["axial_pp_um"], 0.)
            self.assertGreater(result["contact_fraction"], .95)
            self.assertGreater(result["string_shear_cycle_N"], .5)
            self.assertAlmostEqual(result["median_hz"], 587., delta=8.)
            silent, _ = transfer.measures(trace, np.zeros_like(audio), g.rate)
            self.assertEqual(silent["voiced_fraction"], 0.)
            self.assertIsNone(silent["rate_hz"])
            self.assertIsNone(silent["width_cents"])
            json.dumps(silent, allow_nan=False)

    def test_signed_force_error(self):
        t = np.arange(1400)*vib.DT
        a = np.zeros(len(t), dtype=[(key, float) for key in vib.COLUMNS])
        a["time_s"] = t
        a["string_shear_N"] = .5*np.cos(2*np.pi*5*t)
        a["tip_along_N"] = np.sin(2*np.pi*5*t)
        b = a.copy()
        b["string_shear_N"] *= -1
        b["tip_along_N"][:vib.START] = 99.
        delta = transfer.error(b, a)
        self.assertAlmostEqual(delta["string_shear_rmse_N"], np.sqrt(.5))
        self.assertEqual(delta["tip_along_rmse_N"], 0.)
        b["time_s"] += vib.DT
        with self.assertRaises(ValueError):
            transfer.error(b, a)
