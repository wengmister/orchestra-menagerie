# Contributing

Bug reports, measurements of real instruments and new models are welcome.

## Set up

```sh
git clone https://github.com/wengmister/orchestra-menagerie.git
cd orchestra-menagerie
pip install -e ".[dev]"
python -m orchestra_menagerie.build   # needs GCC or a compatible compiler
pytest -n auto
```

## Change a model

The XML files are generated. Edit [`catalog.json`](orchestra_menagerie/catalog.json) or the
[generator](orchestra_menagerie/generator), then run

```sh
python -m orchestra_menagerie.generator --model trumpet --render
```

This rewrites the MJCF, scene, README and preview of that model. Add a line to its `CHANGELOG.md`.
Write variants somewhere else with `--out`, together with `--fixed`, `--rigid-strings`, `--plain` or
`--valve-action light`.

## Add a model

1. Add its parameters to `catalog.json`, and a source and class for each of them to
   [`provenance.json`](orchestra_menagerie/provenance.json). The [parameter guide](docs/validation.md#where-the-parameters-come-from)
   explains the labels. Say plainly what is estimated or borrowed.
2. Generate it from the module of its family, or from a new one.
3. Give it a free joint named `root`, named contact geoms, and sites where a hand should touch. Leave out
   motors, players and stands.
4. Test the travel, force, return and contact of each moving part.
5. Add a camera view to [`package.py`](orchestra_menagerie/generator/package.py), then run the command
   above.

## Measurements

A force curve, a mass or a release time of a real instrument is worth more than any refinement of the
model. Please include the make and model, how it was held and measured, and the raw numbers.

## Versions

We follow [Semantic Versioning](https://semver.org/) and tag releases as `vMAJOR.MINOR.PATCH`.
During initial development, use a minor bump for changes that break a public Python API or a
documented model interface such as joint names, site names, axes or units. Use a patch bump for
compatible fixes. Record changes in the changelog and update the catalog version and citation
together. For reproducible experiments, record the release tag, MuJoCo version and model variant.
