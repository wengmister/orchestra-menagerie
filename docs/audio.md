# Sound

`orchestra_menagerie.audio` generates sound from contacts, joint positions and breath.
A half-pressed valve can shift the pitch, and a missed key stays silent.

## Play the trumpet

From the [cloned repository](../README.md#get-started), install the audio dependencies
and build the solvers with GCC or a compatible compiler. Rebuild after updating the package.

```sh
pip install -e ".[audio]"
python -m orchestra_menagerie.build
python examples/play_trumpet.py trumpet.wav
```

To drive the trumpet from Python, send the piston positions, air pressure and lip frequency
at each simulation step.

```python
from orchestra_menagerie.audio import AcousticInstrument

trumpet = AcousticInstrument("trumpet", radiation="listening")
for _ in range(100):
    block = trumpet.step(dt=.01, pressure=3700., lip_hz=308., pistons=(.016, 0., 0.))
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
- `radiation="native"` is the raw simulation. `radiation="listening"` adds a fixed response fitted to
  recordings. Neither setting normalizes the level.
- The sample rate is 48 kHz. Bowed strings also run at 32 to 96 kHz.
- Invalid input raises `ValueError` and leaves the instrument unchanged.
- `reset()` returns to silence.

## Inputs

All values use SI units.

### Bowed strings

`bow_contacts=[BowContact(string, velocity, force, position)]` gives the speed of the hair along the
bow, its normal force, and the distance from the **bridge**.
`finger_contacts=[FingerContact(string, position, force)]` gives the distance from the **nut**.
Strings run from 0 (lowest) to 3. Report every contact in every call. A contact that is left out has
been released.

`ribbon_width` spreads the bow over up to 20 mm of string, and `dispersive=True` adds bending
stiffness to violin strings. `orchestra_menagerie.audio.gestures.voice(name)` returns the settings used
in the examples.

### Brass

`pressure` is the breath in Pa, up to 15000. `lip_hz` is the resonance of the free lips, and picks the
harmonic. Valves and slide keep their last position when left out.

| Instrument | Position inputs |
| --- | --- |
| Trumpet, tuba | `pistons`, one travel in m per valve |
| French horn | `rotors`, four angles in rad. The fourth changes sides. |
| Trombone, bass trombone | `slide` in m, and `rotors` with one or two angles in rad |

### Woodwinds

`pressure` is the breath in Pa and `keys` holds the seven angles of `key0` to `key6` in rad. Leaving
`keys` out opens them all. `key_limits` on the instrument gives the closed positions. Flute and piccolo
also accept `jet_time`, the travel time of the air jet in seconds.

The tone holes are tuned for plain fingerings. Close zero to six front keys from the
top and hold the thumb key on flutes. They cannot sit under the pads of the mechanical model,
because the linkages of a real instrument move the pads far from the fingers. Leaking pads and forked
fingerings follow from the air column and are not tuned. Seven keys cannot play every chromatic note.

### Harp, piano and celesta

`harp_contacts=[HarpContact(string, displacement, point)]` holds a string sideways by up to 25 mm.
Leaving it out plucks the string. A contact with zero displacement damps it.

`key_contacts=[KeyContact(key, rise, velocity)]` gives the height and upward speed of the hammer above
its rest position. The note sounds when the hammer passes 94% of its travel. Leaving the key out drops
the damper. On the piano, `sustain` is the angle of `pedal_sustain` in rad. Keys and strings count from
0 in the bass.

### Percussion

`impact_contacts=[ImpactContact(impulse, surface, offset)]` gives each blow once, as momentum in N s
with a time offset into the interval. `surface` is the bar of the glockenspiel, from 0 to 31.
`damper_contacts=[DamperContact(force, surface)]` mutes. The snare drum also takes `wire_velocity`,
the speed of its `wires` joint.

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

- **Bowed strings** are four waveguides with stick-slip friction on a shared, moving bridge.
- **Brass** couples an oscillating lip to the resonances of the tube, then sends the pressure through
  wall loss, nonlinear steepening and the bell. A valve half way down gives a tube half way between
  the two lengths. Leakage through half-open ports is not modeled.
- **Woodwinds** couple a jet or reed to an air column shortened by its open holes.
- **Harp, keyboards and percussion** add up decaying modes, excited by the pluck, hammer or blow.
  Strings do not excite each other.

See [sound validation](validation.md#sound) for the limits of the pitch and tone checks.

## Recordings behind the listening response

Playback uses no recorded samples. The response curves use measurements from these collections.

- [TinySOL 4.0](https://zenodo.org/records/3659365) by Carmine-Emanuele Cella, Daniele Ghisi, Vincent
  Lostanlen, Fabien Lévy, Joshua Fineberg and Yan Maresz,
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- [VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE) and [VCSL](https://github.com/sgossner/VCSL) by
  Versilian Studios, CC0
- [University of Iowa Musical Instrument Samples](https://theremin.music.uiowa.edu/MIS.html)
- [Philharmonia sound samples](https://philharmonia.co.uk/resources/sound-samples/) and
  [Sonatina Symphonic Orchestra](https://github.com/peastman/sso), measurements only
