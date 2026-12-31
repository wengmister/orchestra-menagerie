# Sound

`orchestra_menagerie.audio` generates sound from contacts, joint positions and breath.
A half-pressed valve can shift the pitch, and a missed key stays silent.
The [glossary](glossary.md) explains the music terms on this page.

## Play the trumpet

From the [cloned repository](../README.md#get-started), install the audio dependencies
and build the solvers with GCC or a compatible compiler. Rebuild after updating the package.

```sh
pip install -e ".[audio]"
python -m orchestra_menagerie.build
python examples/play_trumpet.py trumpet.wav
```

Send piston and slide positions in metres, breath pressure in pascals and lip frequency
in hertz. Each call below produces 10 ms of audio. For a moving slide, pass its measured
position as `slide` alongside the three piston positions.

```python
from orchestra_menagerie.audio import AcousticInstrument

trumpet = AcousticInstrument("trumpet", radiation="listening")
for _ in range(100):
    block = trumpet.step(dt=.01, pressure=3700., lip_hz=308., pistons=(.016, 0., 0.), slide=0.)
```

[`examples/play_trumpet.py`](../examples/play_trumpet.py) presses simulated valves with forces and
listens to the result. [`examples/render_sounds.py`](../examples/render_sounds.py) writes a short
recording of every instrument.

## Rules for every instrument

- Create one `AcousticInstrument` per player and keep it for the whole performance. Its strings, air
  and noise continue from one call to the next.
- `step(dt=...)` advances by `dt` seconds and returns a mono `float64` array. Inputs describe the end
  of the interval, and the instrument moves there smoothly from the previous state.
- The number of samples varies when `dt` is not a whole number of samples. It can be zero. Append
  every block.
- Keep calling `step` after the player stops, to hear the sound decay.
- `radiation="native"` returns the raw simulation. `radiation="listening"` shapes the
  sound for playback. [Most responses](#recordings-behind-the-listening-response) are fitted to
  recordings. Neither setting normalizes the level.
- The sample rate is 48 kHz. Bowed strings also run at 32 to 96 kHz.
- Invalid input raises `ValueError` and leaves the instrument unchanged.
- `reset()` returns to silence.

## Inputs

All values use SI units.

### Bowed strings

`bow_contacts=[BowContact(string, velocity, force, position)]` gives the speed of the hair along the
bow, its normal force, and the distance from the **bridge**, which holds the strings up on the body.
`finger_contacts=[FingerContact(string, position, force)]` gives the distance from the **nut**,
the ridge at the peg end of the fingerboard.
Strings run from 0 (lowest) to 3. Report every contact in every call. A contact that is left out has
been released.

`ribbon_width` spreads the bow over up to 20 mm of string, and `dispersive=True` adds bending
stiffness to violin strings. `orchestra_menagerie.audio.gestures.voice(name)` returns the settings used
in the examples. See [how the width was chosen](#width-of-the-bow-contact) and
[which bow speeds and forces sound clean](#clean-range-of-the-violin-bow).

### Brass

`pressure` is the breath in Pa, up to 15000. `lip_hz` is the resonance of the free lips, and picks the
harmonic. Valves and slide keep their last position when left out.

| Instrument | Position inputs |
| --- | --- |
| Trumpet | `pistons`, one travel in m per valve, and `slide` of the third valve in m |
| Tuba | `pistons`, one travel in m per valve |
| French horn | `rotors`, four angles in rad. The fourth switches between the F and B-flat tubing. |
| Trombone, bass trombone | `slide` in m, and `rotors` with one or two angles in rad |

The trumpet's `slide` lengthens the tube only while the third valve is down. Read it from the joint `slide`
of the model. By tube length [written D4 is in tune at 17 mm and C♯4 at 32 mm](modeling/piston_valves.md#third-valve-slide).
A B-flat trumpet sounds two semitones lower than written, so these notes sound as C4 and B3.
The lips also pull on the pitch, so set `lip_hz` together with the slide.

### Woodwinds

`pressure` is the breath in Pa and `keys` holds the seven angles of `key0` to `key6` in rad. Leaving
`keys` out opens them all. `key_limits` on the instrument gives the closed positions. Flute and piccolo
also accept `jet_time`, the travel time of the air jet in seconds.

For the seven-key model, close zero to six front keys in order from the top.
On flute and piccolo, also hold the thumb key. These are the combinations used for tuning.
The simulated openings in the air column can be far from the visible pads because
the model simplifies the mechanical linkages. Partial presses and combinations that
skip a key follow from the air column. Seven keys cannot play every chromatic note.
Use `full_keys=True` in both the generator and `AcousticInstrument` for the
[full-key variant](full_keys.md). Supply one angle per entry of the instrument's `key_names`.

### Harp, piano and celesta

`harp_contacts=[HarpContact(string, displacement, point)]` holds a string sideways by up to 25 mm.
Leaving it out plucks the string. A contact with zero displacement damps it.

`key_contacts=[KeyContact(key, rise, velocity)]` gives the height and upward speed of the hammer above
its rest position. The note sounds when the hammer passes 94% of its travel. Leaving the key out drops
the damper, the felt that silences the string. On the piano, `sustain` is the angle of `pedal_sustain` in rad. Keys and strings count from
0 in the bass.

### Percussion

`impact_contacts=[ImpactContact(impulse, surface, offset)]` gives each blow once, as momentum in N s
with a time offset into the interval. `surface` is the bar of the glockenspiel, from 0 to 31.
`damper_contacts=[DamperContact(force, surface)]` mutes. The snare drum also takes `wire_velocity`,
the speed of its `wires` joint.

**The level of the snare wires depends on how you pass the blow.** One `ImpactContact` with the whole momentum
excites the head more than the same momentum spread over 8 ms, so the head covers the rattle of the wires. If you
pass each blow once and miss the rattle, multiply `wire_velocity` by 2 to 3. If you pass the force in every physics
step, the wires already dominate and need no gain.

The table gives the share of the power above 1 kHz in the first quarter second, with the listening response. The
strokes had 0.015 to 0.08 N s and touched the head for 6 to 8 ms. The wires moved as in the
[model](modeling/percussion.md#snare-strainer).

| | Share above 1 kHz |
| --- | ---: |
| 67 recorded hits, medians for each instrument and dynamic | −12 to −3 dB |
| Whole momentum in one `ImpactContact` | −14 to −8 dB |
| The same with three times the `wire_velocity` | −6 to −2 dB |
| Force pulse passed in every physics step | −1.0 to −0.2 dB |

The recordings come from [VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE),
[Philharmonia](https://philharmonia.co.uk/resources/sound-samples/) and the
[Dynamic Percussion Dataset](https://zenodo.org/records/3773752) by Elias Nieminen, CC BY 4.0. How hard those
drums were struck is unknown.

## Several players

`Ensemble` spreads instruments over worker processes and returns their sum.

```python
from orchestra_menagerie.audio import Ensemble

if __name__ == "__main__":
    players = {"lead": dict(name="trumpet"), "bass": dict(name="tuba")}
    with Ensemble(players, gains={"lead": .5, "bass": .5}) as ensemble:
        mix = ensemble.step(dt=.01, controls={
            "lead": dict(pressure=3800., lip_hz=308.),
            "bass": dict(pressure=3950., lip_hz=103.),
        })
        lead = ensemble.stems["lead"]
```

After an invalid input, call `reset()` before going on. For live playback, keep a small queue between
the ensemble and the audio device. See [performance](performance.md).

## What is simulated

- **Bowed strings** are four waveguides, delay lines that carry a wave along the string. The bow hair drags
  each string along until it slips back (stick-slip friction). All four share a moving bridge.
- **Brass** couples an oscillating lip to the resonances of the tube, then sends the pressure through
  wall loss, the steepening of loud waves and the bell. A valve half way down gives a tube half way between
  the two lengths. Leakage through half-open ports is not modeled.
- **Woodwinds** couple a jet or reed to an air column shortened by its open holes.
- **Harp, keyboards and percussion** add up decaying vibrations of single frequencies (modes), excited by the pluck, hammer or blow.
  Strings do not excite each other.

See [sound validation](validation.md#sound) for the limits of the pitch and tone checks.

## Width of the bow contact

The recommended violin sound uses 2 mm. This is a workaround, not the width of a real bow.
A violin bow carries about 10 mm of hair. Players often tilt it, so that a few millimetres take most of
the load, and lay it flatter to play loudly.

A wide contact lets some hairs slip while others stick, which adds noise between the harmonics.
In this model the hairs are rigid and share the force evenly. Real hairs give a little, so a wide contact
probably sounds noisier here than on a violin. The narrow contact makes up for that.

- The width is fixed when you create the instrument. Tilting or flattening a simulated bow does not
  change the sound.
- The [clean range of speed and force](#clean-range-of-the-violin-bow) belongs to this width. It has not
  been compared with measurements of players.
- Repeat the same stroke at 1, 3 and 4 mm to measure sensitivity to the contact width.

Springy hairs with the tilt of the bow as an input would replace it. The `violin_bow` model for MuJoCo
keeps its full 10 mm of hair.

We compared even simulated strokes with 63 recorded notes from four violin collections at the same
pitch, string and dynamic. The table shows how far the harmonics above 3 kHz stand out from the noise,
relative to the recordings. Zero is a match and negative values are noisier. Each cell is a median
over the notes, with two noise seeds.

| Width | VSCO 2 CE, 8 notes | TinySOL, 12 | Iowa, 10 | TU-Note, 33 |
| --- | ---: | ---: | ---: | ---: |
| 1 mm | -4.3 dB | -2.7 dB | -4.4 dB | -0.2 dB |
| 2 mm | -4.3 dB | -1.7 dB | -4.6 dB | +0.8 dB |
| 3 mm | -3.5 dB | -2.4 dB | -5.8 dB | -1.0 dB |
| 4 mm | -6.4 dB | -6.5 dB | -8.7 dB | -1.3 dB |
| 7 mm | -7.3 dB | -8.6 dB | -11.4 dB | -1.7 dB |
| 10 mm | -9.0 dB | -10.1 dB | -11.7 dB | -1.2 dB |

Widths of 1 to 3 mm fit about equally well. At 2 mm the model was closer than at 7 mm on 27 of the 30
notes in the first three collections. The TU-Note strokes are soft, and there the width hardly matters.
Turning off the separate bow noise did not bring 7 mm level with the recordings. The force, speed and
bow position of the players are unknown, so this supports a narrow contact without measuring one.

The viola keeps 8 mm, the cello 3 mm and the double bass 7 mm. These were chosen for a steady grip on
the string in simulated strokes. In 16 viola notes by one player, 2 mm was closer between 1 and 3 kHz on 12.
In 16 double bass notes there was no clear preference. The cello was not measured.

`python benchmarks/bow_tone.py width viola` prints the noise of simulated viola strokes for each width.

## Clean range of the violin bow

How hard should a player press? This table counts clean notes among eight, the four open strings and
the notes five semitones above them. The bow is 30 mm from the bridge and holds its speed and force.
A clean note slips once per period, stays within 25 cents (a quarter of a semitone) and keeps its harmonics 18 dB above the noise.

| Force | 0.05 m/s | 0.07 | 0.10 | 0.14 | 0.20 | 0.28 | 0.40 | 0.55 | 0.70 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.70 N | 0 | 0 | 0 | 0 | 0 | 1 | 4 | 6 | 6 |
| 1.20 N | 0 | 0 | 0 | 0 | 3 | 4 | 6 | 6 | 6 |
| 0.85 N | 0 | 0 | 0 | 2 | 4 | 6 | 7 | 4 | 5 |
| 0.60 N | 0 | 0 | 3 | 4 | 7 | 7 | 4 | 4 | 2 |
| 0.42 N | 0 | 3 | 3 | 7 | 7 | 5 | 4 | 1 | 1 |
| 0.30 N | 1 | 4 | 7 | 8 | 4 | 4 | 2 | 0 | 1 |
| 0.20 N | 3 | 7 | 7 | 6 | 2 | 2 | 0 | 1 | 0 |
| 0.15 N | 6 | 8 | 8 | 3 | 2 | 1 | 0 | 0 | 2 |
| 0.10 N | 6 | 8 | 5 | 2 | 1 | 0 | 0 | 1 | 2 |

Force has to rise with speed. About 2 to 3 N per m/s works on every string, for example 0.4 to 0.6 N
at 0.2 m/s. Lower strings take more force and higher strings less.

| String | 0.7 to 1 N per m/s | 1 to 1.4 | 1.4 to 2 | 2 to 2.8 | 2.8 to 4 | 4 to 5.6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| G | 0% | 7% | 38% | 61% | 100% | 86% |
| D | 0% | 14% | 50% | 100% | 81% | 50% |
| A | 42% | 79% | 94% | 94% | 94% | 50% |
| E | 50% | 93% | 100% | 89% | 50% | 0% |

The limits shift with the distance from the bridge. The first 0.6 s of each note are left out, so the
table says nothing about attacks. Run `python benchmarks/bow_tone.py sweep` to repeat it.

## Recordings behind the listening response

Playback uses no recorded samples. Most response curves were fitted to measurements from the
collections below. There are three exceptions.

- **Violin.** The response was designed by ear. Recordings only informed the
  [width of the bow contact](#width-of-the-bow-contact).
- **Contrabass clarinet.** The response is an estimate and was not fitted to recordings.
- **Glockenspiel.** There is no response curve, so `listening` and `native` sound the same.

These are the collections:

- [TinySOL 4.0](https://zenodo.org/records/3659365) by Carmine-Emanuele Cella, Daniele Ghisi, Vincent
  Lostanlen, Fabien Lévy, Joshua Fineberg and Yan Maresz,
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- [VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE) and [VCSL](https://github.com/sgossner/VCSL) by
  Versilian Studios, CC0
- [University of Iowa Musical Instrument Samples](https://theremin.music.uiowa.edu/MIS.html)
- [Philharmonia sound samples](https://philharmonia.co.uk/resources/sound-samples/) and
  [Sonatina Symphonic Orchestra](https://github.com/peastman/sso), measurements only
- [TU-Note Violin Sample Library](https://doi.org/10.14279/depositonce-6747) by Henrik von Coler, Jonas
  Margraf and Paul Schuladen, [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/), used only to
  check the violin's bow noise
