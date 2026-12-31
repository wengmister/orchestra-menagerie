# What a hand can touch

[The contact test](../tests/test_touch.py) samples the visible surfaces of 29 catalog models
(25 instruments and four bows) and all five full-key woodwind variants. It puts a sphere of 7.5 mm radius at each sample and checks
for contact within 2 mm of the surface. A moving finger also pushes selected parts with 2 N.
The test uses rigid strings to isolate the body of each bowed instrument. For flexible strings,
see the [bowed string tests](modeling/bowed_strings.md#construction-and-checks).

Recheck recorded grips against the new geometry, especially around pegs, valves and keywork.
A pose that once passed through a decorative part can now start in collision.

MuJoCo uses two bit masks to decide which shapes can collide. Most solid parts use
`contype=2` and `conaffinity=1`. They meet hands, bows and floors with MuJoCo's
default masks and ignore each other. The snare wires have a separate contact with the resonant head.
Hidden convex parts in group 3 support thin skins such as the trumpet bell. Its mouth stays open.

## Parts that became solid

Up to version 0.1.0 many parts were only drawn, and robot fingers went through them. "In reach" means that a hand
can get there while holding or playing. The next section lists details that remain visual.

| Instrument | Drawn without contact before | In reach |
| --- | --- | --- |
| Trumpet | Tubing of the three valves | Yes, under the left hand |
| | Bell between tube and rim, back of the cup | Yes |
| Tuba | Tubing of the four valves, inner tubes and upper bow | Yes, around both hands |
| | Bell between tube and rim, back of the cup | Yes, for the right arm and the left hand |
| Trombones | Bell between tuning bow and rim | Yes, the slide hand passes it |
| | Back of the cup | Yes |
| French horn | Back of the cup | Yes |
| Violin, viola | Pegs, scroll | Yes, for the left hand in first position |
| | Outline of the body with corners and edges, tailpiece | Yes, in high positions |
| Cello, double bass | The same parts | Yes, except the scroll and pegs while playing |
| Bows | None | |
| Snare drum, bass drum, timpani | Tension screws, on timpani also the rods | Seldom, at the rim |
| Cymbal | None that a finger sinks into, only fine rings | |
| Glockenspiel | Case handle, mounts and latches | Yes, when carrying it |
| Flute, piccolo | Lip plate, hinge posts and pins, long rods, side and foot keys | Yes |
| Oboe, clarinets, English horn | Hinge posts and pins, long rods, side and low keys, ferrules, bell ring | Yes |
| Bassoons | The same, long rod and pads on the long joint, collars, boot | Yes, for both thumbs and palms |
| Full-key woodwinds | Arms, pads and pins of the added keys | Yes, between the touches |
| Saxophone, low clarinets | The same, key guards, ribs and braces | Yes |

Supply a stick or mallet when simulating a percussion strike.

## Parts that are still only drawn

| Part | In reach | Why it has no contact |
| --- | --- | --- |
| Violin family: string ends between nut and peg, bridge and tailpiece | Yes | They are strings of 0.3 to 3 mm. The played length has its own contact |
| Flute with full keys: pad of the low C key | Yes | It would stop the finger on the low C sharp key beside it |
| Sound hole inlays, edges of bowed instruments, glockenspiel trim and cymbal hoop lines | Yes | The solid parts underneath stop the finger |
| Piano, celesta and harp decoration | Partly | The fingertip sweep excludes these three models |

`--plain` leaves out the skins and inlays. It keeps every contact.

## Names that changed

Code that looks up parts by name, or by "no name and group 2", has to be checked. All parts below had no name, no contact and
group 2 before. Now they have a name, `contype=2`, `conaffinity=1` and group 0. A `*` stands for a number.

| Instrument | New names |
| --- | --- |
| Trumpet | `loop0*`, `loop1*`, `loop2_0`, `loop2_1` for the tubing of the valves |
| | `slide_leg*`, `slide_crook*`, `ring*`, `ring_stem`, `ring_post` on the new body `third_slide`, `saddle*` |
| Tuba | `loop*`, `arch*` for the upper bow, `inner*` for the inner tubes |
| Violin, viola, cello, double bass | `peg0` to `peg3`, `scroll`, `tailpiece` |
| Snare drum, bass drum, timpani | `head_screw*`, `resonant_screw*`, on timpani `tension*` |
| Glockenspiel | `handle`, `handle_mount*`, `latch*` |
| All woodwinds | `bell_ring*`, `post*`, `pin*`, `ferrule*`, `rod*`, `rod_foot*`, `side_key*`, `side_arm*`, `low_rod*`, `low_pad*`, `low_pearl*`, `low_arm*`, `low_key*` |
| Flute, piccolo | `lip_plate*` |
| Bassoons | `long_rod*`, `long_arm*`, `long_pad*`, `collar*`, `boot`, `bridge` |
| Saxophone, low clarinets | `guard*`, `rib*`, `bridge`, `neck_brace` |
| Full-key woodwinds | `pin*`, `chimney*`, `arm*` and `pad*` are solid except `pad11` of the flute |

- **Replaced.** On the violin family the hidden shapes `body0` to `body8` replace the ellipsoids `upper`, `waist` and `lower`.
- **New hidden shapes** in group 3: `bell*` on trumpet, tuba and trombones, `cup_contact` on all brass.
- **Named, still without contact:** `soundhole*`, `nut_end*` and `tail_end*` on the violin family. They stay in group 2.
- **One more joint.** The trumpet has `slide` after `valve0` to `valve2`. States and force vectors have one more entry.
