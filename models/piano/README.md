# Grand piano

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="piano.png" width="500" alt="Grand piano">
</p>

An 88-key concert grand. Every key throws its own hammer, and three pedals
move.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 483 kg | 179 plus a free root | 500 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `piano.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Keys carry MIDI note numbers. Press the sites `key21_touch` to `key108_touch`.
Each key throws a hammer, tracked by the sites `hammer21_crown` to
`hammer108_crown`. Pedals are `pedal_soft`, `pedal_sostenuto` and
`pedal_sustain`.

## Sources and limits

The hammer stays linked to its key: it is not released before the string
(escapement) and does not rebound, and the strings do not move. Every key has
the same inertia, taken from one measured key. The pedals act on nothing in
the model.

See [how the model was built](../../docs/modeling/keyboards.md) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
