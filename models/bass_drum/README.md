# Bass drum

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="bass_drum.png" width="500" alt="Bass drum">
</p>

A 32 by 16 inch concert bass drum with two coupled heads, struck at the
center.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 12.4 kg | 2 plus a free root | 6.25 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `bass_drum.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Strike the `strike` site. The model has no mallet or stick.

## Sources and limits

Each head is one moving coordinate at its center. The tuning comes from a
similar drum. There is no stand.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/percussion.md](../../docs/percussion.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
