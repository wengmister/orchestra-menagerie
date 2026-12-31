# Simulating instruments

Use MuJoCo for scenes where a hand, bow or support touches an instrument. For independent
instruments driven by applied forces, you can also use the [faster solver](#faster-stepping).
The [glossary](glossary.md) explains the music terms on this page.

## Compose a scene

After [installing the Python package](../README.md#get-started), try attaching a free bow to a
scene with a fixed violin. Removing the root joint fixes the violin in place. A free root lets the whole instrument translate and rotate.

```python
import orchestra_menagerie as om

scene = om.get("violin").spec()
scene.delete(scene.joint("root"))
frame = scene.worldbody.add_frame(pos=[.29, .22, .027])
scene.attach(om.get("violin_bow").spec(), prefix="bow/", frame=frame)
model = scene.compile()
```

Run [`python examples/compose_scene.py`](../examples/compose_scene.py) from the repository
root to step the scene and print the first contacts. To add a robot hand, attach its model
with a distinct prefix and keep the instrument free if the robot needs to hold it.

- **Time step.** MuJoCo uses the parent scene's settings. Start with the model that needs the
  smallest step. Catalog bowed strings need 1–6.25 µs, brass and woodwinds 125 µs, and keyboards
  500 µs. The harp uses 10 µs and percussion uses 6.25 µs.
  Each model's README lists its time step. The [lighter string models](#choosing-bowed-strings)
  run at 200 µs and 1 ms.
  Recheck stability after attaching hands or other bodies to the scene.
- **Contact.** Check [which parts stop a fingertip](contact.md) before reusing a grip.
  Instrument parts with `contype=2` and `conaffinity=1` touch hands, bows and floors with
  MuJoCo's default settings. Two parts with the same masks ignore one another.
- **Trumpet.** The [third valve slide](modeling/piston_valves.md#third-valve-slide) follows
  the three valves. Read the `slide` joint separately and pass its position in metres to the sound engine.
- **Strings.** Read `contact.flex` on the flexible string's side of a contact. Keep the violin's
  [collision settings](modeling/bowed_strings.md#construction-and-checks) when composing a scene.

## Press and pull a string

A rigid robot tip can push the string down, move it sideways or drag it along its
length. The string stretches even if the tip has no soft pad. Any deformation of
the pad must come from the hand model. The [vibrato experiment](vibrato.md) adds
its own fingertip only for that experiment.

Use the instrument's timestep for the whole scene. Violin uses 1 µs, viola 2.5 µs,
cello 6.25 µs and double bass 5 µs. Look up joints by name, because their positions in
the state array depend on the string model. For example, `string2_9_along` on the full
violin and `string2_5_along` on the intermediate violin measure displacement toward the bridge
at a quarter of the A string's length. Strings are numbered from zero, low to high.
`StringSensor` finds that point on either grid.

```python
import mujoco as mj
import orchestra_menagerie as om
from orchestra_menagerie.mechanics import StringSensor

model = om.load("violin")
data = mj.MjData(model)
sensor = StringSensor(model, 2)  # A string
mj.mj_forward(model, data)
reading = sensor.read(data)
print(reading.axial_m, reading.bridge_tension_N)
```

In a combined scene pass the instrument's attachment prefix, for example
`StringSensor(model, 2, prefix="left/")`. Read geometry and contacts at the same
instant. A **stopped** string is one that a finger presses onto the fingerboard. For it, pass the
measured contact distance from the nut (the ridge at the peg end) as
`sensor.read(data, stop_m)`. Use the resulting `sound_stop_m` and the measured
normal force in an [audio finger contact](audio.md#bowed-strings). Omit that
contact when the string is free.

The **acoustic stop** is the distance from the nut that gives the sound model
the same wave travel time as the stretched string. It can differ from the physical
point where the finger touches the string. The sensor applies no force.

## Faster stepping

The optional solver speeds up individual instruments with flexible strings, bars or drumheads.
Use it for independent trials with forces applied through `data.qfrc_applied`. For a robot
grasping an instrument, step the combined scene with MuJoCo. See the [timings](performance.md)
for examples of both workloads.

Build the solvers with GCC or a compatible compiler.

```sh
python -m orchestra_menagerie.build
```

```python
from orchestra_menagerie.mechanics import Instrument, Orchestra

violin = Instrument("violin", preview=True)               # preview=True turns gravity off
string = violin.data.joint("string1_14_side")
string.qfrc_applied[0] = .03                              # N at the middle of the D string
violin.step(1000)                                         # 1 ms
print(string.qpos, violin.last_fast_steps)

with Orchestra(preview=True, dt=.010, workers=8) as orchestra:   # all 28, in parallel
    orchestra.step()
```

`step(n)` holds the load for `n` steps. `replay(forces)` applies one row of loads per step.
`model` and `data` are ordinary MuJoCo objects. Gravity is the only model parameter you can
change after creating an `Instrument`.

### Choosing bowed strings

The violin, viola, cello and double bass use the full reference model by default. The lighter
versions run faster and leave out part of the behavior.

| Strings | Generator option | Time step | String coordinates | Stretch lengthwise | Use for |
| --- | --- | ---: | ---: | --- | --- |
| Full | none | 1 to 6.25 µs | 324 | Yes | Reference results, free vibration and plucking |
| Intermediate | `--intermediate-strings` | 200 µs | 132 | Yes | Pressing, sliding and rolling a finger |
| [Training](training_strings.md) | `--training-strings` | 1 ms | 16 | No | Fast tests with a finger and a bow |
| Rigid | `--rigid-strings` | 1 ms | 0 | No | Tasks that do not need the strings to move |

The intermediate strings keep the full model's lengthwise motion with fewer moving points per string.
Use `python -m orchestra_menagerie.generator --intermediate-strings --out variants`
to generate all four MuJoCo XML models, or add `--model cello` to select one.

```python
from orchestra_menagerie.mechanics import Instrument, Orchestra

violin = Instrument("violin", preview=True, intermediate_strings=True)
violin.data.joint("string1_8_side").qfrc_applied[0] = .03  # midpoint of the D string
violin.step(round(.010 / violin.model.opt.timestep))     # 50 ticks

with Orchestra(preview=True, intermediate_strings=True) as orchestra:
    orchestra.step()  # all players advance 10 ms
```

In a group this changes every bowed instrument, including repeated parts such as
`{"first": "violin", "second": "violin"}`. Other players keep their catalog models.
Each intermediate instrument uses 132 string coordinates and 50 ordinary MuJoCo
steps per 10 ms. Its `last_fast_steps` is zero. The full violin uses 324 string
coordinates and 10,000 steps per 10 ms, usually with 9,999 native solver steps in free motion.
The calibrated [violin fingertip](violin_transfer.md) is specific to the violin.
The reduced grid and added inertia change rapid transients and free vibration.
Recompute load indices and the number of rows for `replay` when switching models.
For a full model whose strings do not stretch, use `xml("violin", longitudinal=False)` from
`orchestra_menagerie.generator`.

## How it works

Violin, viola, cello, double bass, harp, timpani, drums, cymbal and glockenspiel have their own solver.
It eliminates the internal accelerations, solves the six coordinates of the free body, and recovers the
rest, with the masses, stiffnesses, integrator and time step of the MuJoCo model. It also solves the
contact between the snare wires and the lower head. The other 18 instruments are already fast and use MuJoCo.

On MuJoCo 4.0 and 4.1 a single stop can also be accelerated. Each step runs MuJoCo's
collision detection on the two spans that touch, then solves for the contact. Anything harder returns
to MuJoCo automatically, including several stopped strings, a string that hits the board at several
points, forces in `xfrc_applied` and custom callbacks. The last step of every call always uses MuJoCo.
`last_fast_steps` tells how many steps were accelerated.

**With MuJoCo 4.2 the solver falls back to MuJoCo for pressed strings.** This version reports
one contact at a shared vertex. When a possible impact is detected the block restarts
in MuJoCo so that roundoff in the approach cannot change the selected edge. See [pressed string timings](performance.md#pressed-strings-are-not-always-real-time).

## Agreement with MuJoCo

The [solver tests](../tests/test_mechanics.py) compare free motion, the first impact,
sustained and moving loads, release, and simultaneous stops against plain MuJoCo.
They check positions, velocities, contact identities and constraint forces. Use
MuJoCo for reference trajectories. Small differences can grow through repeated
impacts and through the nonlinear bow friction model.

The sound comparison checks unrounded bow and finger controls, sound level
and the frequency of the strongest spectral peak. For the waveform check
it reads both runs at 1 µm position and 1 µm/s speed resolution. This rounding is confined to the test. It makes no claim of identical
waveforms from slightly different unrounded inputs.
