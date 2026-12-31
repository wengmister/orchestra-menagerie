"""What is drawn has to stop a hand. No player and no grip."""
import unittest

import mujoco as mj
import numpy as np

from orchestra_menagerie.keywork import KEYWORK, MAIN, key_names
from touch import FINGER, SINK, gaps, surface, with_finger
from helpers import MODELS, family, touches, xml

HELD = [name for name, p in MODELS.items() if p["family"] not in ("keyboard", "harp")]
# Parts that stay without contact, with the reason. Everything else that is drawn has to be solid.
STRINGS = "ends of the strings, too thin for a contact of their own at these steps"
OPEN = {
    **{name: {"nut_end": STRINGS, "tail_end": STRINGS} for name in family("bowed")},
    "flute": {"pad11": "pad of the low C key, which would stop the finger on the low C sharp key"},
}


def scene(name, **options):
    # One capsule per string. The flexible strings carry their contacts on a flex.
    if MODELS[name]["family"] == "bowed":
        options["rigid_strings"] = True
    return mj.MjSpec.from_string(xml(name, **options))


class Touch(unittest.TestCase):
    def check(self, name, qpos=None, **options):
        exempt = tuple(OPEN.get(name, ()))
        found = {part: share for _, part, share in gaps(scene(name, **options), qpos).values()
                 if not (exempt and part.startswith(exempt))}
        self.assertEqual(found, {})

    def test_every_drawn_part_stops_a_fingertip(self):
        for name in HELD:
            with self.subTest(model=name):
                self.check(name)

    def test_plain_keeps_contacts(self):
        def contacts(spec):
            return [(g.name, g.contype, g.conaffinity) for g in spec.geoms if g.contype or g.conaffinity]

        for name in HELD:
            for full in ([False, True] if name in KEYWORK else [False]):
                with self.subTest(model=name, full_keys=full):
                    normal = scene(name, full_keys=full)
                    plain = scene(name, full_keys=full, decoration=False)
                    self.assertEqual(contacts(plain), contacts(normal))

    def test_variants(self):
        for name in KEYWORK:
            with self.subTest(model=name, variant="full keys"):
                self.check(name, full_keys=True)
        with self.subTest(model="trumpet", variant="slide out"):
            self.check("trumpet", dict(slide=.035))
        with self.subTest(model="trumpet", variant="ring below"):
            self.check("trumpet", ring=(-70, -113, 23))
        for name in family("slide"):
            with self.subTest(model=name, variant="slide out"):
                self.check(name, dict(slide=.4))

    def test_the_test_sees_a_missing_contact(self):
        spec = scene("trumpet")
        # Neighbouring pipes can mask a missing short bend. Test an exposed tube.
        spec.geom("loop0").contype = spec.geom("loop0").conaffinity = 0
        self.assertEqual({part for _, part, _ in gaps(spec).values()}, {"loop0"})

    def test_valve_loops_have_their_own_contact(self):
        for name in ("trumpet", "tuba"):
            m = scene(name).compile()
            loops = [m.geom(i) for i in range(m.ngeom) if m.geom(i).name.startswith("loop")]
            self.assertTrue(loops)
            for geom in loops:
                with self.subTest(model=name, part=geom.name):
                    self.assertEqual((geom.contype[0], geom.conaffinity[0]), (2, 1))

    def test_a_moving_finger_is_held(self):
        # Push with 2 N against the parts that robot hands went through.
        for name, parts in dict(trumpet=("loop0", "slide_leg0", "ring4"), bassoon=("long_rod1",), tuba=("loop2_2",),
                                violin=("peg1", "scroll", "tailpiece", "body3"), snare_drum=("head_screw0",),
                                glockenspiel=("handle", "latch0")).items():
            for part in parts:
                with self.subTest(model=name, part=part):
                    start, axis = self.approach(name, part)
                    spec = scene(name, fixed=True)
                    tip = spec.worldbody.add_body(name="tip", pos=start-.004*axis)
                    tip.add_joint(name="push", type=mj.mjtJoint.mjJNT_SLIDE, axis=axis, damping=5)
                    tip.add_geom(name="tip", type=mj.mjtGeom.mjGEOM_SPHERE, size=[FINGER, 0, 0], mass=.02)
                    m = spec.compile()
                    m.opt.gravity[:] = 0
                    d = mj.MjData(m)
                    d.joint("push").qfrc_applied[0] = 2.
                    mj.mj_step(m, d, nstep=round(.2/m.opt.timestep))
                    self.assertFalse(d.warning.number.any())
                    self.assertLess(d.joint("push").qpos[0], .004+SINK)
                    # The ring gives way with its slide, so the finger may end on the next segment.
                    targets = {"ring4", "ring5", "ring6"} if part == "ring4" else {part}
                    contacts = touches(m, d)
                    self.assertTrue(any(frozenset(("tip", other)) in contacts for other in targets),
                                    (targets, contacts))

    @staticmethod
    def approach(name, part):
        """Find a surface the whole fingertip can reach, including hidden collision meshes."""
        m, d = with_finger(scene(name))
        mj.mj_forward(m, d)
        g = m.geom(part).id
        turn = d.geom_xmat[g].reshape(3, 3)
        points, normals = surface(m, g)
        for i in np.argsort(np.linalg.norm(points, axis=1)):
            out = turn @ normals[i]
            start = d.geom_xpos[g] + turn @ points[i] + FINGER*out
            d.mocap_pos[0] = start-.0001*out
            mj.mj_forward(m, d)
            if frozenset(("finger", part)) not in touches(m, d):
                continue
            d.mocap_pos[0] = start+.004*out
            mj.mj_forward(m, d)
            if not any("finger" in pair for pair in touches(m, d)):
                return start, -out
        raise AssertionError(f"No free way to {part}")

    def test_fingers_reach_every_key(self):
        """Fingertips on the depressed touches must only touch the caps."""
        cases = [(name, {}, [("LT", *MAIN[:n]) for n in range(1, 7)]) for name in family("woodwind")]
        for name, data in KEYWORK.items():
            # Test each touch both alone and with other keys fully down.
            chords = [(key,) for key in key_names(name)]
            chords += [hole["tuned_with"] for hole in data["holes"]]
            cases.append((name, dict(full_keys=True), chords))
        for name, options, chords in cases:
            with self.subTest(model=name, **options):
                spec = scene(name, **options)
                names = key_names(name) if options else MAIN
                for i in range(len(names)):
                    tip = spec.worldbody.add_body(name=f"tip{i}", mocap=True)
                    tip.add_geom(name=f"tip{i}", type=mj.mjtGeom.mjGEOM_SPHERE, size=[FINGER, 0, 0])
                m = spec.compile()
                d = mj.MjData(m)
                joints = [m.joint(f"key{i}") for i in range(len(names))]
                for chord in chords:
                    d.mocap_pos[:] = [0, 0, 9]
                    down = np.isin(names, chord)
                    for joint, pressed in zip(joints, down):
                        d.qpos[joint.qposadr[0]] = pressed*joint.range[1]
                    mj.mj_forward(m, d)
                    for i in np.flatnonzero(down):
                        button = d.site(f"button{i}").xpos
                        d.mocap_pos[m.body(f"tip{i}").mocapid[0]] = button+[0, 0, np.sign(button[2])*(FINGER-.0002)]
                    mj.mj_forward(m, d)
                    contacts = touches(m, d)
                    for i in np.flatnonzero(down):
                        self.assertIn(frozenset((f"tip{i}", f"cap{i}")), contacts)
                    touched = {part for pair in contacts for part in pair}
                    self.assertEqual({part for part in touched if not part.startswith(("tip", "cap"))}, set())

    def test_instruments_do_not_touch_themselves(self):
        for name in HELD:
            with self.subTest(model=name):
                m = scene(name).compile()
                d = mj.MjData(m)
                resting = {frozenset(("coupler", "resonant"))} if name == "snare_drum" else set()
                for share in (0, .5, 1):
                    d.qpos[:] = m.qpos0
                    for j in np.flatnonzero(m.jnt_limited):
                        d.qpos[m.jnt_qposadr[j]] = share*m.jnt_range[j, 1]
                    mj.mj_forward(m, d)
                    self.assertLessEqual(touches(m, d), resting)


if __name__ == "__main__":
    unittest.main()
