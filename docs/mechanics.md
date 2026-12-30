# Faster stepping

Strings, bars and drumheads need time steps of 6 to 10 µs, so a single violin runs about eight times
slower than real time in MuJoCo. `orchestra_menagerie.mechanics` solves the internal motion of one
instrument directly and stays real-time.

```sh
pip install "git+https://github.com/wengmister/orchestra-menagerie@v0.0.1"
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

## Use it for

A single instrument that moves freely and is loaded through `data.qfrc_applied`. `step(n)` holds the
load for `n` steps, and `replay(forces)` applies one row of loads per step. `model` and `data` are
ordinary MuJoCo objects. Do not change model parameters after creating an `Instrument`, except gravity.

## Do not use it for

Scenes with a robot, a bow, a stand, a floor or several touching instruments. Attach the models to one
[MuJoCo scene](../README.md#compose-a-scene) and step it with MuJoCo.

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

**MuJoCo 4.2 and later do not accelerate pressed strings.** They report a stopped string as one contact
instead of two, which this solver does not recognize yet. Results stay correct, but a pressed string
takes as long as in MuJoCo. Everything else is as fast as before.

## Agreement with MuJoCo

| Motion | Largest difference in position | in velocity |
| --- | ---: | ---: |
| All 28 instruments, small kicks | 2.5e-12 | 4.9e-10 |
| Random loads on every coordinate, no contact | 1.0e-15 | 1.5e-12 |
| Random loads with one string pressed at 3 to 9 N | 4.4e-09 | 1.4e-05 |

Measured with MuJoCo 4.0.1. Contact counts matched at every check. Differences can grow when a string bounces while the whole
instrument moves: in 4 of 16 such stress cases the velocity drifted by more than 1e-05. Use plain
MuJoCo for reference trajectories.
