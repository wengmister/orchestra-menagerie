# Viola bow

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="viola_bow.png" width="500" alt="Viola bow">
</p>

A rigid viola bow with a typical mass and balance point.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 70 g | 0 plus a free root | 2.5 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `viola_bow.xml`. The
bare bow has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Hold it at the `grip` site. `hair_start` and `hair_end` mark the 650 mm ribbon
and the `hair` geom makes contact with strings. `balance` marks the center of
mass. The stick points along Y and the hair faces −Z.

## Sources and limits

The stick and hair do not bend. No measurement of this kind of bow was found,
so the swing weight (moment of inertia) is scaled from the violin bow and
could be off by about 15%. The balance point is a recommended value, not a
measurement of one bow.

See [how the model was built](../../docs/modeling/bowed_strings.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
