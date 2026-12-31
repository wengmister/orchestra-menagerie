"""Physics parity on the catalog XML and on forces from external probes."""
import unittest

import mujoco as mj
import numpy as np

import orchestra_menagerie as om
from orchestra_menagerie.audio import AcousticInstrument, BowContact, FingerContact, HarpContact
from orchestra_menagerie.audio.gestures import voice
from orchestra_menagerie.mechanics import Instrument, Orchestra
from orchestra_menagerie.mechanics.parameters import bands

STRINGS = ("violin", "viola", "cello", "double_bass")
# Newer versions report a stopped string as one contact instead of two. The
# solver then hands over to MuJoCo.
TWO_CONTACTS = tuple(map(int, mj.__version__.split(".")[:2])) < (4, 2)
FAST = (*STRINGS, "harp", "glockenspiel", "bass_drum", "snare_drum", "timpani", "cymbal")


class Mechanics(unittest.TestCase):
    def check_state(self, a, b, pos=1e-10, vel=2e-8):
        self.assertFalse(a.warning.number.any() or b.warning.number.any())
        self.assertAlmostEqual(a.time, b.time, delta=1e-11)
        np.testing.assert_allclose(a.qpos, b.qpos, atol=pos, rtol=0.)
        np.testing.assert_allclose(a.qvel, b.qvel, atol=vel, rtol=0.)

    def test_free_root(self):
        rng = np.random.default_rng(373)
        for name in FAST:
            with self.subTest(name=name):
                scene = Instrument(name)
                m, d = scene.model, scene.data
                d.qpos[3:7] = [.5, .5, -.5, .5]
                d.qpos[7:] = rng.uniform(-1e-5, 1e-5, m.nv-6)
                d.qvel[:6] = [.3, .2, -.3, 8., 3., 4.]
                d.qvel[6:] = rng.uniform(-.02, .02, m.nv-6)
                if name == "harp":
                    # Exercise both stops, different active sets and release.
                    d.qpos[7:14] = np.linspace(-.0002, .181, 7)
                ref = mj.MjData(m)
                ref.qpos[:] = d.qpos
                ref.qvel[:] = d.qvel
                for i in range(5):
                    d.qfrc_applied[:6] = [.1, .03, .1, .001, -.008, .05]
                    d.qfrc_applied[6:] = rng.uniform(-.0001, .0001, m.nv-6)
                    if m.nflex:
                        d.joint("string0_14_down").qfrc_applied[0] = .04
                    elif name == "harp":
                        d.qfrc_applied[6:13] = np.where((i+np.arange(7))%5<2, 1.65, -.03)
                        d.qfrc_applied[13:] = rng.uniform(-.04, .04, 47)
                    else:
                        d.qfrc_applied[6:] = rng.uniform(-.1, .1, m.nv-6)
                    ref.qfrc_applied[:] = d.qfrc_applied
                    ticks = round(.01/m.opt.timestep)
                    scene.step(ticks)
                    mj.mj_step(m, ref, nstep=ticks)
                    self.assertEqual(scene.last_fast_steps, ticks-1)
                    self.check_state(d, ref)

    def test_internal_contacts(self):
        for name in STRINGS:
            scene = Instrument(name, preview=True)
            m, d = scene.model, scene.data
            for i in range(4):
                with self.subTest(name=name, course=i):
                    mj.mj_resetData(m, d)
                    ref = mj.MjData(m)
                    ref.joint(f"string{i}_14_down").qfrc_applied[0] = 10.
                    d.qfrc_applied[:] = ref.qfrc_applied
                    # Independently find the first nonzero constraint force.
                    for tick in range(1,round(.01/m.opt.timestep)+1):
                        mj.mj_step(m, ref)
                        if ref.ncon and np.linalg.norm(ref.qfrc_constraint)>1e-6:
                            break
                    self.assertGreater(ref.ncon, 0)
                    scene.step(tick)
                    if not TWO_CONTACTS:
                        self.assertEqual(scene.last_fast_steps, 0)
                    else:
                        self.assertGreater(scene.last_fast_steps, 0)
                    self.assertLess(scene.last_fast_steps, tick-1)
                    self.assertEqual(ref.ncon, d.ncon)
                    np.testing.assert_allclose(d.qfrc_constraint,ref.qfrc_constraint,
                                               atol=2e-7, rtol=1e-6)
                    self.check_state(d, ref)
                    scene.step(20)
                    mj.mj_step(m, ref, nstep=20)
                    self.assertEqual(scene.last_fast_steps, 0)
                    self.check_state(d, ref, 1e-8, 1e-5)

    def test_snare_wires(self):
        # The strainer holds the wires on the head. Strokes throw them off and they land again.
        scene = Instrument("snare_drum")
        m, d = scene.model, scene.data
        d.qvel[:6] = [.3, .2, -.3, 8., 3., 4.]
        ref = mj.MjData(m)
        ref.qvel[:] = d.qvel
        touching = []
        for tick in range(400):
            speed = {40: .2, 100: 2., 180: -3., 300: .6}.get(tick, 0.)
            for data in (d, ref):
                data.joint("head").qvel[0] += speed
            scene.step(20)
            mj.mj_step(m, ref, nstep=20)
            self.assertEqual(scene.last_fast_steps, 19)
            self.check_state(d, ref, 1e-9, 1e-6)
            self.assertEqual(d.ncon, ref.ncon)
            np.testing.assert_allclose(d.qfrc_constraint, ref.qfrc_constraint, atol=1e-5, rtol=1e-6)
            touching.append(ref.ncon)
        self.assertGreater(np.count_nonzero(np.diff(touching)), 10)
        self.assertTrue(all(touching[:40]))

    def check_board(self, d, ref):
        self.check_state(d, ref, 1e-8, 1e-5)
        self.assertEqual(d.ncon, ref.ncon)
        for c, target in zip(d.contact, ref.contact, strict=True):
            for attr in ("geom", "flex", "elem"):
                np.testing.assert_array_equal(getattr(c, attr), getattr(target, attr))
        np.testing.assert_allclose(d.qfrc_constraint, ref.qfrc_constraint, atol=1e-5, rtol=0.)

    def board_controls(self, m, state):
        # Sample derived quantities together at the last pre-integration
        # instant. Subtract the body velocity at the bow, since the audio
        # solver accounts for string vibration in its own friction law.
        x = state.flexvert_xpos[29:58]
        axis = x[28]-x[0]
        axis /= np.linalg.norm(axis)
        motion = np.zeros(6)
        mj.mj_objectVelocity(m, state, mj.mjtObj.mjOBJ_BODY, 1, motion, 0)
        side = state.xaxis[m.joint("string1_25_side").id]
        speed = side @ (motion[3:]+np.cross(motion[:3], x[25]-state.xipos[1]))
        force = state.joint("string1_14_down").qfrc_applied[0]
        return np.array([.21-speed, axis@(x[28]-x[25]), axis@(x[14]-x[0]), force])

    def board_audio(self, name, controls):
        synth = AcousticInstrument(**voice(name))
        frames = []
        for speed, bow_point, stop, force in controls:
            fingers = [FingerContact(1, stop, force)] if force else []
            bow = [BowContact(1, speed, .31, bow_point)]
            frames.append(synth.step(dt=.01, bow_contacts=bow, finger_contacts=fingers))
        return np.concatenate(frames)

    def test_board_pressure(self):
        # The double bass bounces clear several times before it settles.
        for name in STRINGS:
            with self.subTest(name=name):
                scene = Instrument(name, preview=True)
                m, d = scene.model, scene.data
                ref = mj.MjData(m)
                ticks = round(.01/m.opt.timestep)
                paired = False
                history = []
                for block in range(14):
                    for state in (d, ref):
                        state.joint("string1_14_down").qfrc_applied[0] = 7. if block < 11 else 0.
                    scene.step(ticks)
                    mj.mj_step(m, ref, nstep=ticks)
                    self.check_board(d, ref)
                    if block == 0:
                        initial = d.qpos.copy(), d.qvel.copy()
                    paired |= d.ncon == 2 and scene.last_fast_steps == ticks-1
                    controls = [self.board_controls(m, state) for state in (d, ref)]
                    np.testing.assert_allclose(controls[0][1:], controls[1][1:], atol=1e-9, rtol=0.)
                    self.assertLess(abs(controls[0][0]-controls[1][0]), 1e-7)
                    history.append(controls)
                # Stick-slip onset can diverge for speed changes of 1e-10 m/s.
                # Compare level and strongest frequency at full precision.
                tracks = np.array(history).transpose(1, 0, 2)
                raw = [self.board_audio(name, track) for track in tracks]
                rms = np.sqrt(np.mean(np.square(raw), axis=1))
                self.assertGreater(min(rms), 0.)
                self.assertLess(abs(20*np.log10(rms[0]/rms[1])), .5)
                peak = np.argmax(abs(np.fft.rfft(raw, n=48000)), axis=1)
                self.assertLessEqual(abs(peak[0]-peak[1]), 2)
                # Also compare samples at a common 1 um and 1 um/s sensor resolution.
                signal, target = [self.board_audio(name, track.round(6)) for track in tracks]
                self.assertGreater(np.linalg.norm(target), 0.)
                # The bow speeds differ by about 1e-9 between solvers. Violin friction can turn
                # that into a slip that starts slightly earlier, which moves the audio by 1e-6.
                limit = 1e-5 if name == "violin" else 1e-6
                self.assertLess(np.linalg.norm(signal-target)/np.linalg.norm(target), limit)
                self.assertEqual(paired, TWO_CONTACTS)
                self.assertEqual(d.ncon, 0)
                mj.mj_resetData(m, d)
                d.joint("string1_14_down").qfrc_applied[0] = 7.
                scene.step(ticks)
                np.testing.assert_array_equal(d.qpos, initial[0])
                np.testing.assert_array_equal(d.qvel, initial[1])

    def test_changing_contact(self):
        # Changing side load and free-root rotation exercise the friction
        # solve. A second simultaneous stop must reach the full solver.
        for name, second in (("violin", False), ("cello", False), ("violin", True)):
            with self.subTest(name=name, second=second):
                scene = Instrument(name)
                m, d = scene.model, scene.data
                ref = mj.MjData(m)
                for state in (d, ref):
                    state.qpos[3:7] = [.5, .5, -.5, .5]
                    state.qvel[:6] = [.1, .2, -.1, .9, -.3, 3.]
                down = m.joint("string1_14_down").dofadr[0]
                other = m.joint("string0_14_down").dofadr[0]
                for block in range(12):
                    loads = np.zeros((round(.005/m.opt.timestep), m.nv))
                    if block < 8:
                        loads[:, down] = 7.
                    if second and block >= 3:
                        loads[:, other] = 10.
                    elif 3 <= block <= 6:
                        loads[:, down+1] = np.sin(480*m.opt.timestep*(np.arange(len(loads))+block*len(loads)))
                    scene.replay(loads)
                    for row in loads:
                        ref.qfrc_applied[:] = row
                        mj.mj_step(m, ref)
                    self.check_board(d, ref)
                    np.testing.assert_array_equal(d.qfrc_applied, loads[-1])
                    if second and block == 7:
                        self.assertEqual(d.ncon, 4 if TWO_CONTACTS else 2)
                        self.assertEqual(scene.last_fast_steps, 0)

    def test_mallet(self):
        scene = Instrument("glockenspiel", preview=True)
        m, d = scene.model, scene.data
        for bar in range(32):
            mj.mj_resetData(m, d)
            mj.mj_forward(m, d)
            spec = om.get("glockenspiel").spec()
            spec.option.gravity[:] = 0.
            tip = d.site(f"strike{bar}").xpos + [0., 0., .0103]
            mallet = spec.worldbody.add_body(name="mallet", pos=tip)
            mallet.add_joint(type=mj.mjtJoint.mjJNT_SLIDE, axis=[0.,0.,-1.])
            mallet.add_geom(type=mj.mjtGeom.mjGEOM_SPHERE, size=[.01,0.,0.], mass=.025)
            ref = spec.compile()
            state = mj.MjData(ref)
            state.qvel[-1] = 1.
            loads = np.empty((480, m.nv))
            for row in loads:
                mj.mj_step(ref, state)
                row[:] = state.qfrc_constraint[:-1]
            self.assertLess(state.qvel[-1], 0.)
            self.assertGreater(np.max(loads[:,6+bar]), 0.)
            scene.replay(loads)
            self.assertEqual(scene.last_fast_steps, len(loads)-1)
            np.testing.assert_allclose(d.qpos, state.qpos[:-1], atol=1e-11, rtol=0.)
            np.testing.assert_allclose(d.qvel, state.qvel[:-1], atol=1e-10, rtol=0.)

    def check_harp_audio(self, m, course, reference, accelerated):
        # Use the observed shape immediately before probe release, then
        # compare the resulting waveforms without normalizing either one.
        joint = f"pluck{course}"
        index = m.joint(joint).id - m.joint("pluck24").id
        audio = []
        for state in (reference, accelerated):
            synth = AcousticInstrument("harp", radiation="listening")
            contact = HarpContact(index, state.joint(joint).qpos[0])
            synth.step(dt=.013, harp_contacts=[contact])
            audio.append(synth.step(dt=.5))
        level = np.linalg.norm(audio[0])
        self.assertGreater(level, 0.)
        self.assertLess(np.linalg.norm(audio[0]-audio[1])/level, 1e-6)

    def test_pluck(self):
        scene = Instrument("harp", preview=True)
        m, d = scene.model, scene.data
        for course in (24,62,103):
            name = f"string{course}"
            mj.mj_resetData(m, d)
            mj.mj_forward(m, d)
            pos = d.site(name+"_touch").xpos - [0., .004+m.geom(name).size[0], 0.]
            spec = om.get("harp").spec()
            spec.option.gravity[:] = 0.
            probe = spec.worldbody.add_body(mocap=True, pos=pos)
            probe.add_geom(type=mj.mjtGeom.mjGEOM_SPHERE, size=[.004,0.,0.], mass=.005)
            ref = spec.compile()
            state = mj.MjData(ref)
            peak = 0.
            for block in range(31):
                loads = np.empty((100, m.nv))
                for k,row in enumerate(loads):
                    tick = 100*block+k
                    shift = .00045*(1.-np.cos(np.pi*min(1.,tick/1200))) if tick<1300 else -.01
                    state.mocap_pos[0,1] = pos[1]+shift
                    mj.mj_step(ref, state)
                    # Replay only external loads. The seven limits and
                    # their reactions are solved internally in both runs.
                    row[:] = state.qfrc_constraint
                    for j in range(state.nefc):
                        if state.efc_type[j] == mj.mjtConstraint.mjCNSTR_LIMIT_JOINT:
                            axis = ref.jnt_dofadr[state.efc_id[j]]
                            row[axis] -= state.efc_J[state.efc_J_rowadr[j]]*state.efc_force[j]
                peak = max(peak, np.max(abs(loads[:,1])))
                scene.replay(loads)
                self.check_state(d, state, 5e-7, 3e-4)
                if block == 12:
                    self.check_harp_audio(m, course, state, d)
            self.assertGreater(peak, .1)
            self.assertEqual(state.ncon, 0)

    def test_fallback(self):
        a = Instrument("violin")
        m, d = a.model, a.data
        ref = mj.MjData(m)
        ref.xfrc_applied[1,0] = d.xfrc_applied[1,0] = 12.
        a.step(90)
        mj.mj_step(m, ref, nstep=90)
        self.assertEqual(a.last_fast_steps, 0)
        self.check_state(d, ref)
        with self.assertRaises(ValueError):
            a.step(0)
        for invalid in (np.zeros((2,7)), np.full((1,m.nv), np.nan), []):
            with self.assertRaises(ValueError):
                a.replay(invalid)
        m.tendon_stiffness[0] *= 1.1
        with self.assertRaises(ValueError):
            bands(m)

    def test_intermediate_violin(self):
        with self.assertRaises(ValueError):
            Instrument("oboe", intermediate_strings=True)
        violin = Instrument("violin", intermediate_strings=True)
        m, d = violin.model, violin.data
        self.assertEqual(m.nv, 6+132)
        self.assertEqual(m.opt.timestep, .0002)
        self.assertLess(m.opt.gravity[2], 0.)
        # The coarser violin uses MuJoCo even in a contact-free block.
        ref = mj.MjData(m)
        violin.step(50)
        mj.mj_step(m, ref, nstep=50)
        self.assertEqual(violin.last_fast_steps, 0)
        self.check_state(d, ref)
        loads = np.zeros((50, m.nv))
        loads[:, m.joint("string1_8_down").dofadr[0]] = np.linspace(0., 7., len(loads))
        violin.replay(loads)
        for row in loads:
            ref.qfrc_applied[:] = row
            mj.mj_step(m, ref)
        self.check_state(d, ref)
        self.assertGreater(d.ncon, 0)

    def test_intermediate_ensemble(self):
        players = {"first": "violin", "second": "violin", "alto": "viola",
                   "cello": "cello", "bass": "double_bass", "wind": "oboe"}
        with self.assertRaises(ValueError):
            Orchestra({"first": "violin"}, dt=.0003, intermediate_strings=True)
        with Orchestra(players, preview=True, intermediate_strings=True) as group:
            self.assertEqual(group.counts, {"first": 50, "second": 50, "alto": 50,
                                            "cello": 50, "bass": 50, "wind": 80})
            group.instruments["first"].data.joint("string1_8_side").qvel[0] = .01
            group.step()
            for scene in group.instruments.values():
                self.assertAlmostEqual(scene.data.time, .01)
                np.testing.assert_array_equal(scene.model.opt.gravity, 0.)
            self.assertFalse(np.array_equal(group.instruments["first"].data.qpos,
                                            group.instruments["second"].data.qpos))
            for key in players.keys() - {"wind"}:
                self.assertEqual(group.instruments[key].last_fast_steps, 0)
                self.assertEqual(group.instruments[key].model.nv, 138)

    def test_orchestra(self):
        with self.assertRaises(ValueError):
            Orchestra({"keys":"piano"}, dt=.0003)
        with Orchestra(preview=True, workers=4) as group:
            self.assertEqual(set(group.instruments), {n for n in om.names() if om.get(n).family != "bow"})
            for scene in group.instruments.values():
                scene.data.qvel[6] = .01
            group.step()
            for name,scene in group.instruments.items():
                self.assertAlmostEqual(scene.data.time, .01)
                ref = mj.MjData(scene.model)
                ref.qvel[6] = .01
                mj.mj_step(scene.model, ref, nstep=group.counts[name])
                self.check_state(scene.data, ref)
