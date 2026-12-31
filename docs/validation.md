# Model validation and limitations

The models combine published dimensions, measurements and estimates from several instruments.
You can use them to compare how different hands or controllers perform on the same task.
A force that works in simulation may be too small to move a real valve.

## What the tests check

| Question | How to check it | What the result tells you |
| --- | --- | --- |
| Can a hand move the mechanism? | [Press the buttons](../tests/test_valves.py), [move the slide](../tests/test_slide.py) or [play the keys](../tests/test_keyboards.py). | The controls move through their intended range under the test loads. |
| Does the instrument move as designed? | [Check the mass, gravity and joints](../tests/test_models.py) and [measure free vibration](../tests/test_percussion.py). | The simulation follows the chosen dimensions, masses and stiffnesses. |
| Does the faster solver reproduce MuJoCo? | [Compare motion under the same loads](../tests/test_mechanics.py). | The [reported differences](mechanics.md#agreement-with-mujoco) apply to those motions and solver settings. |
| Does the sound respond to the player? | [Play all 28 instruments](../tests/test_audio_api.py) and [change bow direction](../tests/test_audio_bowed.py). | The sound responds to changes in contact and playing conditions. |

To run the checks, follow the [test setup](../CONTRIBUTING.md#set-up). Most checks use the
same inputs as the models. Independent measurements are needed to estimate how closely a
particular instrument will match.

## Touch and sound

Can you tell how hard a player presses from the note alone? Once the valve reaches its stop,
pressing harder changes the force on the fingertip while the note stays the same.

After [setting up audio](audio.md#play-the-trumpet), run the [experiment](../benchmarks/valve_touch.py).
Add `--miss` to either command to repeat the stroke 50 mm to one side.

```sh
python benchmarks/valve_touch.py trumpet --out build/touch
python benchmarks/valve_touch.py tuba --out build/touch
```

A spring pushes a 10 g spherical probe down onto the first button. The instrument is fixed
upright. Gravity acts on the piston. The probe compensates for its own weight. A
[MuJoCo touch sensor](https://mujoco.readthedocs.io/en/stable/XMLreference.html#sensor-touch)
sums normal contact forces on the probe. Only the measured piston positions change the sound.
Breath pressure and free lip resonance stay fixed at 3700 Pa and 308 Hz for trumpet, 4100 Pa
and 103 Hz for tuba.

Each step lasts 600 ms including a 100 ms ramp. The CSV records the spring target relative to
the unpressed button, touch and travel every millisecond. The WAV adds 240 ms for the end of the
breath and decay. Each file has its own playback gain. The table shows mean force and travel
and the strongest frequency in the last 250 ms of each step, rounded from runs with MuJoCo
4.0.1 and 4.2.0.

| Action | Trumpet force | Travel | Peak | Tuba force | Travel | Peak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clear of the button | 0 N | 0 mm | 350 Hz | 0 N | 0 mm | 117 Hz |
| Touch lightly | 0.23 N | 0 mm | 350 Hz | 0.23 N | 0 mm | 117 Hz |
| Press partway | 0.99 N | 7.88 mm | 332 Hz | 1.96 N | 12.84 mm | 111 Hz |
| Reach the stop | 1.88 N | 16 mm | 320 Hz | 3.90 N | 25.8 mm | 107 Hz |
| Press harder | 2.83 N | 16 mm | 320 Hz | 4.88 N | 25.8 mm | 107 Hz |
| Release | 0 N | 0 mm | 350 Hz | 0 N | 0 mm | 117 Hz |

With `--miss`, both instruments keep their open tone throughout. The [test](../tests/test_valve_touch.py)
checks this control against the exported recordings. These results show what a controller can
observe in simulation. The probe measures a single force and has no skin or pressure map.

The sound model gradually lengthens the tube as the piston moves. In a real trumpet,
[Widholm and Campidell, p. 55](https://www.widholm.at/wp-content/uploads/2021/01/1996_Ventile.pdf#page=4)
found that the impulse response at half travel resembled a tube ending at the valve.
Use the partial press to test sensitivity to travel. A real half-pressed valve can sound quite different.

## Valves and levers

The trumpet's 16 mm travel comes from a measurement used to build the model. Getting the same
travel in a test checks the implementation. Finger force is a separate question. The following
readings come from other instruments and were not used to choose the springs.

| Control | Model | Reported force | Source |
| --- | ---: | ---: | --- |
| Trumpet piston, halfway down | 1.00 N | 0.98 N | [Modified Courtois, owner report](modeling/piston_valves.md#button-force) |
| Trumpet piston, fully down | 1.57 N | 2.75 N | [Yamaha student trumpet, owner report](modeling/piston_valves.md#button-force) |
| French horn lever, start of travel | 0.61 N | 2.0 N | [Arnolds and Sons single horn](modeling/rotary_valves.md#operating-model) |
| French horn lever, end of travel | 0.93 N | 2.5 N | [Same single horn](modeling/rotary_valves.md#operating-model) |

The simulated double horn takes roughly a third of the force reported for the single horn.
The reports describe different trumpets and give limited details about the tests. These comparisons
cannot supply a correction factor for a particular instrument. If finger strength affects
your result, compare [light, nominal and heavy springs](modeling/piston_valves.md#spring-scenarios)
on trumpet or tuba, or measure the instrument you intend to use.

## Strings and bows

[The violin vibrato experiment](vibrato.md) measures how finger motion, fingertip
deformation and string stretch affect fingerboard forces, slip and pitch. A calibrated
stroke reproduces the approximate force swings of one published example. Pressure
timing depends on the assumed angle of motion and differs across loads.

The [rigid-tip test](../tests/test_longitudinal.py) presses each of the 16 strings
at quarter length with 0.35 N, then pulls toward the bridge and toward the nut
with 0.04 N from the same pressed state. It compares the resulting displacement
difference to the [elastic prediction](modeling/bowed_strings.md#stretch-along-the-string)
within 2.5%. The largest observed difference was 0.44% on MuJoCo 4.0.1 and 4.2.0.
The test needs no fingertip model. It checks how the mechanism
implements the chosen stiffness. Only the violin uses published extension rates.

The [free vibration test](../tests/test_strings.py) checks the fundamental of
each open string within 0.5% of its target. The [measurement code](../tests/string_rig.py)
tracks string motion directly, before audio synthesis. On the same two versions,
the largest error across these 16 strings was 0.31 cents. A cent is 1/100 of a semitone.

For the violin bow, [moving known weights](modeling/bowed_strings.md#moving-added-masses-on-the-violin-bow)
reproduced the reported balance point within 1.1 mm in four additional configurations.
This checks the distribution of mass. The bow is rigid, so the test says nothing about how
the stick or hair bends. The swing weights of the other three bows are estimates.

## Sound

The [brass tests](../tests/test_audio_brass.py) check pitch and release. The [bowed string tests](../tests/test_audio_bowed.py)
check how vibration continues through a bow reversal. A pitch match alone says little about tone.
Timbre, attack and decay have not been validated across the full range of notes and dynamics
for any instrument. The noise of the violin bow has been
[compared with four collections of recordings](audio.md#width-of-the-bow-contact). Its 2 mm contact
is a workaround for rigid bow hair.

The [listening response](audio.md#recordings-behind-the-listening-response) of most instruments
uses curves fitted to recordings. The violin's was designed by ear, the contrabass clarinet's is an
estimate, and the glockenspiel has none. Playback synthesizes the sound from the player's inputs. Record the
response setting when comparing audio across experiments.

## Where the parameters come from

The [catalog](../orchestra_menagerie/catalog.json) stores model parameters.
The [source record](../orchestra_menagerie/provenance.json) labels each one.

| Label | Meaning |
| --- | --- |
| `published` | A value given in a source, sometimes for a different make or model |
| `derived` | A calculation from other values or a reading from an image |
| `reported` | An informal observation, such as an owner's measurement |
| `assumed` | An estimate with a range or an explicit note that the uncertainty is unknown |

The [source checks](../tests/test_provenance.py) verify that every parameter has a record.
The guides below explain the choices and link to the original sources.

- [Bowed strings and bows](modeling/bowed_strings.md)
- [Trumpet and tuba](modeling/piston_valves.md)
- [French horn](modeling/rotary_valves.md)
- [Trombones](modeling/trombones.md)
- [Woodwinds](modeling/woodwinds.md)
- [Harp, piano and celesta](modeling/keyboards.md)
- [Percussion](modeling/percussion.md)
