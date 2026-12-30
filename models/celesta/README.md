# Celesta

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="celesta.png" width="500" alt="Celesta">
</p>

A 56-key celesta in the outline of a Yamaha CEL-56P. Every key throws its own
hammer.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 72 kg | 113 plus a free root | 500 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `celesta.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Keys carry MIDI note numbers. Press the sites `key60_touch` to `key115_touch`.
Each key throws a hammer, tracked by the sites `hammer60_crown` to
`hammer115_crown`.

## Sources and limits

No touch measurements of a celesta were found, so the action is a copy of the
piano action. The bars do not move, and the pedal acts on nothing in the
model.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/keyboards.md](../../docs/keyboards.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
