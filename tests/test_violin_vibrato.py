"""Contact, negative controls and independent audio checks for the vibrato benchmark."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

import mujoco as mj
import numpy as np

from benchmarks import violin_vibrato as vib


class Vibrato(unittest.TestCase):
    def test_pad_preload_and_incremental_stiffness(self):
        g = vib.CASES["roll"]
        offsets = np.array([2*vib.COURSE.radius, 0., 0.])
        c = vib.backing_depth(g) + offsets
        forces, tangent = vib.pad_springs(c)
        self.assertAlmostEqual(forces.sum(), g.normal * (g.depth + vib.COURSE.radius))
        self.assertGreater(tangent.sum(), 5*g.normal)
        eps = 1.e-8
        measured = (vib.pad_springs(c+eps)[0] - vib.pad_springs(c-eps)[0]) / (2*eps)
        np.testing.assert_allclose(measured, tangent, rtol=1.e-8)
        self.assertAlmostEqual(vib.backing_depth(vib.CASES["air"]), -vib.CLEARANCE)

    def test_control_timesteps(self):
        for name in ("roll", "transverse", "legacy", "stiffer"):
            g = vib.CASES[name]
            model, _, _, _ = vib.rig(g)
            self.assertEqual(model.opt.timestep, g.step)
            self.assertFalse(model.tendon_stiffnesspoly.any())
            if g.rigidity:
                k = model.tendon("string2_span_1").id
                self.assertAlmostEqual(model.tendon_stiffness[k]*vib.SPANS[1], g.rigidity)
            steps = vib.DT / (g.updates * g.step)
            self.assertAlmostEqual(steps, round(steps))
        self.assertEqual(vib.CASES["transverse"].step, vib.CASES["roll"].step)

    def test_preloaded_string_and_travel_time(self):
        g = vib.CASES["roll"]
        model, axes, nut, _ = vib.rig(g)
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        sensor = vib.StringSensor(model, 2)
        motion, tension, stop = sensor.read(data, g.stop)
        self.assertAlmostEqual(motion, 0., delta=1.e-9)
        self.assertAlmostEqual(tension, vib.COURSE.tension, delta=1.e-4)
        self.assertAlmostEqual(stop, g.stop, delta=1.e-8)
        # Move a material point. The spans on either side must share the load.
        j = 9
        joint = model.joint(f"string2_{j}_along").id
        delta = 1.e-6
        data.qpos[model.jnt_qposadr[joint]] = delta
        mj.mj_forward(model, data)
        self.assertAlmostEqual(sensor.read(data, g.stop)[0], delta, delta=1.e-9)
        k = g.rigidity * (1/vib.SPANS[j-1] + 1/vib.SPANS[j])
        self.assertAlmostEqual(data.qfrc_passive[model.jnt_dofadr[joint]], -k*delta, delta=1.e-5)
        # Piecewise linear axial displacement has uniform strain each side of j.
        # Each side acts as a spring. The bridge side shortens as j moves toward it.
        position = vib.GRID[j]
        for i, u in enumerate(vib.GRID[1:-1], 1):
            q = model.jnt_qposadr[model.joint(f"string2_{i}_along").id]
            data.qpos[q] = delta * min(u/position, (1-u)/(1-position))
        mj.mj_forward(model, data)
        left, right = vib.COURSE.length*np.array([position, 1-position])
        k = g.rigidity * (1/left + 1/right)
        self.assertAlmostEqual(data.qfrc_passive[model.jnt_dofadr[joint]], -k*delta, delta=1.e-5)
        self.assertAlmostEqual(sensor.read(data, g.stop)[1], tension-g.rigidity*delta/right, delta=1.e-5)
        for axis in ("down", "side"):
            old = model.tendon(f"string2_{axis}_{j}").id
            self.assertEqual(model.tendon_stiffness[old], 0.)
        # An ideal uniform 1% speed increase shortens the equivalent speaking length.
        nodes = np.r_[0., np.cumsum(vib.SPANS)]
        stretched = np.full_like(vib.SPANS, vib.COURSE.tension*1.01**2)
        equivalent = sensor._travel_time_stop(g.stop, nodes, vib.SPANS, stretched)
        length = vib.COURSE.length
        self.assertAlmostEqual(length-equivalent, (length-g.stop)/1.01)
        stretched[-1] = -1.
        with self.assertRaises(ArithmeticError):
            sensor._travel_time_stop(g.stop, nodes, vib.SPANS, stretched)

    def test_force_phase_and_direction(self):
        t = np.arange(1000) * vib.DT
        angle = 2*np.pi*5.2*t
        trace = np.zeros(len(t), dtype=[(key, float) for key in vib.COLUMNS])
        trace["time_s"] = t
        self.assertIsNone(vib.force_cycle(trace, 5.2)["down_lag_deg"])
        trace["board_along_N"] = np.cos(angle)
        trace["board_down_N"] = 2. + .25*np.cos(angle-np.radians(22.))
        fit = vib.force_cycle(trace, 5.2)
        self.assertAlmostEqual(fit["along_cycle_N"], 2.)
        self.assertAlmostEqual(fit["down_cycle_N"], .5)
        self.assertAlmostEqual(fit["down_lag_deg"], 22.)
        self.assertAlmostEqual(fit["along_median_pp_N"], 2., delta=.002)
        self.assertAlmostEqual(fit["down_median_pp_N"], .5, delta=.002)
        # Measure the effect of one sample on the full range and median separately.
        single_dip = trace.copy()
        single_dip["board_down_N"][120] -= .3
        self.assertGreater(np.ptp(single_dip["board_down_N"]), .75)
        typical = vib.force_cycle(single_dip, 5.2)
        self.assertAlmostEqual(typical["down_median_pp_N"], .5, delta=.002)
        trace["board_along_N"] *= -1
        self.assertAlmostEqual(vib.force_cycle(trace, 5.2)["down_lag_deg"], -158.)
        self.assertIsNone(vib.force_cycle(trace, 0.)["correlation"])

    def test_sensor_sign_and_rolling_kinematics(self):
        # Push the backing straight down, freeze the system, then impose known
        # instantaneous pad velocities. This does not drive a benchmark trial.
        model, axes, nut, joints = vib.rig(vib.CASES["roll"])
        data = mj.MjData(model)
        drive = model.jnt_dofadr[joints].reshape(3, 3)
        data.qfrc_applied[drive[:, 1]] = model.jnt_stiffness[joints[1::3]] * .0058
        mj.mj_step(model, data, nstep=round(.12/model.opt.timestep))
        for speed, roll in ((.02, 0.), (-.02, 0.), (.02, .02/vib.RADIUS)):
            data.qvel[:] = 0.
            data.qvel[drive[0, 0]] = speed
            data.qvel[drive[0, 2]] = roll
            mj.mj_forward(model, data)
            *_, axial, lateral, down, load, stop, traction, slip, signed = vib.sense(model, data, axes, nut)
            reaction = data.qfrc_constraint[drive].sum(axis=0)
            np.testing.assert_allclose([axial, down], -reaction[:2], atol=1.e-8)
            self.assertGreater(load, 1.)
            self.assertAlmostEqual(stop, .0815, delta=.001)
            if roll:
                self.assertLess(slip, .0002)
                self.assertLess(abs(signed), .0002)
            else:
                self.assertGreater(traction*speed, 0.)
                self.assertAlmostEqual(slip, abs(speed), delta=.0002)
                self.assertAlmostEqual(signed, speed, delta=.0002)

    def test_rolling_and_sliding(self):
        # Keep identical commanded translation. These bounds test causality
        # and stability, not agreement with any human population.
        rolled = vib.simulate(vib.CASES["roll"], .7)
        sliding = vib.simulate(vib.CASES["slide"], .7)
        np.testing.assert_array_equal(rolled["drive_m"], sliding["drive_m"])
        self.assertGreater(np.max(abs(rolled["pad_m"]-rolled["drive_m"])), .0003)
        self.assertGreater(np.max(rolled["compression_m"]), .001)
        audio = vib.render(rolled)
        first, _ = vib.scores(rolled, audio, vib.CASES["roll"].rate)
        second, _ = vib.scores(sliding, vib.render(sliding))
        for result in (first, second):
            self.assertEqual(result["contact_fraction"], 1.)
            self.assertGreater(result["fingertip_N"], result["board_N"] + 1.)
            self.assertAlmostEqual(result["median_hz"], 587., delta=6.)
            self.assertAlmostEqual(result["rate_hz"], 5.2, delta=.15)
            self.assertLess(result["largest_step_mm"], .6)
        self.assertGreater(first["axial_pp_um"], 1.)
        self.assertGreater(second["axial_pp_um"], first["axial_pp_um"])
        self.assertGreater(first["bridge_tension_pp_N"], .01)
        self.assertGreater(first["correlation"], .85)
        self.assertLess(abs(first["down_lag_deg"]), 35.)
        # Regression bounds on the calibrated gesture, not human acceptance limits.
        self.assertAlmostEqual(first["along_median_pp_N"], 1.74, delta=.15)
        self.assertAlmostEqual(first["down_median_pp_N"], .46, delta=.07)
        self.assertGreater(first["along_median_pp_N"], 3*first["down_median_pp_N"])
        # Bound raw contact impulses separately from sustained modulation.
        force = rolled["board_down_N"][vib.START:]
        self.assertLess(first["down_pp_N"], 1.)
        self.assertLess(np.percentile(abs(np.diff(force)), 99), .05)
        self.assertAlmostEqual(first["down_cycle_N"], .44, delta=.1)
        self.assertGreater(second["slip_mm_s"], 5*first["slip_mm_s"])
        self.assertGreater(first["width_cents"], second["width_cents"] + 5.)
        # Removing contact while keeping all commanded motion must leave open A.
        free = rolled.copy()
        free["string_normal_N"] = 0.
        open_note, _ = vib.scores(free, vib.render(free))
        self.assertAlmostEqual(open_note["median_hz"], 440., delta=1.)
        self.assertIsNone(open_note["slip_mm_s"])
        self.assertEqual(open_note["rate_hz"], 0.)
        with TemporaryDirectory() as path:
            root = Path(path)
            vib.export(root, "roll", vib.CASES["roll"], rolled, audio)
            report = json.loads((root / "roll.json").read_text(encoding="utf8"))
            raw = np.loadtxt(root / "roll.csv", delimiter=",", skiprows=1)
            np.testing.assert_array_equal(raw, rolled.view(float).reshape(raw.shape))
            np.testing.assert_allclose(raw[:, 0], np.arange(1, len(rolled)+1)*.001)
            self.assertAlmostEqual(report["differences"]["board_minus_vibrato_group_N"],
                                   first["board_N"]-2.17)
            with wave.open(str(root / "roll.wav"), "rb") as file:
                y = np.frombuffer(file.readframes(file.getnframes()), dtype="<i2")
            self.assertEqual(len(y), len(audio))
            recovered, _ = vib.scores(rolled, y)
            self.assertAlmostEqual(recovered["width_cents"], first["width_cents"], delta=.05)

    def test_pitch_estimator(self):
        t = np.arange(2*vib.FS) / vib.FS
        for rate in (0., 4.5, 6.):
            hz = 570.*2**(20*np.sin(2*np.pi*rate*t)/1200)
            phase = 2*np.pi*np.cumsum(hz) / vib.FS
            audio = np.sin(phase) + .5*np.sin(3*phase)
            _, f0 = vib.pitch(audio)
            speed, width = vib.modulation(f0)
            self.assertAlmostEqual(speed, rate, delta=.03)
            self.assertAlmostEqual(width, 40. if rate else 0., delta=2.)
        _, f0 = vib.pitch(np.zeros_like(t))
        self.assertEqual(vib.modulation(f0), (None, None))
