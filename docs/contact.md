# What a hand can touch

[The contact test](../tests/test_touch.py) samples the visible surfaces of 29 catalog models
(25 instruments and four bows) and all five full-key woodwind variants. It puts a sphere of 7.5 mm radius at each sample and checks
for contact within 2 mm of the surface. A moving finger also pushes selected parts with 2 N.
The test uses rigid strings to isolate the body of each bowed instrument. For flexible strings,
see the [bowed string tests](modeling/bowed_strings.md#construction-and-checks).

Check recorded grips against the current geometry, especially around pegs, valves and keywork.
Even small parts such as key posts and tuning pegs stop a finger.
The [glossary](glossary.md) explains the names of the parts.

MuJoCo uses two bit masks to decide which shapes can collide. Most solid parts use
`contype=2` and `conaffinity=1`. They meet hands, bows and floors with MuJoCo's
default masks and ignore each other. The snare wires have a separate contact with the resonant (lower) head.
Hidden convex parts in group 3 support thin skins such as the trumpet bell. Its mouth stays open.

## Solid parts around the controls

Buttons, keys, strings, bow hair and striking surfaces all have contact. So do the parts below.
"In reach" means that a hand can get there while holding or playing.

| Instrument | Parts with contact | In reach |
| --- | --- | --- |
| Trumpet | Tubing of the three valves | Yes, under the left hand |
| | Bell between tube and rim, back of the mouthpiece cup | Yes |
| Tuba | Tubing of the four valves, inner tubes and upper U-bend | Yes, around both hands |
| | Bell between tube and rim, back of the mouthpiece cup | Yes, for the right arm and the left hand |
| Trombones | Bell between tuning slide and rim | Yes, the slide hand passes it |
| | Back of the mouthpiece cup | Yes |
| French horn | Back of the mouthpiece cup | Yes |
| Violin, viola | Pegs, scroll | Yes, when the left hand plays next to the nut |
| | Outline of the body with corners and edges, tailpiece | Yes, when it plays near the body |
| Cello, double bass | The same parts | Yes, except the scroll and pegs while playing |
| Snare drum, bass drum, timpani | Tension screws, on timpani also the rods | Seldom, at the rim |
| Glockenspiel | Case handle, mounts and latches | Yes, when carrying it |
| Flute, piccolo | Lip plate, hinge posts and pins, long rods, side keys, on the flute also the foot keys | Yes |
| Oboe, clarinets, English horn | Hinge posts and pins, long rods, side and low keys, rings around the joints (ferrules), bell ring | Yes |
| Bassoons | The same, rod and pads on the long joint, rings around it (collars), bottom section (boot) | Yes, for both thumbs and palms |
| Full-key woodwinds | Arms, pads and pins of the added keys | Yes, between the places to press |
| Saxophone, low clarinets | The same as the oboe, key guards, ribs and braces | Yes |

Supply a stick or mallet when simulating a percussion strike.

## Parts that are only drawn

| Part | In reach | Why it has no contact |
| --- | --- | --- |
| Violin family: string ends from nut to peg and from bridge to tailpiece | Yes | They are strings of 0.3 to 3 mm. The played length has its own contact |
| Flute with full keys: pad of the low C key | Yes | It would stop the finger on the low C sharp key beside it |
| Sound hole inlays, edges of bowed instruments, glockenspiel trim and cymbal hoop lines | Yes | The solid parts underneath stop the finger |
| Piano, celesta and harp decoration | Partly | The fingertip sweep excludes these three models |

`--plain` leaves out the skins and inlays. It keeps every contact.

## Part names

Use these names to find out what a finger touched. The geoms have `contype=2`, `conaffinity=1` and group 0.
A `*` stands for any ending, such as `3`, `_1` or nothing at all.

| Instrument | Names |
| --- | --- |
| Trumpet | `loop0*`, `loop1*`, `loop2_0`, `loop2_1` for the tubing of the valves |
| | `slide_leg*`, `slide_crook*`, `ring*`, `ring_stem`, `ring_post` on the body `third_slide`, `saddle*` |
| Tuba | `loop*`, `arch*` for the upper U-bend, `inner*` for the inner tubes |
| Violin, viola, cello, double bass | `peg0` to `peg3`, `scroll`, `tailpiece` |
| Snare drum, bass drum | `head_screw*`, `resonant_screw*` |
| Timpani | `head_screw*`, `tension*` |
| Glockenspiel | `handle`, `handle_mount*`, `latch*` |
| All woodwinds | `bell_ring*`, `post*`, `pin*`, `ferrule*`, `rod*`, `rod_foot*`, `side_key*`, `side_arm*` |
| All woodwinds except piccolo | `low_rod*`, `low_pad*`, `low_pearl*`, `low_arm*` |
| Oboe, English horn, E-flat and B-flat clarinet | `low_key*` |
| Flute, piccolo | `lip_plate*` |
| Bassoons | `long_rod*`, `long_arm*`, `long_pad*`, `collar*`, `boot`, `bridge` |
| Saxophone, bass clarinet, contrabass clarinet | `guard*`, `rib*`, `bridge` |
| Contrabass clarinet | `neck_brace` |
| Full-key woodwinds | `pin*`, `chimney*`, `arm*` and `pad*` are solid except `pad11` of the flute |

Some contact shapes are hidden in group 3. They are `body0` to `body8` on the violin family, `bell*` on trumpet,
tuba and trombones, and `cup_contact` on all brass. On the violin family, `soundhole*`, `nut_end*` and `tail_end*`
are visual parts in group 2 without contact.
