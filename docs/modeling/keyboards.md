# Harp, piano and celesta

This page records where the numbers in the models come from, and the choices we made. You do not
need it to use the models. The [glossary](../glossary.md#harp-and-keyboards) explains the instrument terms.

All names below use **sounding MIDI numbers**, including the celesta.

## Harp

The floor is Z = 0. X runs from the pillar toward the player. Each string has
a +Y slide named `pluck<MIDI>`, in meters. For example, apply a lateral load
at `string62_touch` to deflect D4. The `_touch` point is on the string axis.
Approach from −Y and allow for the string radius. Only the pluck capsule
(16 mm between its cap centers) collides. A spatial tendon draws the two spans
to the `_bridge` and `_nut` sites. It adds no second spring.

* The [Salvi Aurora specification](https://www.salviharps.com/harp/Aurora/)
  gives 39 kg, 187 cm height, 100 cm width, 55 cm soundboard and 47 strings.
  Use the metric web specification throughout. The instrument is a composite.
* [Vienna Symphonic Library](https://www.vsl.co.at/academy/strings/harp)
  describes the 150 cm low string, 47 strings tuned to a seven-note scale, their
  colors and the double action, in which a pedal raises its strings by one or
  two semitones. We use the natural setting C1 to G7 (MIDI 24 to 103). The 150 cm
  figure sets the bass endpoint at this setting. Exact tuning of the lowest
  strings and exclusions from pedal control vary between instruments.
* [Chadefaux et al., JASA 131, Table I and Eq. 4](https://www.lam.jussieu.fr/Publications/Articles/JASA_Chadefaux_2012.pdf#page=3)
  describe a CAMAC Atlantide Prestige study. The four published gut strings
  below are sorted by **frequency** to avoid ambiguity in octave and string
  numbering. These are scale inputs. They cannot also validate this model.

| D-flat (Hz) | MIDI | Length (mm) | Tension (N) | Diameter (mm) |
| ---: | ---: | ---: | ---: | ---: |
| 138.6 | 49 | 975 | 260 | 1.96 |
| 277.2 | 61 | 542 | 168 | 1.32 |
| 554.4 | 73 | 310 | 129 | 1.02 |
| 1109 | 85 | 176 | 86 | 0.70 |

For an unwrapped natural note m, interpolate each table quantity geometrically
in MIDI at m−1. Divide the resulting length by 2^(1/12) to approximate a
semitone disk, which shortens a string when its pedal turns it, with constant density and tension. Outside the table, extrapolate
with powers −0.8 for length, −0.6 for tension and −0.5 for diameter versus
frequency. [Waltham, *Harp*, pp. 152–154, Fig. 9.6](https://www.logosfoundation.eu/kursus/The%20Science%20of%20String%20Instruments.pdf#page=159)
reports these empirical powers and the change of string type after 12 steel strings on a
Salvi Aurora. Use linear spacing in string number for bass length, joining
1500 mm to the first extrapolated gut length. The bass tension ramp from
400 to 740 N and diameter taper from 3.4 to 2.1 mm are assumed. The rough
tension trend follows the figure. It is not digitized data. String gauges
set contact radii. Winding and core composition are unresolved.

[Chadefaux et al., Fig. 7 and §IV.A.4](https://www.lam.jussieu.fr/Publications/Articles/JASA_Chadefaux_2012.pdf#page=8)
report plucks from about 1/3 to 2/5 of the sounding length from the board
toward the neck. Use the interval midpoint β = 11/30 for the single contact.
With a small transverse displacement q, the two spans have slope magnitudes
q/(βL) and q/((1−β)L). Their transverse restoring forces add.
Set k = T/[Lβ(1−β)], f to the A440
equal-tempered natural frequency, linear density to T/(2Lf)², and the
reduced mass to k/(2πf)². This preserves static compliance and the fundamental
in one coordinate. Use viscous damping 2mα with assumed α = 1.8/s. The modal
mass counts toward the total, with residual string mass lumped into the frame.
Use a 10 µs or smaller integration step. At 3136 Hz the step matters even
when the motion looks stable.

There is no tangential polarization, multi-point string collision, nonlinear
tension shift, soundboard motion or sympathetic coupling in this asset.
The seven levers `pedal_D`, `pedal_C`, `pedal_B`, `pedal_E`, `pedal_F`, `pedal_G`
and `pedal_A` have no detents or disk connection. Pedal motion leaves the tuning
unchanged.

## Keyboard dimensions and action

The player faces +Y. X increases toward the treble. Z = 0 is the floor.
`key60` and `hammer60` are X hinges in radians. A positive key angle moves
`key60_touch` down while `hammer60_crown` rises toward `strike60`.
At velocity q̇ on the key, the nominal hammer angular speed is the equality
slope times q̇. Use the actual crown velocity for a gesture observation.
The rigid stroke endpoint identifies nominal impact. This linkage has no
escapement, the mechanism that lets a real hammer fly free just before the string.
It also has no felt contact law, repetition lever or rebound.

In the table, blow is the travel of the hammer, dip is the travel of the key, and
downweight is the weight that just starts to push a key down.

| Input | Source and transfer |
| --- | --- |
| Piano envelope | [Steinway Model D](https://www.steinway.com/pianos/steinway/grand/model-d) gives 274 × 156 cm, 483 kg and 201 cm maximum speaking length. The grand is open with a supported lid, and the bass strings cross over the others. |
| Range and keys | [DIN 8996:1985-01](https://www.dinmedia.de/en/standard/din-8996/1174160), [dimension sheet](https://i7.antpedia.com/standard/files/pdfs_ora/20210202/DIN%208996-1985.pdf), gives 88 keys A0–C8 in scientific pitch notation, 165.2 mm octave, 23.6 mm pitch, 50 mm head and 95 × 11.5 mm sharp. Use 12 mm mean rise from 13 and 11 mm endpoints, 1 mm gaps, 24 mm key body and 150 mm natural top. |
| Grand regulation | [Steinway service manual, chapter 6, Hamburg D & C](https://www.indyptg.org/PTG/SteinwayServiceManuals/Chp6.pdf#page=4) lists 47–49 mm blow, 9.9–10.6 mm dip and bass to high downweights of 52, 50–49, 48, 47 and 46 g. Use range midpoints and divide the keyboard into five equal fractions by note index. |
| Weighing | [Pianos Inside Out, Action](https://www.pianosinsideout.com/action.pdf#page=4) uses 13 mm behind the leading edge of either key type and about 4 mm initial dip. |
| Touch inertia | [Van den Berghe, Minten and De Moor, Fig. 5 and text](https://ftp.esat.kuleuven.be/pub/SISTA/ida/reports/93-05.pdf#page=4) give approximately 308 g equivalent mass at the excitation point of one action. Transfer that value to the rest-position touch point on all keys. |
| Hammer inertia | [D. E. Hall, Fig. 5](https://www.speech.kth.se/music/5_lectures/hall/hall.html) gives effective masses of about 12 g in the bass to 6 g in the treble. Use the midpoint 9 g as a lumped moving hammer including shank effects. |
| Celesta | [Yamaha CEL-56P specs](https://usa.yamaha.com/musical-instruments/keyboards/products/other-keyboard-instruments/cel-56p/specs.html) give 105 × 65 × 108 cm, 72 kg, 56 keys and soft pedal. The Yamaha keyboard catalogue of October 2024 (p. 26, no longer online) lists C40–G95, corresponding to sounding MIDI 60–115 with A0 numbered 1. |

Yamaha describes a [single-layer grand action with full-length keys](https://usa.yamaha.com/musical-instruments/keyboards/products/other-keyboard-instruments/cel-56p/).
Hence the celesta uses the grand action as an explicit proxy. The published
key, touch and hammer inputs above describe that grand piano. CEL-56P-specific
dip, inertia, weights, return and hammer throw remain unmeasured.

For an initial contact vector (0, −a, z) from the key pivot, dip is
a sin θ + z (1 − cos θ). Choose the hinge limit from the full dip.
The hammer crown starts 150 mm behind and 15 mm above its pivot.
Solve the corresponding rise equation and divide the resulting hammer angle
by the key limit to get the constant transmission ratio r. Set the key's
longitudinal center of mass by balancing the two gravitational torques
against the downweight at 4 mm dip. In the rest position require
I_key + r² I_hammer = 0.308 a², with both inertias about their pivots.
The 105 g material key mass, 265 mm pivot position from the natural front,
hammer geometry, 9 mm transverse hammer gyration radius and 1.5 N s/m
equivalent viscous drag are estimates. Downweight sets the gravity balance.
No dry friction separates upweight from downweight, so the return can be
too strong.

The piano interpolates lengths geometrically from A0 to the assumed
1.56 m F♯2, where the bass strings end, then to a 52 mm C8. [Engelbrecht, Mägi and Stulov,
§2](https://doi.org/10.3176/eng.1999.2.06) give the shortest string length
and describe how the hammer’s strike point shifts toward the nearer end of
the string. Across the upper 60 notes, the distance to that end decreases
from 1/8 to 1/24 of the string length.
The model varies this fraction linearly. Eight notes with one string,
five with two and 75 with three are illustrative. The piano wires and celesta bars are
rigid targets. Celesta plate length scales inversely with the square root
of frequency from an assumed 235 mm bass plate. The resonator shapes are
illustrative. No local vibration or acoustic coupling is implied.

## Scope of the checks

The piano has `pedal_soft`, `pedal_sostenuto` and `pedal_sustain`. The
celesta has `pedal_soft`. As on the harp, these are independent levers
with `_touch` sites. Assumed values are 85 g per lever, 120 mm reach, 0.18 rad
travel, 6 N m/rad stiffness, 0.04 rad preload and 0.075 N m s/rad damping.
Frame inertias use equivalent boxes after deducting every moving mass.
Shell contours, interior clearances and trim are approximations. Internal
collisions are disabled. A probe geom with the default `contype=1` can move the
mechanisms. Test under gravity with a fixed root or supply supports.

[The tests](../../tests/test_keyboards.py) check the harp references,
47 loaded contacts and free fundamentals, keyboard geometry, reduced inertia
and moments, alternating heavy and light fingertip loads on every note,
pedal stops and passive return. These are internal checks, because the
published inputs also define the models.
