# [![Orchestra Menagerie](docs/banner.svg)](https://wengmister.github.io/orchestra-concert/ "Play Canon in D or switch to Instrument Studio")

**28 instruments and four bows for [MuJoCo](https://mujoco.org).** Build a scene for a robot hand,
press a valve or pluck a string, and hear how the instrument responds. The models have no motors.
Your controller supplies the motion and forces.

## Try it in your browser

| [Play Canon in D](https://wengmister.github.io/orchestra-concert/) | [Open Instrument Studio](https://wengmister.github.io/orchestra-concert/studio/) |
| --- | --- |
| Play along with Pachelbel’s Canon on oboe, French horn, cello or grand piano. Press a key, adjust the bow weight or mute a part. | Try all 28 instruments one at a time. Move the [trumpet slide](https://wengmister.github.io/orchestra-concert/studio/#trumpet), bow a [violin](https://wengmister.github.io/orchestra-concert/studio/#violin) or strike a [snare drum](https://wengmister.github.io/orchestra-concert/studio/#snare_drum). |

Switch demos in the header. Both use browser adaptations of the 0.2.0 models.
The quartet uses rigid cello strings for contact. Studio uses simplified strings and
seven-key woodwinds. [Demo source and setup](https://github.com/wengmister/orchestra-concert)

[Models](#models) · [Simulation](docs/mechanics.md) · [Sound](docs/audio.md) · [Performance](docs/performance.md) · [Validation](docs/validation.md) · [Contributing](CONTRIBUTING.md)

**Upgrading from 0.1.0?** Rebuild the native solvers and recreate saved states for
[bowed strings](docs/mechanics.md#upgrading-bowed-strings) and the
[trumpet](docs/modeling/piston_valves.md#third-valve-slide).
Read each model’s `opt.timestep`. Check [new contacts and part names](docs/contact.md#names-that-changed)
before reusing a grip, and adjust [tuba mouth supports](docs/modeling/piston_valves.md#direction-of-the-tuba-mouthpiece).

## Get started

The Python package requires Python 3.10 or later and MuJoCo 4.0.1 or later in the 4.x series.
Each [model folder](models) also works on its own. To try the trumpet, open its preview in MuJoCo.

```sh
git clone https://github.com/wengmister/orchestra-menagerie.git
cd orchestra-menagerie
pip install "mujoco>=4.0.1,<5"
python -m mujoco.viewer --mjcf models/trumpet/scene.xml
```

The preview turns gravity off. Use `trumpet.xml` for a free instrument that a hand or stand must support.
Each model’s README lists where to make contact and which joints to read.

For the Python interface, run `pip install -e .` from the repository root.
For [sound](docs/audio.md#play-the-trumpet), use `pip install -e ".[audio]"` and build
the native libraries with `python -m orchestra_menagerie.build` and a GCC-compatible compiler.

```python
import orchestra_menagerie as om

model = om.load("trumpet")         # Preview with gravity off
spec = om.get("trumpet").spec()    # Editable instrument for your scene
```

- **Add a hand or bow.** [Compose a scene](docs/mechanics.md#compose-a-scene) and check the time step and contact settings.
- **Choose a string model.** Compare [full, intermediate and training strings](docs/mechanics.md#choosing-bowed-strings) for violin, viola, cello and double bass.
- **Explore woodwind keywork.** Generate the [full-key variant](docs/full_keys.md) for five instruments.
- **Study finger slip and vibrato.** [Replay the same gesture](docs/violin_transfer.md) on full, intermediate and training strings.
- **Generate sound.** [Try the trumpet example](docs/audio.md) or stream contacts from your simulation.
- **Measure touch.** [Press a valve](docs/validation.md#touch-and-sound) and compare force, travel and sound.

## Models

### Bowed strings

References · [Instrument dimensions](docs/modeling/bowed_strings.md#setup) · [Bows](docs/modeling/bowed_strings.md#bows) · [String measurements](docs/modeling/bowed_strings.md#string-measurements)

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/violin"><img src="models/violin/violin.png" width="200" alt="Violin"></a><br>[Violin](models/violin) | <a href="models/viola"><img src="models/viola/viola.png" width="200" alt="Viola"></a><br>[Viola](models/viola) | <a href="models/cello"><img src="models/cello/cello.png" width="200" alt="Cello"></a><br>[Cello](models/cello) | <a href="models/double_bass"><img src="models/double_bass/double_bass.png" width="200" alt="Double bass"></a><br>[Double bass](models/double_bass) |
| <a href="models/violin_bow"><img src="models/violin_bow/violin_bow.png" width="200" alt="Violin bow"></a><br>[Violin bow](models/violin_bow) | <a href="models/viola_bow"><img src="models/viola_bow/viola_bow.png" width="200" alt="Viola bow"></a><br>[Viola bow](models/viola_bow) | <a href="models/cello_bow"><img src="models/cello_bow/cello_bow.png" width="200" alt="Cello bow"></a><br>[Cello bow](models/cello_bow) | <a href="models/double_bass_bow"><img src="models/double_bass_bow/double_bass_bow.png" width="200" alt="Double bass bow"></a><br>[Double bass bow](models/double_bass_bow) |

### Brass

References · [Trumpet and tuba](docs/modeling/piston_valves.md) · [French horn](docs/modeling/rotary_valves.md) · [Trombones](docs/modeling/trombones.md)

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/trumpet"><img src="models/trumpet/trumpet.png" width="200" alt="Trumpet"></a><br>[Trumpet](models/trumpet) | <a href="models/french_horn"><img src="models/french_horn/french_horn.png" width="200" alt="French horn"></a><br>[French horn](models/french_horn) | <a href="models/trombone"><img src="models/trombone/trombone.png" width="200" alt="Tenor trombone"></a><br>[Tenor trombone](models/trombone) | <a href="models/bass_trombone"><img src="models/bass_trombone/bass_trombone.png" width="200" alt="Bass trombone"></a><br>[Bass trombone](models/bass_trombone) |
| <a href="models/tuba"><img src="models/tuba/tuba.png" width="200" alt="Tuba"></a><br>[Tuba](models/tuba) |  |  |  |

### Woodwinds

References · [Tube dimensions and mass](docs/modeling/woodwinds.md#tube-and-mass-inputs) · [Key mechanisms](docs/modeling/woodwinds.md#mechanical-inputs-and-transfer-rules)

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/piccolo"><img src="models/piccolo/piccolo.png" width="200" alt="Piccolo"></a><br>[Piccolo](models/piccolo) | <a href="models/flute"><img src="models/flute/flute.png" width="200" alt="Flute"></a><br>[Flute](models/flute) | <a href="models/oboe"><img src="models/oboe/oboe.png" width="200" alt="Oboe"></a><br>[Oboe](models/oboe) | <a href="models/cor_anglais"><img src="models/cor_anglais/cor_anglais.png" width="200" alt="English horn"></a><br>[English horn](models/cor_anglais) |
| <a href="models/eb_clarinet"><img src="models/eb_clarinet/eb_clarinet.png" width="200" alt="E-flat clarinet"></a><br>[E-flat clarinet](models/eb_clarinet) | <a href="models/clarinet"><img src="models/clarinet/clarinet.png" width="200" alt="B-flat clarinet"></a><br>[B-flat clarinet](models/clarinet) | <a href="models/bass_clarinet"><img src="models/bass_clarinet/bass_clarinet.png" width="200" alt="Bass clarinet"></a><br>[Bass clarinet](models/bass_clarinet) | <a href="models/contrabass_clarinet"><img src="models/contrabass_clarinet/contrabass_clarinet.png" width="200" alt="Contrabass clarinet"></a><br>[Contrabass clarinet](models/contrabass_clarinet) |
| <a href="models/bassoon"><img src="models/bassoon/bassoon.png" width="200" alt="Bassoon"></a><br>[Bassoon](models/bassoon) | <a href="models/contrabassoon"><img src="models/contrabassoon/contrabassoon.png" width="200" alt="Contrabassoon"></a><br>[Contrabassoon](models/contrabassoon) | <a href="models/saxophone"><img src="models/saxophone/saxophone.png" width="200" alt="Alto saxophone"></a><br>[Alto saxophone](models/saxophone) |  |

### Harp and keyboards

References · [Harp](docs/modeling/keyboards.md#harp) · [Piano and celesta](docs/modeling/keyboards.md#keyboard-dimensions-and-action)

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/harp"><img src="models/harp/harp.png" width="200" alt="Harp"></a><br>[Harp](models/harp) | <a href="models/piano"><img src="models/piano/piano.png" width="200" alt="Grand piano"></a><br>[Grand piano](models/piano) | <a href="models/celesta"><img src="models/celesta/celesta.png" width="200" alt="Celesta"></a><br>[Celesta](models/celesta) |  |

### Percussion

References · [Drums](docs/modeling/percussion.md#drums) · [Cymbal](docs/modeling/percussion.md#suspended-cymbal) · [Glockenspiel](docs/modeling/percussion.md#glockenspiel)

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/timpani"><img src="models/timpani/timpani.png" width="200" alt="Timpani"></a><br>[Timpani](models/timpani) | <a href="models/snare_drum"><img src="models/snare_drum/snare_drum.png" width="200" alt="Snare drum"></a><br>[Snare drum](models/snare_drum) | <a href="models/bass_drum"><img src="models/bass_drum/bass_drum.png" width="200" alt="Bass drum"></a><br>[Bass drum](models/bass_drum) | <a href="models/cymbal"><img src="models/cymbal/cymbal.png" width="200" alt="Cymbal"></a><br>[Cymbal](models/cymbal) |
| <a href="models/glockenspiel"><img src="models/glockenspiel/glockenspiel.png" width="200" alt="Glockenspiel"></a><br>[Glockenspiel](models/glockenspiel) |  |  |  |

## Citation and license

Cite the version you used and report your MuJoCo version. See [CITATION.cff](CITATION.cff).

```bibtex
@software{weng_orchestra_menagerie,
  author  = {Weng, Zhengyang Kris},
  title   = {{Orchestra Menagerie: Physically Playable Musical Instruments for Robotic Manipulation in MuJoCo}},
  version = {0.2.0},
  url     = {https://github.com/wengmister/orchestra-menagerie}
}
```

Copyright 2026 Zhengyang Kris Weng. Released under the [Apache License 2.0](LICENSE).
