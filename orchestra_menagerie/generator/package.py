"""Write the self-contained folder of each model: MJCF, scene, notes and preview."""
import textwrap

from .. import get
from .._data import MODELS, MODELS_DIR, ROOT
from . import xml
from .provenance import RECORD

# Preview centre in metres, extent in metres, azimuth and elevation in degrees.
# Fitted to the visible geometry in a 3:2 view using MuJoCo's free camera.
VIEWS = {
    "violin": (0.2224, -0.0187, -0.0613, 0.3639, 112, -64),
    "viola": (0.2549, -0.0216, -0.071, 0.4147, 112, -64),
    "cello": (0.5947, 0.0047, -0.1337, 0.9348, 112, -64),
    "double_bass": (0.8059, -0.0197, -0.2468, 1.3105, 112, -64),
    "violin_bow": (0.0008, -0.3369, -0.0031, 0.4749, 11, -22),
    "viola_bow": (0.0008, -0.3655, -0.0031, 0.4847, 11, -22),
    "cello_bow": (0.0008, -0.3320, -0.0050, 0.4652, 11, -22),
    "double_bass_bow": (0.0008, -0.3145, -0.0110, 0.4626, 11, -22),
    "french_horn": (0.0539, -0.0836, -0.0318, 0.4309, 72, -77),
    "trombone": (0.393, 0.0317, -0.0841, 0.6498, 118, -46),
    "bass_trombone": (0.39, 0.0352, -0.0866, 0.652, 118, -46),
    "trumpet": (-0.109, 0.0076, -0.0521, 0.3174, -59, -16),
    "tuba": (0.1216, -0.0143, -0.1551, 1.0056, 63, -16),
    "timpani": (0.03, -0.0565, -0.4437, 1.099, 116, -28),
    "snare_drum": (0.0231, -0.0159, -0.1082, 0.3934, 116, -36),
    "bass_drum": (0.0164, -0.0388, -0.2611, 0.8497, 116, -36),
    "cymbal": (0.0141, -0.0295, -0.0444, 0.3247, 116, -36),
    "glockenspiel": (0.0056, -0.0539, -0.1186, 0.628, 116, -36),
    "harp": (0.463, -0.0079, 0.9081, 2.0549, 66, -12),
    "piano": (-0.186, 0.9068, 0.4495, 2.3616, 132, -31),
    "celesta": (0.0521, 0.347, 0.5275, 1.4057, 132, -31),
    "flute": (0.2956, 0.002, -0.0042, 0.4308, 109, -58),
    "piccolo": (0.1196, 0.0002, -0.002, 0.2021, 109, -58),
    "oboe": (0.2962, -0.0145, 0.0056, 0.4002, 109, -58),
    "cor_anglais": (0.3822, -0.0272, 0.009, 0.5829, 109, -58),
    "clarinet": (0.285, -0.0137, -0.0045, 0.4216, 109, -58),
    "bass_clarinet": (0.5706, 0.0598, 0.0118, 0.7085, 109, -22),
    "eb_clarinet": (0.2, -0.0099, -0.0052, 0.3135, 109, -58),
    "contrabass_clarinet": (0.8201, 0.0703, 0.0181, 1.019, 109, -22),
    "bassoon": (0.2756, 0.0347, -0.0063, 0.8425, 109, -58),
    "contrabassoon": (0.4101, 0.1824, -0.051, 0.9471, 109, -58),
    "saxophone": (0.2789, 0.0452, 0.0612, 0.4058, 109, -22),
}
# Key into the same source list used to check each model's parameters.
MODEL_GUIDES = {
    "bowed": "setup", "bow": "setup", "piston": "brass", "slide": "slide",
    "rotary": "rotary", "percussion": "percussion-data", "keyboard": "keys",
    "harp": "keys", "woodwind": "ww",
}


def scene(name):
    x, y, z, extent, azimuth, elevation = VIEWS[name]
    return f"""<mujoco model="{name} preview">
  <include file="{name}.xml"/>
  <option gravity="0 0 0"/>
  <statistic center="{x} {y} {z}" extent="{extent}"/>
  <visual>
    <global azimuth="{azimuth}" elevation="{elevation}"/>
    <headlight ambient=".39 .39 .39" diffuse=".47 .47 .47" specular=".24 .24 .24"/>
  </visual>
  <asset>
    <texture type="skybox" builtin="gradient" rgb1=".11 .15 .18" rgb2=".19 .25 .28"
             width="256" height="1536"/>
  </asset>
  <worldbody>
    <light type="directional" dir="-.6 .5 -1" diffuse=".37 .35 .32" specular=".32 .3 .26"/>
  </worldbody>
</mujoco>
"""


def handles(name):
    """How to touch the model and which named elements report the result."""
    p = MODELS[name]
    family = p["family"]
    if family == "bowed":
        return (f"Strings 0 to 3 run from low to high. The vibrating part is {p['scale_mm']} mm long. Sites "
                "`string0_nut` and `string0_bridge`, and their counterparts on the other strings, "
                "mark its ends. Each string bends and stretches under contact. Read "
                "joint `string0_14_along` for midpoint motion toward the bridge and "
                "tendon `string0_span_27` for the last span's length. Each string is a flex, so read "
                "`contact.flex` rather than "
                "`contact.geom` on its side of a contact.")
    if family == "bow":
        return (f"Hold it at the `grip` site. `hair_start` and `hair_end` mark the {p['hair_mm']} mm "
                "ribbon and the `hair` geom makes contact with strings. `balance` marks the center of mass. "
                "The stick points along Y and the hair faces −Z.")
    if family == "piston":
        n = p["valves"]-1
        text = (f"Press the sites `button0` to `button{n}`. Joints `valve0` to `valve{n}` report the "
                f"travel, from 0 to {p['travel_mm']*.001:g} m. Springs return the pistons.")
        if "slide_mm" in p:
            text += (f" Joint `slide` moves the third valve slide out by up to {p['slide_mm']*.001:g} m. Put a finger "
                     "through the `ring` site. `saddle` supports the thumb.")
        return text
    if family in ("rotary", "slide"):
        count = len(p["rotors_mm"])
        rotors = "`rotor0`" if count == 1 else f"`rotor0` to `rotor{count-1}`"
        text = (f"Press the sites `button0` to `button{count-1}`. " if count > 1 else "Press the site `button0`. ")
        text += f"Joints {rotors} turn from 0 to π/2 rad."
        if family == "rotary":
            return text+" The fourth lever, for the thumb, switches between the F and B-flat tubing."
        return (f"Hold the fixed brace at `support` and move the handslide at `grip`. Joint `slide` "
                f"extends from 0 to {p['travel_mm']*.001:g} m. ")+text
    if family == "woodwind":
        thumb = "closes the thumb hole" if name in ("flute", "piccolo") else ("opens the register "
                 "vent, a small hole that shifts the instrument to its upper range")
        return ("Press the sites `button0` to `button5` with the index, middle and ring fingers of the "
                f"left and then the right hand. The left thumb presses `button6`, which {thumb}. "
                "Joints `key0` to `key6` report the travel in rad.")
    if family == "keyboard":
        first, last = p["first_midi"], p["first_midi"]+p["keys"]-1
        pedal = " Pedals are `pedal_soft`, `pedal_sostenuto` and `pedal_sustain`." if name == "piano" else ""
        return (f"Keys carry MIDI note numbers. Press the sites `key{first}_touch` to `key{last}_touch`. "
                f"Each key throws a hammer, tracked by the sites `hammer{first}_crown` to `hammer{last}_crown`.{pedal}")
    if family == "harp":
        return ("Pull a string sideways along Y and let go. Joints are named by MIDI note, from `pluck24` "
                "in the bass. Seven pedals, `pedal_D` to `pedal_A`, move freely but do not retune the strings.")
    site = "the sites `strike0` to `strike31`, one per bar" if name == "glockenspiel" else "the `strike` site"
    wires = (" The snare wires rest on the lower head and joint `wires` reports their motion."
             if name == "snare_drum" else "")
    return f"Strike {site}.{wires} The model has no mallet or stick."


def readme(name):
    """Facts come from the compiled model, sources and limits from the record."""
    asset, record = get(name), RECORD["models"][name]
    guide = RECORD["sources"][MODEL_GUIDES[asset.family]]
    m = asset.model()
    mass = m.body_mass.sum()
    weight = f"{mass:.3g} kg" if mass >= 1 else f"{1000*mass:.3g} g"
    bare = "bow" if asset.family == "bow" else "instrument"
    paragraph = lambda text: textwrap.fill(text, 78, break_long_words=False, break_on_hyphens=False)
    return f"""# {asset.display_name}

Requires MuJoCo 4.0.1 or later.

<p float="left">
  <img src="{name}.png" width="500" alt="{asset.display_name}">
</p>

{paragraph(record["scope"].rstrip(".") + ".")}

| Mass | Moving coordinates | Time step |
| --- | --- | --- |
| {weight} | {m.nv-6} plus a free root | {1e6*m.opt.timestep:g} µs |

## Use

`scene.xml` adds lights, a camera view and zero gravity to `{name}.xml`. The
bare {bare} has no support, so it falls until something holds it.

```sh
python -m mujoco.viewer --mjcf scene.xml
```

{paragraph(handles(name))}

## Sources and limits

{paragraph(record["limits"])}

See [how the model was built](../../{guide}) for dimensions, forces and sources.

## License

This model is released under an [Apache-2.0 License](LICENSE).
"""


def render(entry):
    """Render the actual scene using the default viewer camera."""
    import mujoco
    import numpy as np
    from PIL import Image

    model = entry.model("scene")
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    width, height = 1080, 720
    model.vis.global_.offwidth, model.vis.global_.offheight = width, height
    camera = mujoco.MjvCamera()
    mujoco.mjv_defaultFreeCamera(model, camera)
    with mujoco.Renderer(model, width=width, height=height, max_geom=3200) as renderer:
        renderer.update_scene(data, camera=camera)
        renderer.enable_depth_rendering()
        mask = renderer.render() < .95*model.vis.map.zfar*model.stat.extent
        rows, cols = np.nonzero(mask)
        if not rows.size or min(rows.min(), cols.min(), height-rows.max(), width-cols.max()) < 8:
            raise ValueError(f"Empty or clipped preview for {entry.name}")
        renderer.disable_depth_rendering()
        image = Image.fromarray(renderer.render())
    image.save(entry.path / f"{entry.name}.png")


def write(name, *, picture=False):
    """Regenerate one folder. LICENSE and CHANGELOG.md are kept by hand."""
    folder = MODELS_DIR/name
    folder.mkdir(exist_ok=True)

    def save(filename, text):
        (folder/filename).write_text(text, encoding="utf8", newline="\n")

    save(f"{name}.xml", xml(name))
    save("scene.xml", scene(name))
    save("README.md", readme(name))
    if not (folder/"LICENSE").exists():
        save("LICENSE", (ROOT.parent/"LICENSE").read_text(encoding="utf8"))
    if picture:
        render(get(name))
    return folder
