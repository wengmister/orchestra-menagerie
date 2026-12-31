# Changelog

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

**Upgrading from 0.1.0** — Rebuild with `python -m orchestra_menagerie.build`.
Recreate trumpet and [bowed-string states and loads](docs/mechanics.md#upgrading-bowed-strings),
use each model's `opt.timestep`, and recheck grips and tuba mouth supports.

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
- Continuous, sample-free synthesis with native and listening responses for all 28 instruments.
- An optional CPU solver for independent instrument simulations.
- Parameter sources, documented assumptions and tests for the mechanisms, audio and packaging.

See [model validation and limitations](docs/validation.md) and [performance](docs/performance.md)
for measured costs and differences between MuJoCo versions.
