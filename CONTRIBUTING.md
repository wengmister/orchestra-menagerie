# Contributing

Bug reports, measurements of real instruments and new models are welcome.

## Scope

Menagerie contains passive instruments, their mechanical and acoustic models,
parameter sources, and reproducible measurements. Examples and tests can apply
known forces and motions to a model. Keep score interpretation, fingering selection,
motion retargeting and robot controllers in the applications that use the models.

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

This rewrites the model’s MuJoCo XML file (MJCF), scene, README and preview. Add a line to its `CHANGELOG.md`.
Write variants somewhere else with `--out`, together with `--fixed`, `--rigid-strings`,
`--training-strings`, `--intermediate-strings`, `--full-keys`, `--plain`, `--strainer off`, `--ring X Z INNER` or `--valve-action light`.
For [intermediate strings](docs/mechanics.md#choosing-bowed-strings), run
`python -m pytest tests/test_intermediate_strings.py tests/test_intermediate_bow.py`.
For the [intermediate violin](docs/violin_transfer.md), run `python benchmarks/violin_transfer.py`
to compare force and pitch with the full violin. The [training strings](docs/training_strings.md)
let the bowed instruments run at 1 ms steps. After changing them, run `python benchmarks/training_strings.py`
and update the tables. The same goes for the [full-key woodwinds](docs/full_keys.md) and
`python benchmarks/full_keys.py`.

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
During initial development, use minor releases such as 0.2.0 for new capabilities, substantial
validation studies or changes to the Python API, joint names, site names, axes or units.
Use patch releases for compatible fixes. Update the changelog, catalog version, README citation
and CITATION.cff together. Record the release tag, MuJoCo version and variant in each experiment.

For 1.0.0 we want stable interfaces and independent checks for every instrument. For each
playing action, define the range and acceptable error before testing. Compare motion, contact
force and the resulting sound with measurements kept out of tuning. Include missed or
incomplete actions. Report the inputs, reference, uncertainty, results and limits so someone
else can repeat the comparison. A successful robot performance shows that the pieces work
together. It cannot establish the accuracy of an individual mechanism.
