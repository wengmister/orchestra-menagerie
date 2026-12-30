# Piccolo

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="piccolo.png" width="500" alt="Piccolo">
</p>

Six front keys for the fingers and one rear key for the left thumb. Each key
has its own spring, pad and stop.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 165 g | 7 plus a free root | 125 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `piccolo.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Press the sites `button0` to `button5` with the index, middle and ring fingers
of the left and then the right hand. The left thumb presses `button6`, which
closes the thumb hole. Joints `key0` to `key6` report the travel in rad.

## Sources and limits

Pad openings follow a Yamaha service manual. The key forces are those of a
flute. Trill keys and linkages are left out. Seven keys cannot play every
chromatic fingering.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/woodwinds.md](../../docs/woodwinds.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
