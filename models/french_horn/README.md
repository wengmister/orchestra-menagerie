# French horn

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="french_horn.png" width="500" alt="French horn">
</p>

A double horn in F and B-flat with three finger levers, a thumb lever that
switches between F and B-flat, and four rotors linked to them. The right hand
can enter the bell.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 2.59 kg | 8 plus a free root | 125 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `french_horn.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Press the sites `button0` to `button3`. Joints `rotor0` to `rotor3` turn from
0 to π/2 rad. The fourth lever, for the thumb, switches between the F and
B-flat tubing.

## Sources and limits

The outline follows a Yamaha YHR-567GDB, but the rotor sizes are Conn parts.
The levers are too light: published measurements on another horn need about
three times the force at rest and at full travel. Thumb lever layout, inertia
and damping are estimates.

See [how the model was built](../../docs/modeling/rotary_valves.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
