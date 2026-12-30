# Snare drum

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="snare_drum.png" width="500" alt="Snare drum">
</p>

A 14 by 6.5 inch snare drum with two coupled heads and one bundle of snare
wires that can lift off and rattle.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 3.7 kg | 3 plus a free root | 6.25 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `snare_drum.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Strike the `strike` site. Joint `wires` reports the motion of the snare wires.
The model has no mallet or stick.

## Sources and limits

Each head is one moving coordinate at its center. The frequencies come from
other drums. Wire tension and clearance are assumed.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/percussion.md](../../docs/percussion.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
