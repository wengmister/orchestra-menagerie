# Orchestral percussion

This page records where the numbers in the models come from, and the choices we made. You do not
need it to use the models. The [glossary](../glossary.md#percussion) explains the instrument terms.

Each drumhead, cymbal or bar moves in one direction when struck. Moving the strike point
on the same surface leaves that motion unchanged. The [sound engine](../audio.md#percussion)
uses the impact and damping inputs to generate sound. Supply your own stick or mallet.

## Playing surfaces

Use a fixed root or support the asset in a parent scene. The resting striking
surfaces face +Z. A positive joint displacement in metres moves along −Z.
For a vertical concert bass drum, rotate the asset in the parent scene.

| Asset | Contact site | Passive joints | Reference |
| --- | --- | --- | --- |
| `timpani` | `strike`, 100 mm in from the rim | `head` | D3, one preset tuning |
| `snare_drum` | `strike`, `bottom`, `snare` | `head`, `resonant`, `wires` | 180 and 330 Hz without the wires |
| `bass_drum` | `strike`, `bottom` | `head`, `resonant` | 44 and 104 Hz |
| `cymbal` | `strike` at 82% of radius | `head` | One 64 Hz flexural mode |
| `glockenspiel` | `strike0` … `strike31` | `bar0` … `bar31` | Sounding F5 … C8, A4 = 442 Hz |

Use the generated timestep when attaching these assets. Fine steps are
especially important for the highest bars. The models have no actuators.
Each moving mass `m` receives a linear stiffness `m (2π f)²` and viscous
damping `m 2π f / Q`. The remaining root mass equals the catalog mass less
the moving masses. Body inertias are equivalent boxes. Their centers and
angular response remain uncertain.

The catalog uses `span_mm` for diameter or case width, `mass_g` for the entire
assembly and `density` in kg/m³. In inch-based specifications the conversion
is 25.4 mm per inch. Published dimensions are nominal. Product weights are
in grams after conversion from kg. The preset loss factor is given as a
quality factor `q`. Halving and doubling it tests sensitivity of ring time.
`contact_ms` is the assumed MuJoCo contact solver time constant, with unit
damping ratio. We use a shorter time for the steel bars to resolve a brief
impact. The actual contact depends on both implement and surface. Rim profiles,
decorative features, fastener positions and instrument supports are estimates.

## Drums

A drumhead vibrates in patterns called modes. The pair (m, n) counts the m straight lines and n
circles that stay still, and on a drumhead the edge counts as a circle. In the (0,1) mode the whole
head moves up and down together.

For the film budgets, use [Mylar polyester density](https://www.grafixplastics.com/grafix-plastics/plastic-film-plastic-sheet-faq/mylar_what/mylar_prop/)
of 1.39 g/cm³ and convert each mil to 0.0254 mm. These are representative
head constructions. The catalog does not identify the exact films on any
measured specimen. A flat, taut, clamped circular membrane provides the
effective mass. Multiply the film mass `π R² ρ t` by the area average of
the squared mode shape normalized at the playing point. The
[Bessel roots](https://mathworld.wolfram.com/BesselFunctionZeros.html)
determine that shape. Air and coatings add no separate inertia here.

- [Yamaha TP-6326R](https://europe.yamaha.com/en/musical-instruments/percussion/products/timpani/tp-6300r/index.html)
  supplies the copper bowl family, 26 inch nominal diameter, 85 cm height,
  38 kg mass and A–f range. D3 is a preset within this range, computed from
  440 × 2^(−19/12) Hz. The fixed pedal and eight tension fittings depict one
  setup. There is no live tension linkage. Use the
  [Remo TI-Series](https://remo.com/product/ti-series-hazy) 7.5 mil film.
  A [26 inch timpani experiment](https://www.phys.unsw.edu.au/jw/reprints/timpani.pdf#page=2)
  used strokes about 10 cm from the rim. With `u = 1 − 0.100/0.3302`
  and `a = 3.831705970`, the (1,1) mode `J1(a r/R) cos θ` gives the
  strike-point mass multiplier `J2(a)² / (2 J1(a u)²) = 0.4000394`.
- The [Yamaha CSM-1465 A retail specification](https://www.musicstore.com/en_US/USD/Yamaha-Concert-Snare-CSM-1465-A-14x6-5-Maple/art-DRU0019160-000)
  identifies a 14 × 6.5 inch maple shell, ten rods per side and 3.7 kg
  weight. The listing has a truncated diameter in one bullet. Its heading
  and description agree on 14 inches. Use a
  [10 mil upper head (batter)](https://remo.com/product/ambassador-coated) and a
  [3 mil lower head (snare side)](https://remo.com/product/ambassador-hazy-snare-side).
  [Voigtsberger and Ziegenhals, p. 5](https://www.ifm-zwota.de/snare09.pdf#page=5)
  identify 180 and 330 Hz in-phase and opposed (0,1) motion in a different
  tuning study. A single 4 g moving wire bundle at 290 Hz, Q = 12,
  represents snare contact. The [strainer](#snare-strainer) presses its center
  against the bottom head, where it can push but not pull. Its damping, mass,
  load, tension, condensed geometry and 0.22 ms contact time constant are assumptions.
- The [Yamaha CB-7032](https://usa.yamaha.com/musical-instruments/percussion/products/bass-drums/cb-7000/index.html)
  supplies the 32 × 16 inch birch drum, twelve lugs and 12.4 kg mass.
  Use 10 mil film on both heads as a simplified equal pair.
  [Fletcher and Rossing, *The Physics of Musical Instruments*, §18.9, p. 513](https://link.springer.com/book/10.1007/978-0-387-21603-4)
  give 44 and 104 Hz for the coupled (0,1) modes of an 82 cm bass drum
  with equally tensioned heads. We transfer those values to the 81.28 cm
  model. The stand is separate.

For each double-headed drum the center-normalized (0,1) mass multiplier
is `J1(2.404825558)² = 0.2695141`. Assign both heads the same uncoupled
frequency `f₁` and allow unequal effective masses. A fixed tendon length
`q_head − q_resonant` models air compression with coupling stiffness

```
k_air = (2π)² (f₂² − f₁²) m_head m_resonant / (m_head + m_resonant)
```

In-phase motion leaves that spring slack in the sense of zero extension.
Opposed motion with zero net momentum excites the upper mode. This is a
linear reduction of the observed pair. The enclosed pressure field,
different uncoupled head tunings, vent and shell vibrations remain unresolved.

### Snare strainer

The strainer is the lever that holds the snare wires against the drum. It is on by default and presses the wires against the lower head with 0.5 N. The joints
`wires` and `resonant` have spring references that balance this load, so every joint rests at zero. Switch it off
to drop the wires 10 mm clear of the head, in a variant or in a compiled model.

```sh
python -m orchestra_menagerie.generator --model snare_drum --strainer off --out variants
```

```python
model.qpos_spring[model.joint("wires").qposadr[0]] = .01  # m, positive is down
model.qpos_spring[model.joint("resonant").qposadr[0]] = 0
```

With the strainer off, the drum has the two published frequencies, and the [test](../../tests/test_percussion.py)
checks them that way. With it on, the 4 g of wires ride on a 2.8 g head and change both.

The load is an assumption. To choose it, we dropped a 100 g ball on the head with 20 momenta from 0.007 to 0.1 N s,
the range of strokes in a march. Without any load, wires that hang just below the head hardly move in soft strokes and
stop within some 30 ms after hard ones. `t20` is the time in which the speed of the wires falls by 20 dB.

| Wires | Peak speed in the softest, middle and hardest stroke | `t20` | On the head |
| --- | ---: | ---: | --- |
| No load, 0.1 mm below the head | 0, 0.09, 0.23 m/s | 26 to 31 ms | Touch it now and then |
| **0.5 N** | 0.03, 0.11, 0.25 m/s | 102 to 104 ms | Leave it in the hardest quarter |
| 2 N | 0.03, 0.11, 0.30 m/s | 102 to 104 ms | Never leave it |
| Strainer off | 0 m/s | – | Never touch it |

We use the lighter load because snares that never leave the head cannot strike it. In this model the lower head
moves by 2 to 5 mm when the ball lands at 1 to 3 m/s. The 10 mm drop leaves room for that and has no published source.

## Suspended cymbal

The [18 inch Zildjian suspended cymbal listing](https://cymbal.wiki/wiki/A_Zildjian_18%22_Classic_Orchestral_Suspended)
lists four examples of 1430, 1460, 1578 and 1590 g. The model
uses the 1460 g example. This community record does not say how they were weighed.
The flexural input comes from Perrin, Swallowe, Zietlow and Moore, *The normal modes
of cymbals*, Proceedings of the Institute of Acoustics,
[Figure 4](https://web.archive.org/web/20250429084910/https://www.ioa.org.uk/system/files/proceedings/r_perrin_gm_swallowe_sa_zietlow_tr_moore_the_normal_modes_of_cymbals.pdf#page=3),
whose low-amplitude interferometry on an 18 inch crash cymbal identified
a 64 Hz (3,0) mode, with three still lines and no still circle. A uniform disk trial shape `(r/R)³ cos(3θ)` gives the
effective mass fraction `1/(8 × 0.82⁶)` at the strike site. The 1 mm
sheet, 12 mm hole diameter, turned profile and fixed hub reference are
approximations. The raised center (bell) and the wide surface around it (bow) share the same normal displacement. The
hole remains open through the collidable sectors. The model omits stand
swing, higher modes and the amplitude-dependent transfer between modes.

## Glockenspiel

The [Yamaha YG-1210](https://de.yamaha.com/de/musical-instruments/percussion/products/glockenspiel/yg-1210/specs.html)
specifies high-carbon steel, 31 × 7.8 mm bars, tuning A = 442 Hz, 79 × 48 ×
11 cm dimensions and 15.7 kg **including the case**. Case mass is lumped
into the base, with no separate lid or accessories. We interpret f2–c5 as
[the conventional F5–C8 sounding range](https://preview.vsl.co.at/academy/percussion/glockenspiel),
MIDI 77 through 108. Each frequency is `442 × 2^((midi − 69)/12)` Hz.

Use [AISI 1095](https://www.azom.com/article.aspx?ArticleID=6561) as the
substitute material. The 7.85 g/cm³ density and low end of its 190–210 GPa
elastic modulus range make a pair of adjacent low bars fit the available
case depth. The alloy and exact bar lengths are unknown. For each
[free-free Euler–Bernoulli beam](https://euphonics.org/10-3-1-measuring-stiffness-by-beam-vibration/)
with `b = 4.730040745`, invert the first nonrigid frequency equation.

```
length² = b² thickness sqrt(E/ρ) / (2π sqrt(12) f)
m_center = ρ length width thickness / (sech(b/2) + sec(b/2))²
```

The [free-free mode shape](https://euphonics.org/3-2-1-bending-beams-and-free-free-modes/)
gives 0.6766855 of the bar mass at the center. The remainder belongs to
the frame budget. Decorative pads are near 22.4% and 77.6% of the beam
length. The model omits undercutting, pin compliance and cross-bar coupling.

## Checks

[The tests](../../tests/test_percussion.py) check mass, contact alignment and
clearances, measure each frequency from the free motion, and drop a 25 g ball
at 1 m/s on every strike site. The lower drumheads must respond. The snare wires must rest on the head with
their load, move in soft strokes and keep still with the strainer off. The published frequencies define the stiffness, so
agreement does not validate the models against real instruments.
