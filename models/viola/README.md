# Viola

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="viola.png" width="500" alt="Viola">
</p>

Four flexible strings that bend, can be pressed onto the fingerboard and touch
the bow, tuned to C3 G3 D4 A4.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 603 g | 324 plus a free root | 2.5 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `viola.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Strings 0 to 3 run from low to high. The vibrating part is 370 mm long. Sites
`string0_nut` and `string0_bridge`, and their counterparts on the other
strings, mark its ends. Each string bends and stretches under contact. Read
joint `string0_14_along` for midpoint motion toward the bridge and tendon
`string0_span_27` for the last span's length. Each string is a flex, so read
`contact.flex` rather than `contact.geom` on its side of a contact.

## Sources and limits

Body shape, support surfaces and inertia are estimates. The string cores are
assumed to take half the diameter.

See [how the model was built](../../docs/modeling/bowed_strings.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
