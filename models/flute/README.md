# Flute

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="flute.png" width="500" alt="Flute">
</p>

Six front keys for the fingers and one rear key for the left thumb. Each key
has its own spring, pad and stop.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 417 g | 7 plus a free root | 125 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `flute.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Press the sites `button0` to `button5` with the index, middle and ring fingers
of the left and then the right hand. The left thumb presses `button6`, which
closes the thumb hole. Joints `key0` to `key6` report the travel in rad.

## Sources and limits

Pad openings and forces follow a Yamaha service manual. Real flutes link the G
and B keys to their neighbors. Seven keys cannot play every chromatic
fingering.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/woodwinds.md](../../docs/woodwinds.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
