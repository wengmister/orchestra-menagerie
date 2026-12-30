# Tuba

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="tuba.png" width="500" alt="Tuba">
</p>

A BB-flat tuba with four spring-return pistons and 25.8 mm of valve travel.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 10 kg | 4 plus a free root | 125 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `tuba.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Press the sites `button0` to `button3`. Joints `valve0` to `valve3` report the
travel, from 0 to 0.0258 m. Springs return the pistons.

## Sources and limits

The outline and mass follow a Yamaha YBB-321. The springs are parts for other
tubas, the travel comes from an old Conn, and the 110 g pistons are an
estimate.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/valves.md](../../docs/valves.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
