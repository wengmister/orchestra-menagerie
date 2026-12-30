# Glockenspiel

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="glockenspiel.png" width="500" alt="Glockenspiel">
</p>

A 32-bar glockenspiel from F5 to C8 in a case, with every bar struck
separately.

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| 15.7 kg | 32 plus a free root | 6.25 µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `glockenspiel.xml`. The
bare instrument has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

Strike the sites `strike0` to `strike31`, one per bar. The model has no mallet
or stick.

## Sources and limits

Each bar is one moving coordinate at its center. Bar lengths are computed from
the pitch. Damping is an estimate.

Dimensions, masses and stiffnesses are traced to their sources in
[docs/percussion.md](../../docs/percussion.md).

## License

This model is released under an [Apache-2.0 License](LICENSE).
