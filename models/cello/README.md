# Cello

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="cello.png" width="500" alt="Cello">
</p>

Four flexible strings that bend, stop on the fingerboard and touch the bow,
tuned to C2 G2 D3 A3.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 3.22 kg | 216 plus a free root | 6.25 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `cello.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Strings 0 to 3 run from low to high over a 690 mm scale. Sites `string0_nut`
and `string0_bridge`, and their counterparts on the other strings, mark the
ends. Each string is a flex, so read `contact.flex` rather than `contact.geom`
on its side of a contact.

## Sources and limits

Body shape, endpin and inertia are estimates. The string cores are assumed to
take half the diameter.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/bowed.md](../../docs/bowed.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
