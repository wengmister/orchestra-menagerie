# Tenor trombone

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="trombone.png" width="500" alt="Tenor trombone">
</p>

A tenor trombone with a freely sliding outer handslide and a thumb-operated
valve (F attachment) that lowers the pitch.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 2.02 kg | 3 plus a free root | 125 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `trombone.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Hold the fixed brace at `support` and move the handslide at `grip`. Joint
`slide` extends from 0 to 0.61 m. Press the site `button0`. Joints `rotor0`
turn from 0 to π/2 rad.

## Sources and limits

Dimensions and masses follow a historical Bach 42B catalog. Slide friction is
an estimate, and a stop keeps the slide from coming off. The trigger mechanism
is borrowed from the horn model.

See [how the model was built](../../docs/modeling/trombones.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
