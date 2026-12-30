# Orchestra Menagerie

Playable orchestral instruments for [MuJoCo](https://mujoco.org): 28 instruments and four bows, made
for research on dexterous manipulation.

Valves, slides, keys, strings, pedals and drumheads move and push back. Nothing is motorized, so a robot
hand has to hold the instrument, find the key and press it. An optional sound engine turns what happens
to the instrument into audio, including the mistakes.

<p align="center">
  <img src="models/violin/violin.png" width="24%" alt="Violin">
  <img src="models/french_horn/french_horn.png" width="24%" alt="French horn">
  <img src="models/piano/piano.png" width="24%" alt="Grand piano">
  <img src="models/timpani/timpani.png" width="24%" alt="Timpani">
</p>

[Get started](#get-started) · [Models](#models) · [Sound](docs/audio.md) · [Evidence](docs/evidence.md) ·
[Contributing](CONTRIBUTING.md)

**[Play Canon in D in your browser](https://wengmister.github.io/orchestra-concert/)** · [Concert source](https://github.com/wengmister/orchestra-concert)

Join the oboe, French horn, cello and grand piano in Pachelbel’s Canon in D. Press a piano or oboe key,
move a horn lever, or change the cello’s bow weight to hear how the instruments respond.
The demo uses scripted gestures. Robot hands and controllers can supply their own physical inputs.

## Get started

Every folder in [`models`](models) works on its own. Clone the repository and open one:

```sh
git clone --branch v0.0.1 https://github.com/wengmister/orchestra-menagerie.git
cd orchestra-menagerie
pip install "mujoco>=4.0.1"
python -m mujoco.viewer --mjcf models/trumpet/scene.xml
```

`scene.xml` adds lights and turns gravity off for viewing. The other XML file is the bare instrument. It
has a free joint and no stand, so it falls unless something holds it.

### Use it from Python

```sh
pip install "git+https://github.com/wengmister/orchestra-menagerie@v0.0.1"
```

```python
import orchestra_menagerie as om

print(om.names())
model = om.load("trumpet")          # The preview scene
spec = om.get("trumpet").spec()     # The bare instrument, ready to edit or attach
```

### Compose a scene

```python
import mujoco
import orchestra_menagerie as om

scene = om.get("violin").spec()
scene.delete(scene.joint("root"))   # Hold the violin still
frame = scene.worldbody.add_frame(pos=[.29, .22, .027])
scene.attach(om.get("violin_bow").spec(), prefix="bow/", frame=frame)
model = scene.compile()
```

Three things to know:

- **Start from the instrument with the smallest time step.** MuJoCo keeps the solver settings of the parent
  scene. Flexible strings need 6.25 µs, brass and woodwinds 125 µs, and keyboards 500 µs. The README of
  each model lists its value.
- **Check the contact masks.** Instruments use `contype=2` and `conaffinity=1`. They touch hands, bows and
  floors that use MuJoCo's defaults, but not each other.
- **Read strings as flexes.** On bowed instruments use `contact.flex`, not `contact.geom`.

### Hear it

Run these commands from the cloned repository to use the example scripts.

```sh
pip install "orchestra-menagerie[audio] @ git+https://github.com/wengmister/orchestra-menagerie@v0.0.1"
python -m orchestra_menagerie.build    # Compiles the solvers with GCC
python examples/play_trumpet.py trumpet.wav
```

The [sound guide](docs/audio.md) lists the inputs of each instrument. All 28 can play together in real time.
The same build adds a [faster solver](docs/mechanics.md) for single instruments with stiff strings, bars
or drumheads.

## Before you rely on it

- **Geometry is schematic.** Shapes are built from primitives and simple meshes at published dimensions, not
  from scans or CAD.
- **No model has been checked against a real instrument.** Dimensions, masses and springs come from published
  sources, often from more than one make. French horn levers and trumpet valves are probably too light. The
  [evidence page](docs/evidence.md) shows what is known.
- **Flexible strings are slow in MuJoCo**, at about eight times real time per instrument. See
  [performance](docs/performance.md).
- **Woodwinds have seven keys each**, enough for the plain fingerings but not for every note.

## Models

### Bowed strings

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/violin"><img src="models/violin/violin.png" width="200" alt="Violin"></a><br>[Violin](models/violin) | <a href="models/viola"><img src="models/viola/viola.png" width="200" alt="Viola"></a><br>[Viola](models/viola) | <a href="models/cello"><img src="models/cello/cello.png" width="200" alt="Cello"></a><br>[Cello](models/cello) | <a href="models/double_bass"><img src="models/double_bass/double_bass.png" width="200" alt="Double bass"></a><br>[Double bass](models/double_bass) |
| <a href="models/violin_bow"><img src="models/violin_bow/violin_bow.png" width="200" alt="Violin bow"></a><br>[Violin bow](models/violin_bow) | <a href="models/viola_bow"><img src="models/viola_bow/viola_bow.png" width="200" alt="Viola bow"></a><br>[Viola bow](models/viola_bow) | <a href="models/cello_bow"><img src="models/cello_bow/cello_bow.png" width="200" alt="Cello bow"></a><br>[Cello bow](models/cello_bow) | <a href="models/double_bass_bow"><img src="models/double_bass_bow/double_bass_bow.png" width="200" alt="Double bass bow"></a><br>[Double bass bow](models/double_bass_bow) |

### Brass

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/trumpet"><img src="models/trumpet/trumpet.png" width="200" alt="Trumpet"></a><br>[Trumpet](models/trumpet) | <a href="models/french_horn"><img src="models/french_horn/french_horn.png" width="200" alt="French horn"></a><br>[French horn](models/french_horn) | <a href="models/trombone"><img src="models/trombone/trombone.png" width="200" alt="Tenor trombone"></a><br>[Tenor trombone](models/trombone) | <a href="models/bass_trombone"><img src="models/bass_trombone/bass_trombone.png" width="200" alt="Bass trombone"></a><br>[Bass trombone](models/bass_trombone) |
| <a href="models/tuba"><img src="models/tuba/tuba.png" width="200" alt="Tuba"></a><br>[Tuba](models/tuba) |  |  |  |

### Woodwinds

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/piccolo"><img src="models/piccolo/piccolo.png" width="200" alt="Piccolo"></a><br>[Piccolo](models/piccolo) | <a href="models/flute"><img src="models/flute/flute.png" width="200" alt="Flute"></a><br>[Flute](models/flute) | <a href="models/oboe"><img src="models/oboe/oboe.png" width="200" alt="Oboe"></a><br>[Oboe](models/oboe) | <a href="models/cor_anglais"><img src="models/cor_anglais/cor_anglais.png" width="200" alt="English horn"></a><br>[English horn](models/cor_anglais) |
| <a href="models/eb_clarinet"><img src="models/eb_clarinet/eb_clarinet.png" width="200" alt="E-flat clarinet"></a><br>[E-flat clarinet](models/eb_clarinet) | <a href="models/clarinet"><img src="models/clarinet/clarinet.png" width="200" alt="B-flat clarinet"></a><br>[B-flat clarinet](models/clarinet) | <a href="models/bass_clarinet"><img src="models/bass_clarinet/bass_clarinet.png" width="200" alt="Bass clarinet"></a><br>[Bass clarinet](models/bass_clarinet) | <a href="models/contrabass_clarinet"><img src="models/contrabass_clarinet/contrabass_clarinet.png" width="200" alt="Contrabass clarinet"></a><br>[Contrabass clarinet](models/contrabass_clarinet) |
| <a href="models/bassoon"><img src="models/bassoon/bassoon.png" width="200" alt="Bassoon"></a><br>[Bassoon](models/bassoon) | <a href="models/contrabassoon"><img src="models/contrabassoon/contrabassoon.png" width="200" alt="Contrabassoon"></a><br>[Contrabassoon](models/contrabassoon) | <a href="models/saxophone"><img src="models/saxophone/saxophone.png" width="200" alt="Alto saxophone"></a><br>[Alto saxophone](models/saxophone) |  |

### Harp and keyboards

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/harp"><img src="models/harp/harp.png" width="200" alt="Harp"></a><br>[Harp](models/harp) | <a href="models/piano"><img src="models/piano/piano.png" width="200" alt="Grand piano"></a><br>[Grand piano](models/piano) | <a href="models/celesta"><img src="models/celesta/celesta.png" width="200" alt="Celesta"></a><br>[Celesta](models/celesta) |  |

### Percussion

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="models/timpani"><img src="models/timpani/timpani.png" width="200" alt="Timpani"></a><br>[Timpani](models/timpani) | <a href="models/snare_drum"><img src="models/snare_drum/snare_drum.png" width="200" alt="Snare drum"></a><br>[Snare drum](models/snare_drum) | <a href="models/bass_drum"><img src="models/bass_drum/bass_drum.png" width="200" alt="Bass drum"></a><br>[Bass drum](models/bass_drum) | <a href="models/cymbal"><img src="models/cymbal/cymbal.png" width="200" alt="Cymbal"></a><br>[Cymbal](models/cymbal) |
| <a href="models/glockenspiel"><img src="models/glockenspiel/glockenspiel.png" width="200" alt="Glockenspiel"></a><br>[Glockenspiel](models/glockenspiel) |  |  |  |

## Citing

```bibtex
@software{orchestra_menagerie,
  author = {Weng, Zhengyang Kris},
  title  = {Orchestra Menagerie: Playable orchestral instruments for MuJoCo},
  url    = {https://github.com/wengmister/orchestra-menagerie},
  version = {0.0.1},
  year   = {2026}
}
```

## License

Copyright 2026 Zhengyang Kris Weng. Released under the [Apache License 2.0](LICENSE). The layout follows
[MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie). This project is independent of it
and of the instrument makers named in the documentation.
