# Changelog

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
