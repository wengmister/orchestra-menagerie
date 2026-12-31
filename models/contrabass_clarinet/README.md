# Contrabass clarinet

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="contrabass_clarinet.png" width="500" alt="Contrabass clarinet">
</p>

Six front keys for the fingers and one rear key for the left thumb. Each key
has its own spring, pad and stop.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 7.7 kg | 7 plus a free root | 125 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `contrabass_clarinet.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Press the sites `button0` to `button5` with the index, middle and ring fingers
of the left and then the right hand. The left thumb presses `button6`, which
opens the register vent, a small hole that shifts the instrument to its upper
range. Joints `key0` to `key6` report the travel in rad.

## Sources and limits

The pad size comes from a bass clarinet and the key forces from a B-flat
clarinet. The low extension keys are left out. The shapes of the neck and bell
are read from a photograph. Seven keys cannot play every chromatic fingering.

See [how the model was built](../../docs/modeling/woodwinds.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
