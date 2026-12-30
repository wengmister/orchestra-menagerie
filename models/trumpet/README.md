# Trumpet

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="trumpet.png" width="500" alt="Trumpet">
</p>

A B-flat trumpet with three spring-return pistons and 16 mm of valve travel.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 1.07 kg | 3 plus a free root | 125 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `trumpet.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Press the sites `button0` to `button2`. Joints `valve0` to `valve2` report the
travel, from 0 to 0.016 m. Springs return the pistons.

## Sources and limits

Valve travel and total mass follow a Yamaha YTR-1335, while the springs are
generic replacement parts. The bottom force of 1.6 N is 43% below one informal
force-gauge reading on a student trumpet. The 43 g piston is an estimate from
forum reports, and a patent gives 45 to 60 g for typical trumpet pistons.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/valves.md](../../docs/valves.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
