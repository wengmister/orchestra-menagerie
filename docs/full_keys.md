# Woodwinds with full keys

The catalog woodwinds have seven moving keys. The full-key option adds keys and
links their motion to pads that open or close tone holes. It still simplifies the
mechanism of a real instrument. The [glossary](glossary.md#woodwinds) explains the woodwind terms. Set
`full_keys=True` on both the mechanical and acoustic models of the piccolo,
flute, oboe, B-flat clarinet or bassoon. Each added touch, the part of a key that
a finger presses, has a passive hinge, a spring, damping and a travel limit.

```sh
python -m orchestra_menagerie.generator --full-keys --out variants
python -m orchestra_menagerie.generator --model oboe --full-keys --fixed --out variants
```

## From motion to sound

Pass the measured angles in radians to the sound engine in joint order. This
example samples a fixed flute with its keys at rest. In a simulation, read the
same joints after each physics block and use the elapsed time as `dt`.

```python
import mujoco
import numpy as np
from orchestra_menagerie.audio import AcousticInstrument
from orchestra_menagerie.generator import xml

model = mujoco.MjModel.from_xml_string(xml("flute", fixed=True, full_keys=True))
data = mujoco.MjData(model)
voice = AcousticInstrument("flute", full_keys=True)
angles = np.array([data.joint(f"key{i}").qpos[0] for i in range(len(voice.key_names))])
block = voice.step(dt=.01, pressure=575., keys=angles)
```

`voice.key_limits` gives full travel. Partial presses change the effective air
column continuously. The caller supplies the mechanical motion and breath.
The model has no score input and does not choose keys.

## Calibration and checks

The virtual tone holes are acoustic parameters. Their positions differ from
the visible pads because the model simplifies the linkages. In
[`keywork.json`](../orchestra_menagerie/keywork.json), `opens` and `shut` specify
which keys act on each hole. The tuning calculation uses `tuned_with` once to
set the reference state of the other pads while placing that hole. Only
measured angles enter the linkage calculation during playback.

| Instrument | Keys | Acoustic holes | Test pressure (Pa) | Largest pitch error (cents) | Slowest upward register change (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Piccolo | 10 | 12 | 920 | 1.59 | 22.0 |
| Flute | 12 | 14 | 575 | 1.12 | 46.0 |
| Oboe | 14 | 15 | 5,670 | 1.61 | 12.0 |
| Clarinet | 16 | 18 | 4,032 | 4.01 | 18.0 |
| Bassoon | 18 | 18 | 4,158 | 1.67 | 16.1 |

Run [`python benchmarks/full_keys.py`](../benchmarks/full_keys.py) from the
repository root after building the native solvers. Pass an instrument name
for per-hole results. The sweep compares each low-register calibration state
with its target after 400 ms of settling. It measures the strongest of the
first five partials, the single frequencies that make up the note, over the
next 500 ms. A cent is 1/100 of a semitone.

A register vent is a small hole that shifts the instrument to its next higher
range, or register. For register changes, the benchmark samples every fourth
hole where the vent is available. It moves the vent or changes jet delay over
15 ms, then measures when the upper register sustains its period and reaches
half its steady amplitude. The table reports these specific tests on MuJoCo
4.0.1. Different pressures, starting conditions or transitions can take longer.
These checks measure agreement with the model’s tuning targets. They do not
establish the accuracy of a real instrument.

## Keys

The names in the data start with the hand and finger. `L1` is the left index finger, `R4` the right little
finger and `LT` the left thumb. `key0` to `key5` are `L1`, `L2`, `L3`, `R1`, `R2` and `R3`, `key6` is `LT`, and the
added keys follow in the order of [`keywork.json`](../orchestra_menagerie/keywork.json). `key_names(name)` returns them all.
The table gives sounding pitches. A suffix such as `b` or `c` distinguishes other keys for the same finger.
A trill key is for fast changes between two notes. The throat keys of the clarinet, near the top of the tube, play the
highest notes of its low register. The keys marked "third register" open a second register vent.

| | Left hand | Right hand |
| --- | --- | --- |
| Piccolo | `L4` G sharp | `R2b` D trill, `R4` E flat |
| Flute | `L4` G sharp | `R2b` D trill, `R4` E flat, `R4b` low C sharp, `R4c` low C |
| Oboe | `L4` G sharp, `L4b` low B, `LTb` third register | `R2b` D trill, `R4` E flat, `R4b` low C sharp, `R4c` low C |
| Clarinet | `LTb` thumb hole, `L1b` throat G, `L4` B, `L4b` low D sharp | `R1b` throat F sharp, `R1c` throat G sharp, `R4` F sharp, `R4b` low E, `R4c` low D |
| Bassoon | `LTb` third register, `LTc` low C sharp, `LTd` low C, `LTe` low B, `L4` C sharp | `RT` low E, `RTb` low D sharp, `RTc` low D, `R4` G sharp, `R4b` low F sharp, `R4c` low F |

Each key has a joint, a touch `capN`, and the site `buttonN` where the finger presses. Front keys are
pressed in −Z and thumb keys in +Z. The left hand reaches over from +Y and the right hand from −Y.
Little-finger and side keys lie toward the palm or beyond the ring finger. In full contact with one touch,
a fingertip of 8 mm radius misses all others by at least 1.5 mm.

A low key also closes the holes between its own and the finger holes, so a low note needs one key more than
the closed finger holes. On the clarinet the register key also closes the thumb hole. The thumb
is on one of the two, never on both.

## Sound

The full-key variant uses the same reed, jet and 32 resonances as the seven-key model.

- Each tone hole sets the effective tube length when it is the first open hole.
  Linked keys can move several pads. The model gives trill and throat holes four
  times the usual acoustic weight to reduce the effect of downstream keys.
- The register vents suppress unwanted resonances. On oboe and bassoon, `LT`
  selects the octave (12 semitones up) and `LTb` the twelfth (19 semitones up).
  On clarinet, `LT` selects the twelfth.
- On flute and piccolo, `jet_time` sets the air jet’s travel time in seconds.
  A quarter period of the desired resonance is a useful starting point.
- The resonances have a quality factor of 8 to 10, compared with 26 in the seven-key
  model. A lower factor means faster decay, which shortens register transitions. The first ten partials
  of the seven-key model provided the reference for level and tone.

Reducing breath pressure changes both onset and pitch.

## Where the numbers come from

- **Tube, mass, pads, and the action of `key0` to `key6`** are those of the [catalog](modeling/woodwinds.md), with two exceptions.
  The finger keys of the piccolo are 20 to 22 mm apart instead of 15 to 29 mm, because a robot fingertip is about 16 mm wide.
  The first key of the oboe opens 2 mm like its neighbors instead of 0.2 mm.
- **Travel of the added keys** at the touch is borrowed from the pad opening of a catalog key of the same instrument, 1 to 4.2 mm.
- **Force** at half travel follows the catalog groups: 0.29 N (30 gram-force) on the flutes, 0.59 N (60) on the
  reeds, 0.88 N (90) on register keys and 0.29 N (30) on the thumb hole of the clarinet.
- **Positions, touch size and lever lengths** are estimates for a hand with a 20 mm spacing of the fingers. No instrument was measured.
- **Linkages** simplify those of common woodwinds. The clarinet has 16 keys and
  the bassoon 18, fewer than real ones.

## Limits

- The model shortens the arms that carry the pads. On a real instrument these arms can pass under other keys.
  They stop a finger, except the pad of the flute's low C key, which would block the low C sharp key beside it.
- One joint moves all pads of a key at the same time. Lost motion, adjustment and leaks of the linkage are missing.
- A register key works equally well for every note, while a real vent is a compromise. In the top register players
  use cross fingerings, which leave a hole open above closed ones. Here the register keys and the air jet do that job.
- The default step is 125 µs. The tests also press every key with a 1 ms step.
