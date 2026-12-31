# Violin bow

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="violin_bow.png" width="500" alt="Violin bow">
</p>

A rigid violin bow with the measured mass, balance point and swing weight
(moment of inertia) of one laboratory bow with test masses attached.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 60 g | 0 plus a free root | 1 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `violin_bow.xml`. The
bare bow has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Hold it at the `grip` site. `hair_start` and `hair_end` mark the 647 mm ribbon
and the `hair` geom makes contact with strings. `balance` marks the center of
mass. The stick points along Y and the hair faces −Z.

## Sources and limits

The stick and hair do not bend. Rotation about the long axis is an estimate.
The stick and hair lengths come from a different bow than the mass and
balance.

See [how the model was built](../../docs/modeling/bowed_strings.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
