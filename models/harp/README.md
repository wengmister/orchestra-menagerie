# Harp

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="harp.png" width="500" alt="Harp">
</p>

A 47-string concert harp from C1 to G7. Every string can be pulled sideways
and released, and seven pedals move.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 39 kg | 54 plus a free root | 10 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `harp.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Pull a string sideways along Y and let go. Joints are named by MIDI note, from
`pluck24` in the bass. Seven pedals, `pedal_D` to `pedal_A`, move freely but
do not retune the strings.

## Sources and limits

Each string is one moving coordinate at the usual plucking point, in one
direction. String dimensions combine two makers. The pedals do not change the
pitch.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/keyboards.md](../../docs/keyboards.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
