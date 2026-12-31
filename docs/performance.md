# Performance

Unless otherwise indicated, measured on an Intel Core Ultra 9 285K under Windows 11,
with Python 3.12, MuJoCo 4.0.1 and GCC 13.2.
Each block covers 10 ms. A mean below 10 ms can still hide late blocks. Run the scripts in
[`benchmarks`](../benchmarks) to measure your machine.

## Sound

```sh
python benchmarks/audio.py
```

| ms per 10 ms block | Mean | 99th percentile | Worst | Late |
| --- | ---: | ---: | ---: | ---: |
| Double bass, the most expensive voice | 1.14 | 1.47 | 1.58 | 0 of 300 |
| All 28 voices, seven worker processes | 2.67 | 3.34 | 4.14 | 0 of 300 |
| The same on a real-time clock | 3.41 | 4.47 | 4.62 | 0 of 300 |

## Stepping

```sh
python benchmarks/physics.py --blocks 12 --seconds 1
```

These timings include the longitudinal motion of the strings. Each instrument
moves freely with one part kicked every block. The table shows mean times over
11 blocks after warm-up. Other validation jobs were running on the same machine,
so treat these as an indication of cost.

| ms per 10 ms block | MuJoCo | [Fast solver](mechanics.md) |
| --- | ---: | ---: |
| Violin | 816.6 | 16.6 |
| Viola | 333.0 | 7.0 |
| Cello | 137.0 | 3.1 |
| Double bass | 176.6 | 3.5 |
| Harp | 29.3 | 1.8 |
| Glockenspiel | 15.8 | 0.9 |
| Snare drum | 9.0 | 0.4 |
| Piano, using MuJoCo in both runs | 2.0 | 2.1 |

**Full orchestra physics missed all 100 deadlines in both runs.** One second of
motion with 28 instruments and eight threads took about 1.73 seconds. A second
run after the other simulations finished took about 1.70 seconds. The violin's
1 µs step alone requires 10,000 updates per block. The largest differences
from MuJoCo across all solo runs were 2.5e-12 in position and 2.6e-09 in velocity.
The separate audio benchmark above uses prescribed gestures.

### Changing the four bowed instruments

```sh
python benchmarks/physics.py --ensemble-only --blocks 100 --seconds 3
python benchmarks/physics.py --ensemble-only --blocks 100 --seconds 3 --intermediate-strings
```

The extra axis increases each bowed instrument's string coordinates from
216 to 324. The violin's stiff axial springs require a step of 1 µs instead of 6.25 µs.
That raises the number of updates per block from 1,600 to 10,000. Even when
9,999 of them use the native solver, the violin alone can exceed the budget.

[Intermediate strings](mechanics.md#choosing-bowed-strings) reduce the grid and
add joint inertia so MuJoCo can take 50 steps of 200 µs. All four bowed instruments
use the reduced grid. The other 24 players keep their catalog models.
The benchmark applies the same velocity increment at the midpoint of each instrument's
second string on either grid. It measures work in consecutive blocks, then counts
late finishes on a fixed schedule including wake-up delay and backlog.

On Windows with Python 3.13 and MuJoCo 4.2.0 we ran the two commands above,
then repeated them in reverse order. Each run used eight workers on a busy
machine. Other jobs, including CUDA kernel compilation, competed for CPU time.

| Bowed instruments | Mean work for all 28 over 100 blocks | Late finishes across 300 paced blocks |
| --- | ---: | ---: |
| Full | 20.27 and 20.43 ms | 300 and 300 |
| Intermediate | 5.52 and 5.16 ms | 79 and 81 |

The intermediate ensemble stayed under 10 ms on average. Occasional long
blocks still delayed subsequent ones. In an earlier test changing only the
violin, the full viola became the slowest player and the group averaged
9.10 and 9.14 ms. That test had a different background load.

These independent scenes contain no hands, external contacts or audio.
See the [finger and sound test](violin_transfer.md#real-time-test) for a single violin.

## Pressed strings are not always real-time

```sh
python benchmarks/physics.py --press --blocks 20
```

One string of each instrument is held on the fingerboard with 7 N.

| ms per 10 ms block | Mean | Worst | Late |
| --- | ---: | ---: | ---: |
| Violin | 71.3 | 73.8 | 19 of 19 |
| Viola | 20.7 | 29.7 | 19 of 19 |
| Cello | 11.8 | 42.3 | 4 of 19 |
| Double bass | 15.0 | 43.4 | 7 of 19 |

These numbers use the accelerated solver with MuJoCo 4.0.1. Impacts and bounces
can require the full solver. With MuJoCo 4.2 and later a possible board impact
returns the whole block to MuJoCo. A robot in the same scene as an instrument
uses MuJoCo throughout. The [training strings](training_strings.md) take about 0.1 ms per 10 ms of motion. Use [rigid string variants](../CONTRIBUTING.md#change-a-model)
only when the task does not require the strings to move.
