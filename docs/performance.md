# Performance

Measured on an Intel Core Ultra 9 285K under Windows 11, with Python 3.12, MuJoCo 4.0.1 and GCC 13.2.
Every block covers 10 ms, so a time below 10 ms is real-time. Run the scripts in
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
python benchmarks/physics.py
```

The [fast solver](mechanics.md) against MuJoCo, for a free instrument with one moving part kicked in
every block.

| ms per 10 ms block | MuJoCo | Fast solver |
| --- | ---: | ---: |
| Violin | 79.9 | 1.77 |
| Double bass | 95.1 | 1.86 |
| Harp | 26.2 | 1.58 |
| Glockenspiel | 13.9 | 0.74 |
| Snare drum | 8.4 | 0.35 |
| Piano, not accelerated | 1.9 | 1.84 |
| All other instruments, not accelerated | below 1.2 | below 1.2 |
| All 28 in eight threads, on a real-time clock | | 4.12, worst 5.54 |

## Pressed strings are not always real-time

```sh
python benchmarks/physics.py --press
```

One string of each instrument is held on the fingerboard with 7 N.

| ms per 10 ms block | Mean | Worst | Late |
| --- | ---: | ---: | ---: |
| Violin | 9.4 | 9.7 | 0 of 19 |
| Viola | 6.9 | 10.1 | 1 of 19 |
| Cello | 9.1 | 29.6 | 4 of 19 |
| Double bass | 10.0 | 29.2 | 6 of 19 |

The slow blocks are bounces, when the solver hands over to MuJoCo. With MuJoCo 4.2 and later it does so
for every pressed string, so these times apply to 4.0 and 4.1 only. A scene with a robot hand runs in
MuJoCo from start to finish, so expect 75 to 95 ms per 10 ms for each instrument with flexible strings. Use
`--rigid-strings` [variants](../CONTRIBUTING.md#change-a-model) when the strings do not need to move.
