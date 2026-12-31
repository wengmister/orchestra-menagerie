# Bass trombone

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="bass_trombone.png" width="500" alt="Bass trombone">
</p>

A bass trombone with a freely sliding outer handslide and two independent
thumb-operated valves in F and G-flat.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 2.56 kg | 5 plus a free root | 125 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `bass_trombone.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Hold the fixed brace at `support` and move the handslide at `grip`. Joint
`slide` extends from 0 to 0.61 m. Press the sites `button0` to `button1`.
Joints `rotor0` to `rotor1` turn from 0 to π/2 rad.

## Sources and limits

Bore and bell follow a Bach 50B3. Total mass is the middle of a published
range, the slide reach comes from the tenor, and both valve mechanisms are
borrowed from the horn model.

See [how the model was built](../../docs/modeling/trombones.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
