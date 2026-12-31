# Changelog

## Unreleased

- The violin, viola, cello and double bass have [carved bodies](docs/modeling/bowed_strings.md#carved-body)
  with arched plates, open sound holes and smooth edges. Contact shapes, masses, strings and sound stay the same.
  The visual parts named `soundhole*` are gone.
- Require Python 3.11, the oldest version that MuJoCo 4 supports.
- Explain music and project terms in a [glossary](docs/glossary.md) and in the guides.
- Correct the guides on the direction of the [tuba mouthpiece](docs/modeling/piston_valves.md#direction-of-the-tuba-mouthpiece),
  the [part names](docs/contact.md#part-names) of drums and woodwinds, the harp pedals and
  the [listening response](docs/audio.md#recordings-behind-the-listening-response).

## 0.2.0

- Hands can now touch more [instrument parts](docs/contact.md), including valve tubing,
  bells, tuning pegs, keywork and drum hardware.
- [Bowed strings](docs/mechanics.md#choosing-bowed-strings) now stretch lengthwise.
  `StringSensor` measures displacement, tension and the acoustic stop. Two lighter
  models are available for faster simulations.
- [Five woodwinds](docs/full_keys.md) now support 10 to 18 moving keys and linked
  tone holes. Set `full_keys=True` on both the mechanical and acoustic models to opt in.
- The trumpet gains a [third-valve tuning slide](docs/modeling/piston_valves.md#third-valve-slide).
  The corrected tuba mouthpiece puts the valves on the player's right.
- Rounded bow hair edges reduce jolts when a bow tilts. The [violin preset](docs/audio.md#width-of-the-bow-contact)
  reduces bow noise. [Snare wires](docs/modeling/percussion.md#snare-strainer) now rest against the lower head.

### Upgrading from 0.1.0

- Rebuild the native solvers with `python -m orchestra_menagerie.build`.
- Recreate saved states and loads of the bowed instruments. Each has 324 string coordinates
  instead of 216, because the strings also move lengthwise. Look up joints by name.
- Recreate saved states and loads of the trumpet. The joint `slide` follows its three valves.
- Read `opt.timestep` from each model. The bowed instruments no longer all step at 6.25 µs.
- Recheck grips. Many parts that were only drawn now have contact, a [name](docs/contact.md#part-names)
  and group 0 instead of 2. On the violin, viola, cello and double bass, `body0` to `body8`
  replace `upper`, `waist` and `lower`.
- Move supports that hold the tuba at the mouth. The mouthpiece now opens toward +Y, and its
  site moved from (355, −110, −90) to (355, −35, −105) mm.

## 0.1.0

- Measure how touch, valve travel and sound change together on trumpet and tuba.
  [Run the experiment](docs/validation.md#touch-and-sound) with and without contact.
- Try the [browser concert](https://wengmister.github.io/orchestra-concert/) and see
  [what the models reproduce](docs/validation.md).
- Cite the software by version using the [README](README.md#citation-and-license) or [CITATION.cff](CITATION.cff).

## 0.0.1

Initial development version.

- 28 passive instruments and four bows, each with a standalone MuJoCo model and a preview scene.
- A Python loader, editable model specifications and a generator for custom variants.
- Continuous, sample-free synthesis for all 28 instruments, with a listening response for all but the glockenspiel.
- An optional CPU solver for independent instrument simulations.
- Parameter sources, documented assumptions and tests for the mechanisms, audio and packaging.

See [model validation and limitations](docs/validation.md) and [performance](docs/performance.md)
for measured costs and differences between MuJoCo versions.
