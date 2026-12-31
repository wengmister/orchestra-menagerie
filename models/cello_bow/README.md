# Cello bow

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="cello_bow.png" width="500" alt="Cello bow">
</p>

A rigid cello bow with the mass, length and balance point of one real bow.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 80.3 g | 0 plus a free root | 6.25 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `cello_bow.xml`. The
bare bow has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Hold it at the `grip` site. `hair_start` and `hair_end` mark the 600 mm ribbon
and the `hair` geom makes contact with strings. `balance` marks the center of
mass. The stick points along Y and the hair faces −Z.

## Sources and limits

The stick and hair do not bend. No measurement of this kind of bow was found,
so the swing weight (moment of inertia) is scaled from the violin bow and
could be off by about 15%.

See [how the model was built](../../docs/modeling/bowed_strings.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
