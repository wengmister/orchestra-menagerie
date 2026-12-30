# Simulating instruments

Use MuJoCo for scenes where a hand, bow or support touches an instrument. For independent
instruments driven by applied forces, you can also use the [faster solver](#faster-stepping).

## Compose a scene

After [installing the Python package](../README.md#get-started), try attaching a free bow to a
scene with a fixed violin. Removing the violin's root joint holds it in place.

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
  smallest step. Flexible bowed strings need 6.25 µs, brass and woodwinds 125 µs, and keyboards
  500 µs. Each model's README lists its time step.
- **Contact.** Instruments use `contype=2` and `conaffinity=1`. They touch hands, bows and
  floors with MuJoCo's default settings. Two instruments with the same masks ignore one another.
- **Strings.** Read `contact.flex` on the flexible string's side of a contact. Keep the violin's
  [collision settings](modeling/bowed_strings.md#construction-and-checks) when composing a scene.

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
violin.step(160)                                          # 1 ms
print(string.qpos, violin.last_fast_steps)

with Orchestra(preview=True, dt=.010, workers=8) as orchestra:   # all 28, in parallel
    orchestra.step()
```

`step(n)` holds the load for `n` steps. `replay(forces)` applies one row of loads per step.
`model` and `data` are ordinary MuJoCo objects. Gravity is the only model parameter you can
change after creating an `Instrument`.

## How it works

Violin, viola, cello, double bass, harp, timpani, drums, cymbal and glockenspiel have their own solver.
It eliminates the internal accelerations, solves the six coordinates of the free body, and recovers the
rest, with the masses, stiffnesses, integrator and time step of the MuJoCo model. The other 18
instruments are already fast and use MuJoCo.

A string held against the fingerboard at one point is also accelerated: each step runs MuJoCo's
collision detection on the two spans that touch, then solves for the contact. Anything harder returns
to MuJoCo automatically, including several stopped strings, a string that hits the board at several
points, forces in `xfrc_applied` and custom callbacks. The last step of every call always uses MuJoCo.
`last_fast_steps` tells how many steps were accelerated.

**With MuJoCo 4.2 the solver falls back to MuJoCo for pressed strings.** This version reports
a single contact where the faster solver expects two. See [pressed string timings](performance.md#pressed-strings-are-not-always-real-time).

## Agreement with MuJoCo

| Motion | Largest difference in position | in velocity |
| --- | ---: | ---: |
| All 28 instruments, small kicks | 2.5e-12 | 4.9e-10 |
| Random loads on every coordinate, no contact | 1.0e-15 | 1.5e-12 |
| Random loads with one string pressed at 3 to 9 N | 4.4e-09 | 1.4e-05 |

Measured with MuJoCo 4.0.1. Contact counts matched at every check. Differences can grow when a string bounces while the whole
instrument moves. In 4 of 16 such stress cases the velocity drifted by more than 1e-05. Use plain
MuJoCo for reference trajectories.
