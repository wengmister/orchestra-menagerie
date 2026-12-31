# Woodwinds

This page records where the numbers in the models come from, and the choices we made. You do not
need it to use the models. The [glossary](../glossary.md#woodwinds) explains the instrument terms.

The eleven [models](../../README.md#woodwinds) cover the [Philharmonia woodwind list](https://philharmonia.co.uk/resources/instruments/).
Each default instrument has six finger keys and a thumb key.
The tables give contact locations, key travel and estimated forces. Several instruments
share the action of a related size. These seven keys cover the
[plain fingerings](../audio.md#woodwinds) and omit some chromatic fingerings.
Five instruments offer [additional keys and linked tone holes](../full_keys.md).

## Playing surfaces

The main shaft runs along local +X from its head joint. Front fingers press
in −Z and the left thumb presses in +Z. Positions are in metres, forces in
newtons and angles in radians in the MuJoCo XML files. The catalog uses mm, g and gram-force.

On the low clarinets and the saxophone the neck curves back past the thumb,
toward −Z, and the bell opens on the finger side, toward +Z. The saxophone bell
is turned 30° from the front keys to the player's left. The bocal, the thin curved tube
between reed and body, bends toward −Z on the cor anglais (English horn) as well. The other instruments are laid out flat in the
XY plane, including the bocals of both bassoons.

| Handle | Interpretation |
| --- | --- |
| `button0` through `button5` | Left index, middle and ring, then right index, middle and ring. Each site sits on its own `capN`. |
| `button6` | Thumb key for the note B on flute and piccolo. On the others a rocker opens the register vent, a small hole that shifts the instrument to its upper range. |
| `key0` through `key6` | Positive hinge displacement depresses the touch. The lower limit is released. |
| `seatN`, `holeN` | Moving pad face center and matching stationary seat center. These coincide at the closed stop. |
| `thumb`, `grip` | Right support and adjacent shaft reference. The low clarinets and contrabassoon have an `endpin_tip`. |
| `mouthpiece`, `bore`, `bell` | Reed tip or lip opening, start of the distal flare and center of the open exit. |

These are independent control surfaces. Six fingers plus a register switch
cannot specify every fingering a player uses. Side levers,
extra cups and bridges on the seven-key models are fixed. See the [contact guide](../contact.md) for solid hardware. A solid touch, the part a finger presses,
stands in for a ring or uncovered hole. The models leave out holes that a finger
closes directly, linked pads, extensions to lower notes, and the additional octave and
whisper keys that open or close small vents. Pads do not compress. The reed or lip plate
provides a rigid placement reference. [The audio model](../audio.md#woodwinds)
places its own tone holes, because real keywork moves pads far from the
fingers. The mesh does not solve airflow.

## Tube and mass inputs

[Fletcher, Table 1](https://newt.phys.unsw.edu.au/music/people/publications/Fletcher1997.pdf#page=4)
gives tube length from the embouchure center or reed tip, proximal diameter,
diameter before flare and exit diameter. All four dimensions below are mm.
The pitch reference for saxophone is the E-flat alto. Curved instruments use
path lengths, including inlet and bends. An unfolded length is different
from the span of the assembled instrument.

| Model | Length | Entry | Before flare | Exit |
| --- | ---: | ---: | ---: | ---: |
| Flute | 604 | 17 | 19 | 19 |
| Piccolo | 262 | 11 | 8 | 9 |
| Oboe | 644 | 3 | 17 | 37 |
| B-flat clarinet | 664 | 14 | 16 | 60 |
| Bassoon | 2560 | 4 | continuous cone | 40 |
| Alto saxophone | 1062 | 12 | 70 | 123 |

The sax profile starts flaring earlier, at a 50 mm section. The two
bassoons have piecewise widening return runs. The extra models combine
sources as follows.

- [Cor anglais](https://philharmonia.co.uk/resources/instruments/cor-anglais/)
  uses 930 mm. The [Triebert museum record](https://museumvleeshuis.be/sites/vleeshuis/files/Triebert%20English%20horn%20AV.2000.001.072_0.pdf)
  supplies a 5.5 mm minimum joint bore, 18.1 mm at the bell joint and
  8.7 mm reed tip. This historical instrument differs from a modern one.
- [Bass clarinet](https://philharmonia.co.uk/resources/instruments/bass-clarinet/)
  uses 1320 mm. The [Selmer Privilège sheet](https://komora.com/assets/files/certificates_brochures/selmer-paris-clarinet-bass-c-eb-privilege.pdf)
  gives a 23.5 mm upper joint and 2.9 kg for the low E-flat version.
- [Contrabass clarinet](https://philharmonia.co.uk/resources/instruments/contrabass-clarinet/)
  uses 2750 mm. The [Leblanc 7182](https://trevorjonesltd.co.uk/LeblancL7182Contra-bassclarinetcontrabass.htm)
  gives 30.02 mm bore. The 7.7 kg [Selmer 28 listing](https://www.musikhug.ch/en/wind-instruments/woodwind-instruments/clarinets/contrabass-clarinet-selmer-28-b-low-pitch-c--373007.html)
  covers another design. The listing's accessory convention is unclear.
- The necks and bells of both low clarinets are read by eye from the photographs
  on their Philharmonia pages, scaled by tube length. The same goes for the bend of the
  [saxophone](https://philharmonia.co.uk/resources/instruments/saxophone/) neck.
  Expect errors of several percent. The bell joints of the low clarinets widen by half before the flare.
- [E-flat clarinet lengths, table 3.5](https://datasets.mdw.ac.at/media/content_files/a22c8fad-6e0f-4335-a1e2-3d02b9482b93.pdf#page=70)
  give a German median 489.52 mm. Use Yamaha 681 barrel M1920040,
  0.552 inch × 25.4 mm/inch from page 44 of the service manual below.
  [Lechgold EK-20/18](https://www.kirstein.de/en/Wind-Instruments/Woodwind-Instruments/Clarinets/Lechgold-EK-20-18-Eb-Clarinet-Boehm.html)
  supplies an approximate 515 g.
- [Vienna Symphonic Library](https://www.vsl.co.at/academy/woodwinds/contrabassoon)
  gives the double U, 5500 mm and approximately 6 kg. As an extrapolation
  scale the bassoon inlet **area** with length, giving
  4 × √(5500/2560) ≈ 5.86 mm diameter. Its accuracy is unknown.

For the piccolo take 165 g from [IfM Zwota, p. 1](https://www.ifm-zwota.de/leichtb.pdf).
Midpoints of table 1 give 675 g for oboe, 720 g for clarinet and 3150 g
for bassoon. Other nominal weights come from a [YFL-212 listing](https://reverb.com/item/75057998-yamaha-flute-yfl-212-current-model-sn-n99702-10-27)
at 417 g, [cor anglais overview](https://www.gear4music.com/blog/instruments-in-the-woodwind-family/)
at about 1 kg and [YAS-280 listing](https://www.thomann.co.uk/yamaha_yas_280_alto_sax.htm)
at 2.4 kg. Accessory, reed and bocal conventions may differ.

## Mechanical inputs and transfer rules

Page numbers refer to the PDF sequence in [Yamaha Specs for Tecs](https://media.rainpos.com/12567/Yamaha_Specs_For_Tecs_rev_4.11.2006.pdf).
Openings are pad seat to tone-hole edge, measured at the front where
specified. The catalog takes individual readings or range midpoints.
Entries below follow the order of `button0` to `button6`. Letters such as C, A and G are
the names of the keys in the manual. Transferring a part or
a midpoint to a simplified mechanism is a modeling choice.

| Instrument | Opening source and selection | Pad diameter (mm) |
| --- | --- | --- |
| Flute | [p. 18](https://media.rainpos.com/12567/Yamaha_Specs_For_Tecs_rev_4.11.2006.pdf#page=18) student C A G-upper F E D B | p. 19, 18.3 |
| Piccolo | p. 26 same order | p. 3, 8.7 |
| Oboe and cor anglais | p. 29 YOB-211 B A G F# E-lower D lower octave | Borrow p. 48, 12.7 |
| B-flat and E-flat clarinet | [p. 34](https://media.rainpos.com/12567/Yamaha_Specs_For_Tecs_rev_4.11.2006.pdf#page=34) substitute the C#/G# opening on the left and A-flat/E-flat on the right, then register. The ring rows lack direct openings. | p. 48, 12.7 and 10.2 |
| Bass clarinet | p. 49 YCL-230 E/B D/A C/G B-flat/F A/E G/D register | p. 39, 18 |
| Contrabass clarinet | p. 49 YCL-621/622 C/G linked upper group, A/E linked pair, G/D, lower register vent | Borrow p. 39 (YCL-221 bass clarinet), 22.2 |
| Bassoons | p. 31 YFG-812/821 openings 28–30 on the wing (upper) joint, 12, 14 and 15 on the boot (bottom) joint, vent 31 | p. 32, 17.2 and 22 |
| Alto sax | [pp. 58–59](https://media.rainpos.com/12567/Yamaha_Specs_For_Tecs_rev_4.11.2006.pdf#page=58) YAS-23 B A G F E D and the small vent on the body (body pip) | p. 63, 24.4 |

The touch diameters use one representative pad cup per instrument, reduced to
72% on a register vent. Yamaha's service tolerances differ by instrument.
For example the flute opening tolerance is +0.5/−0.2 mm and bassoon
±0.3 mm. A transferred action has additional unquantified uncertainty.

Flute and piccolo use p. 18's 15 gf principal and 30 gf B tension,
interpreted at half stroke. For the reed instruments except saxophone,
use p. 34's student clarinet E/B, lower B-flat/F and register tensions
as group proxies of 30, 60 and 90 gf. The manual specifies half closure
or the start of motion for opening keys. The simplified rear rocker uses
the same nominal force at half stroke. Alto uses p. 59's individual
pearl or lever tensions of 45, 40, 90, 55, 55, 55 and 110 gf, halfway
depressed. These specifications are fitting inputs. [Finger measurements
during playing](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2016.01140/full)
include the player's action, so they cannot validate passive spring forces.

Approximate axial positions come from the same PDF images. Render each
page with the long side at 920 pixels except p. 5 at 550. Affinely map
the first two ruler coordinates to the indicated millimetres, read the
six finger centers and round. Use origin at the start of the main tube.
The omitted proximal lengths are assumed. For E-flat multiply B-flat
positions from the reed by 489.52/664, then subtract 76 mm and round.
The remaining folded and extended layouts use estimated hand spacing.

| Page | Ruler pixels | Ruler mm | Readings in pixels |
| --- | --- | --- | --- |
| 5 piccolo | X 99–535 | 0–262 | 286 333 369 408 444 469 |
| 27 flute | Y 106–555 | 0–604 | 304 335 353 407 429 451 |
| 30 oboe | Y 22–842 | 0–579 | 202 247 293 374 421 463 |
| 51 clarinet | Y 20–860 | −89–575 | 282 339 379 480 514 542 |

## Dynamics and limits

Each cup pivots on a shaft. With arm length a, hole radius h and
opening g, angular travel is atan(g/(a+h)). Assume h = 76% of pad
radius and an arm equal to the maximum of 1.42 pad radii, 0.86 tube
radii and 8.5 mm. At half travel the effective arm is the vertical
button Jacobian in magnitude. Multiply this by the target force
(1 gf = 0.00980665 N) and divide by half travel plus preload angle
to get the torsion rate. Preload equals one stroke in the nominal
model. The damping coefficient is twice the damping ratio times
√(rate × hinge inertia). The sensitivity intervals in the provenance
table explore preload and damping, with unknown real distributions.

Cup, pearl and stamped arm masses use equivalent sheets and disks with
assumed densities in kg/m³ of 8600 for metal, 2400 for pearl and 500
for padding. The residual mass follows the wall of the tapered tube.
Three-point Gaussian quadrature integrates its moments, weighting metal,
maple and dark wood by assumed relative densities 8.5, 0.65 and 1.1.
Fixed fittings are absorbed into that distribution. The free body budget
includes all seven actions. Only the final flare has open wall collisions.
Proximal tube contacts are cylindrical approximations. Bends, bore contour
between stations, tube walls, key mounts, reed dimensions, rear offsets
and guard clearances remain estimates.

[The tests](../../tests/test_woodwinds.py) check path length, mass, open distal wall, actual
pad-plane gaps, closure, virtual-work forces, passive return and simultaneous
contact on all seven buttons. The stop test uses guided 12 g spherical
probes with three times the nominal midpoint force in zero gravity. A
rigid guide resists sliding at a tilted touch, so this overload is a
stop exercise rather than a prediction of finger force. They establish internal consistency.
