# Cymbal

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="cymbal.png" width="500" alt="Cymbal">
</p>

An 18 inch suspended cymbal, struck near the rim.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 1.46 kg | 1 plus a free root | 6.25 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `cymbal.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Strike the `strike` site. The model has no mallet or stick.

## Sources and limits

The 1.46 kg mass is one of four listed examples, which range from 1.43 to 1.59
kg. The plate is one moving coordinate at 64 Hz, measured on a different 18
inch cymbal. It does not swing on its stand. The profile and thickness are
estimates.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/percussion.md](../../docs/percussion.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
