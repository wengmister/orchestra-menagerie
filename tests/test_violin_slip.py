"""Contact transitions at the intermediate violin's native step."""
from dataclasses import replace
import json
import unittest

import numpy as np

from benchmarks import violin_slip as slip, violin_transfer as transfer, violin_vibrato as vib


class ViolinSlip(unittest.TestCase):
    def test_pad_is_local(self):
        for name in ("full", "training", "original"):
            self.assertIsNone(transfer.violin(name).find_default("violin_string_pad"))
        g = replace(vib.CASES["roll"], step=slip.DT)
        new = vib.rig(g, spec=transfer.violin("intermediate"))[0]
        old = vib.rig(g, spec=transfer.violin("original"))[0]
        np.testing.assert_allclose(new.geom("tip0").solref, [.0019, .28])
        np.testing.assert_allclose(old.geom("tip0").solref, [.00015, 1.])
        for key in ("geom_solimp", "geom_solref"):
            ids = np.arange(new.ngeom) != new.geom("tip0").id
            np.testing.assert_array_equal(getattr(new, key)[ids], getattr(old, key)[ids])
        for key in ("geom_friction", "geom_priority", "geom_size", "body_mass",
                    "jnt_stiffness", "dof_damping", "flex_solimp", "flex_solref"):
            np.testing.assert_array_equal(getattr(new, key), getattr(old, key))

    def test_motion(self):
        for speed in {v for _, v in slip.SWEEP+slip.CHECK}:
            motion = slip.trajectory(speed)
            (a, b), (c, d) = slip.strokes(speed)
            np.testing.assert_allclose([motion(t)[0] for t in (0., a, b, c, d, d+slip.HOLD)],
                                       [0., 0., slip.TRAVEL, slip.TRAVEL, -slip.TRAVEL, -slip.TRAVEL])
            for start, sign in ((a, 1), (c, -1)):
                x, angle = motion(start+slip.RAMP)
                y, _ = motion(start+2*slip.RAMP)
                self.assertAlmostEqual((y-x)/slip.RAMP, sign*.001*speed)
                self.assertEqual(angle, 0.)

    def test_directed_slip_and_settling(self):
        moving = np.zeros(60, dtype=[(k, float) for k in vib.COLUMNS])
        hold = np.zeros(round(slip.HOLD/slip.DT), dtype=moving.dtype)
        moving["string_normal_N"] = hold["string_normal_N"] = 2.
        moving["signed_slip_m_s"][4] = -.8  # A brief jump.
        moving["signed_slip_m_s"][10:20] = .05  # Wrong direction.
        moving["signed_slip_m_s"][20:30] = -.05
        moving["string_normal_N"][22] = 0.  # Interrupted by flight.
        moving["signed_slip_m_s"][40:] = -.05
        moving["slip_m_s"] = abs(moving["signed_slip_m_s"])
        moving["string_shear_N"][40:] = -1.
        hold["slip_m_s"] = .009
        hold["slip_m_s"][:15] = .02
        hold["string_normal_N"][19] = 0.
        event = slip.transition(moving, hold, -1, 60)
        self.assertEqual(event["near_stick_ms"], 2.)
        # The first qualifying 1 ms window starts two samples before
        # the velocity step. Three of its five samples give 30 mm/s.
        self.assertAlmostEqual(event["onset_ms"], 7.6)
        self.assertAlmostEqual(event["onset_shear_N"], -.8)
        self.assertEqual(event["settle_ms"], 4.)
        self.assertAlmostEqual(event["creep_mm_s"], 9.)
        hold["string_normal_N"][-1] = 0.
        self.assertIsNone(slip.transition(moving, hold, -1, 60)["settle_ms"])
        moving["signed_slip_m_s"][40:] = 0.
        self.assertIsNone(slip.transition(moving, hold, -1, 60)["onset_ms"])

    def test_signed_errors_and_missing_contact(self):
        n = round((slip.strokes(120)[1][1]+slip.HOLD)/slip.DT)
        a = np.zeros(n, dtype=[(k, float) for k in vib.COLUMNS])
        a["time_s"] = np.arange(1, n+1)*slip.DT
        b = a.copy()
        a["string_normal_N"] = a["string_shear_N"] = 1.
        a["signed_slip_m_s"] = a["slip_m_s"] = .06
        c = a.copy()
        c["signed_slip_m_s"] *= -1
        traces = dict(full=a, original=b, intermediate=c)
        result = slip.compare(traces, 120)
        report = slip.report([dict(models=result)])
        json.dumps(report, allow_nan=False)
        self.assertEqual(report["errors_against_full"]["original"]["onset_ms"],
                         dict(matched=0, total=2, mean=None, worst=None))
        self.assertIsNone(result["original"]["against_full"]["velocity_mae_mm_s"])
        self.assertEqual(result["original"]["against_full"]["shear_rmse_N"], 1.)
        self.assertAlmostEqual(result["intermediate"]["against_full"]["velocity_mae_mm_s"], 120.)
        c["drive_m"][-1] = .001
        with self.assertRaises(ValueError):
            slip.compare(traces, 120)
        c["drive_m"][-1] = 0.
        c["time_s"] += slip.DT
        with self.assertRaises(ValueError):
            slip.compare(traces, 120)

    def test_breakaway_both_ways(self):
        # Rounded full-model onset times in ms at opposite corners of the sweep.
        for depth, speed, target in ((1.95, 120, [25, 42]), (2.65, 30, [139, 219])):
            a = slip.trial(transfer.violin("intermediate"), depth, speed)
            scores = slip.measures(a, speed)
            self.assertEqual(scores["loaded_fraction"], 1.)
            self.assertLess(scores["peak_mm_s"], 1.5*speed)
            for sign, leg, onset in zip((1, -1), scores["legs"], target):
                self.assertAlmostEqual(leg["onset_ms"], onset, delta=5.)
                self.assertGreater(sign*leg["onset_shear_N"], 1.)
                self.assertLess(leg["settle_ms"], 6.)
                self.assertAlmostEqual(leg["creep_mm_s"], 9., delta=2.)
            self.assertAlmostEqual(scores["legs"][1]["near_stick_ms"], 4.5 if speed == 120 else 20.,
                                   delta=2.5)
