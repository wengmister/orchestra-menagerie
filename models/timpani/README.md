# Timpani

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="timpani.png" width="500" alt="Timpani">
</p>

A 26 inch timpano tuned to D3, struck 100 mm from the rim.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 38 kg | 1 plus a free root | 6.25 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `timpani.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Strike the `strike` site. The model has no mallet or stick.

## Sources and limits

The head is one moving coordinate at the strike point, so other strike points
do not respond. The pedal does not change the pitch.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/percussion.md](../../docs/percussion.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
