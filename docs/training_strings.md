# Strings for training

The full models of the violin, viola, cello and double bass use steps of 1 to 6.25 µs.
The training variant uses two sprung pieces per string and steps at 1 ms. It supports
contact with a finger and bow. The [glossary](glossary.md#strings-and-bows) explains the music
terms. See the [limits](#limits) before transferring a result
to the full instrument.

If the strings have to stretch lengthwise, use the [intermediate strings](mechanics.md#choosing-bowed-strings).
They run at 0.2 ms steps on all four instruments.
The [string model comparison](violin_transfer.md) compares both variants with the full violin.

```sh
python -m orchestra_menagerie.generator --training-strings --out variants          # all four
python -m orchestra_menagerie.generator --training-strings --model cello --fixed --out variants
```

```python
import mujoco
from orchestra_menagerie.generator import xml

spec = mujoco.MjSpec.from_string(xml("cello", fixed=True, training_strings=True))
```

| | Full strings | Training strings |
| --- | ---: | ---: |
| Step | 1 to 6.25 µs | 1 ms |
| Coordinates of the strings | 324 | 16 |
| CPU time for 10 ms, one core | 110 to 740 ms, violin slowest | 0.1 ms |
| MuJoCo Warp, 2,048 parallel simulations | not tried | 4.2 to 4.5 million steps/s |

Each simulation includes one fingertip and a guided bow. The CPU measurements
use an Intel Core Ultra 9 285K. MuJoCo Warp runs many independent copies on the
GPU, here an RTX 5080. The reported rate totals the steps across all copies.
A scene with robot hands is slower.

## How it works

Each string is two straight pieces on damped springs that move down and sideways. They touch hands and
bows only. All values come from the [catalog](../orchestra_menagerie/catalog.json) and the
[string data](../orchestra_menagerie/strings.json).

- **The stopped piece** covers the fingerboard and stays parallel to it. A joint limit halts it at board
  height. The force that closes the gap is nearly the same along the string, because the gap grows while
  the string gets softer. One spring therefore serves all stops. It has the mean closing force and mean
  gap over the semitones up to the pitch of the next string. That is seven semitones, or five on the double bass.
- **The bowed piece** runs from the end of the fingerboard to the bridge. Its spring has the point
  stiffness of the real string halfway along.
- **The contact surface of the bowed piece** is hidden and thicker than the string, with its crest at the same
  height. With the real thickness, a hard stroke pushed the hair through the string. The radius is a
  quarter of the distance between strings at the bridge.
- **Mass.** The pieces weigh as much as the string. Light ones get extra inertia on their joints so that
  a 1 ms step resolves the spring.

## Read a stopped note

A finger stops a string by pressing it onto the fingerboard. This shortens the vibrating part.

| Element | Meaning |
| --- | --- |
| Geom `string1_stopped` | Touches the finger |
| Geom `string1_bowed` | Touches the bow |
| Joint `string1_stopped_down` | At the upper end of its range when the string is on the board |
| Stiffness × upper range of that joint | Force that closes the gap |

The string is on the board when the finger presses down harder than the closing force. The rest of its force is
on the board. Judge every finger by its own force. The piece moves as a whole, so one firm finger
also brings the string to the board under a light one.

## Agreement with the full strings

Both versions received the same probes, finger and bow. Ranges cover the four strings. Errors are training
against full. Run `python benchmarks/training_strings.py` for all tables. It takes one to three minutes.

| | Violin | Viola | Cello | Double bass |
| --- | ---: | ---: | ---: | ---: |
| **Force that brings the string to the board** | | | | |
| Full strings, 2 to 7 semitones | 1.5 to 2.2 N | 1.5 to 2.9 N | 2.2 to 4.1 N | 4.4 to 6.9 N |
| Error at 1 semitone | −18 to +4% | −18 to +1% | −18 to −4% | −22 to +6% |
| Error at 2 to 7 semitones | −4 to +7% | −3 to +6% | −2 to +8% | −5 to +12% |
| Error at 12 semitones | −18 to −12% | −18 to −16% | −14 to −11% | −12 to +1% |
| **Height of the fingertip** | | | | |
| String on the board, 2 to 7 semitones | −0.2 to 0 mm | −0.2 to 0 mm | −0.2 to 0 mm | −0.3 to +0.1 mm |
| First touch, 1 semitone | +0.7 to +1.0 mm | +1.0 to +1.1 mm | +1.1 to +1.3 mm | +0.8 to +1.1 mm |
| First touch, 7 semitones | −0.8 to −0.6 mm | −0.9 to −0.8 mm | −1.1 to −1.0 mm | −2.0 to −1.4 mm |
| **Stiffness of the bowed piece** | | | | |
| Halfway, down | −9 to −8% | −4 to −3% | −6 to −5% | −6 to −5% |
| Halfway, sideways | −7 to −6% | −1% | −3% | −4 to −3% |
| A quarter of the way from the board | +32 to +36% | +37 to +42% | +37 to +41% | +34 to +44% |
| A quarter of the way from the bridge | −60 to −58% | −53 to −51% | −60 to −59% | −52 to −48% |

Halfway means 27, 35, 55 and 105 mm from the bridge.

In a second test a fingertip held 2 or 7 semitones with 1.5 times the closing force while the bow moved back and forth
at up to 0.4 m/s.

| | Hair force | Time with hair on the string | Force on the board |
| --- | ---: | ---: | ---: |
| Violin, full | 0.91 to 0.97 N | 94 to 99% | 0.9 to 1.2 N |
| Violin, training | 0.93 to 0.97 N | 69 to 76% | 0.7 to 1.0 N |
| Viola, full | 1.05 to 1.16 N | 92 to 99% | 0.8 to 1.6 N |
| Viola, training | 1.09 to 1.17 N | 74 to 82% | 0.7 to 1.4 N |
| Cello, full | 1.85 to 1.96 N | 68 to 96% | 1.3 to 2.4 N |
| Cello, training | 1.90 to 1.97 N | 78 to 85% | 1.1 to 2.1 N |
| Double bass, full | 2.82 to 3.06 N | 56 to 88% | 2.7 to 4.4 N |
| Double bass, training | 2.95 to 2.97 N | 84 to 85% | 1.8 to 3.6 N |

Every run was stable. The stopped strings stayed on the board, except on the full double bass, where they
lifted off for up to 8% of the time. With 2.5 times the bow force, or after a 5 mm drop, the hair stayed on top
of all 16 strings in both versions.

In MuJoCo Warp 4.0.1 all four load and step. After 0.6 s of finger and bow the positions were within
0.001 mm of the CPU.

## Limits

- **A string slips out from under a finger at a different point than a full string.** The stopped piece is straight and
  stiff, while a full string bends and stretches around the fingertip. We pulled a pressing fingertip sideways
  2 semitones above the open string and noted when the string first left the board.

  | Force, times the closing force | 1.5, full | 1.5, training | 3, full | 3, training |
  | --- | ---: | ---: | ---: | ---: |
  | Violin | 1.6 to 2.7 mm | 0.9 to 1.1 mm | 0.6 to 2.7 mm | 1.8 to 2.1 mm |
  | Viola | 0.6 to 2.0 mm | 1.2 to 1.3 mm | 0.2 to 1.6 mm | 2.3 mm |
  | Cello | 0.5 to 2.3 mm | 1.5 to 1.6 mm | 0.1 to 2.4 mm | 2.8 to 3.0 mm |
  | Double bass | 0.2 to 0.3 mm | 1.5 to 1.8 mm | 0 to 1.4 mm | 2.8 to 3.4 mm |

  The training string held on longer in 22 of 32 cases. Repeat the contact test on
  the full instrument before relying on the measured slip threshold.
- **Two fingers on one string share the gap.** On the full string each has to press it down.
- **The resting string is level with the board.** A finger meets it too early near the nut and too late high up.
- **The bowed piece ignores the finger.** A stopped note does not lower the string under the bow.
- **Bow between the fingerboard and the bridge.** There is no string at bow height above the board. Close to the
  bridge the piece is about half as stiff as the string.
- **The bow skips more on violin and viola.** Friction in the 1 ms contact throws the hair off for a few
  milliseconds at a time. The mean force is right. Average the hair force over a control step.
- **The strings do not vibrate.** Use the full instrument for free vibration and plucking.
