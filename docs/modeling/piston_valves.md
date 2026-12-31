# Trumpet and tuba

This page records where the numbers in the models come from, and the choices we made. You do not
need it to use the models. The [glossary](../glossary.md#brass) explains the instrument terms.

The pistons move straight down and springs return them. The trumpet has 16 mm of measured
travel. The tuba uses an estimated 25.8 mm. Both models combine parts from several sources.
For tasks that depend on finger force, try the [light and heavy springs](#spring-scenarios).

## Valve travel and instrument size

- **Trumpet.** [Lionel Velut, Aix-Marseille, 2016, pp. 48–51](https://theses.fr/2016AIXM4764.pdf#page=48)
  identifies the Yamaha YTR-1335, illustrates its three piston sensors and gives
  **16 mm** of vertical travel on p. 50. [Appendix G.2, Fig. G.4](https://theses.fr/2016AIXM4764.pdf#page=168)
  plots potentiometer readings at 16 shim settings per piston, spaced 1 mm
  apart. Use the explicit travel in the text. The force calibration in G.3 is for
  the mouthpiece. [Yamaha Japan](https://jp.yamaha.com/products/musical_instruments/winds/trumpets/bb_trumpets/ytr-1335/specs.html)
  specifies B♭ and a 123 mm bell. [Valve numbering](https://www.theinstrumentplace.com/parts-of-the-trumpet)
  starts at the player's end.
- **Tuba.** [Yamaha YBB-321](https://usa.yamaha.com/musical-instruments/brass-woodwinds/products/tubas/ybb-321/specs.html)
  specifies four top pistons, a 443 mm bell, 1018 mm height and 18.5–19.5 mm
  bore. The [brass catalog, YBB-321/S row](https://data.yamaha.com/files/download/brochure/1/1152261/W255UR5_wind_us.pdf#page=37)
  identifies BB♭. [Conn, *International Musician*, December 1934, p. 13, stroke diagram](https://device.report/m/97664d4e08e7bb4f8347e60e042cb969df79160f9fdfd2ced55672e7730cf081)
  contrasts 65/64 inch on a conventional large-bore bass with 44/64 on a
  special short-action valve. Use **25.8 mm** (65/64 × 25.4 rounded) as an
  assumed conventional stroke. It allows space between vertically stacked
  round ports at the reference bore. Port shapes vary and this historical
  comparison establishes no stroke for the Yamaha.

## Layout and contact geometry

All coordinates below are in mm from the second button's resting top. In the
reference images u is rightward and v downward in pixels. Read the centers
by eye, round dimensions and use approximate orthographic projections.
Bell width sets the horizontal scale. Ellipse aspect ratios suggest tilt.
A single view leaves depth ambiguous. The [projection test](../../tests/test_valves.py)
checks landmark transcription within 10 pixels, including the signs of the
axes. These same landmarks were used to build the models. The residuals
cannot establish accuracy against a physical instrument.

**Trumpet.** Render [Yamaha Wind Instruments, p. 18](https://www.klassodern.ch/download/Prospekte-Instrumente/Yamaha-WindInstruments.pdf#page=19)
with `pdftoppm -f 19 -l 19 -scale-to 4000 -x 100 -y 1150 -W 1900 -H 600 -png`
followed by input PDF and output prefix. In the crop, the three buttons lie at
(736,146), (813,146), (890,146), the playing face at (54,262) and the bell
at (1792,212). The 123 mm bell spans about 387 pixels. Use

    u = 813 − X × 387/123
    v = 146 − (0.933 Z − 0.36 Y) × 387/123

Assume Y = +22 for the mouthpiece and −22 for the bell. This puts the
playing face near (241,22,−31) and bell near (−310,−22,−31).
The casing spans roughly v = 199 to 545, giving 118 mm. Button and
mouthpiece outer widths of 50 and 76 pixels give radii 8 and 12.
The pitch estimate of 24.5 mm is close to the conventional
[24 mm in JP2004354492A](https://patents.google.com/patent/JP2004354492A/en).
Use 24 mm. Take the approximate 22 mm Challenger cap width as casing diameter
from the [B&S parts catalog, p. 5](https://www.buffetcrampongroup.com/wp-content/uploads/2021/04/Spares-BS-MW-JS-HH-v2.pdf#page=5)
at 127 dpi (5 pixels/mm on 1:1 photos). Use a 23.1 mm shank plus 1.3 mm
flange, excluding threads, from [Yamaha Specs for Tecs, p. 85](https://media.rainpos.com/12567/Yamaha_Specs_For_Tecs_rev_4.11.2006.pdf#page=85)
for [A0141081 listed for YTR-1335](https://www.soundhouse.co.jp/en/products/detail/item/328842/).

**Tuba.** In the [709 × 1176 Yamaha image](https://usa.yamaha.com/files/9EF61E8B83ED4F3C9B494120BB1A7AA0_12073_tcm152-1738693.jpg)
the buttons lie at (265,417), (229,417), (194,417), (167,423). The playing
face is at (601,535), bell at (444,87) and bottom U-bend at v = 1150.
See also the [Yamaha catalog, p. 36](https://data.yamaha.com/files/download/brochure/5/1401895/W255R6P.pdf#page=37).
Use 464 pixels for the bell width and 1063 pixels from rim center to bottom
for the approximate vertical scale. Allow for tilt and perspective.

    u = 229 + X × 464/443
    v = 417 − (0.98 Z + 0.20 Y) × 1063/1018

The bell center is X = 205 and the bottom lies about 700 mm below the
buttons. Use 50 mm U-bend radius, 22 mm mouthpiece outer radius and 32 mm
case diameter from widths near 105, 46 and 34 pixels. Set the playing
face near (355,−35,−105). The photograph leaves its depth open, so choose Y = −35
to keep the tube behind the mouthpiece clear of the bell. The first three buttons have
34 mm pitch. Offset the fourth to (−59,−28,0), assuming depth explains
its vertical image offset. Use the [25 mm button listed for YBB-321](https://topebandsupplyco.com/products/yamaha-finger-button-tuba-and-sousaphones-lacquer-or-silver-with-or-without-pearl-inlay-25mm).
Assume 175 mm cases and use an approximate 33 mm stem from the
[MW 2011TA photo, p. 4](https://www.buffetcrampongroup.com/wp-content/uploads/2021/04/Spares-BS-MW-JS-HH-v2.pdf#page=4).

**Both models.** Use the published inner rim diameters of Yamaha
[TR-11B4, 16.46 mm](https://usa.yamaha.com/musical-instruments/brass-woodwinds/products/mouthpieces/trumpets/)
and [BB-67C4, 32.06 mm](https://usa.yamaha.com/musical-instruments/brass-woodwinds/products/mouthpieces/tubas/).
The 32 contact capsules fit the inner diameter at segment midpoints and
outer diameter at vertices. The mouthpieces open toward +X on trumpet and +Y
on tuba. Cup taper, pipe routing and shell inertia remain approximations.

Use 4 mm thick buttons, a 2 mm gap at full stroke for compressed pads
and 6 mm diameter stems. Put the moving mass in an equivalent cylinder
80% of case diameter starting at the end of the stem. At full depression
reserve 6 mm below that cylinder, plus 15.2 mm for the compressed bottom
spring on the tuba. The latter follows the arrangement in the related
[YBB-201 diagram, pp. 103–104](https://media.rainpos.com/12567/Yamaha_Specs_For_Tecs_rev_4.11.2006.pdf#page=103)
by analogy for all four valves. Assume a top spring on the trumpet. No
individual pads, ports or spring solids are simulated. Each piston has
one slide coordinate. Ideal lateral guidance prevents binding.

## Direction of the tuba mouthpiece

The mouthpiece opens toward +Y, so the player sits on the +Y side and looks along −Y. The bell and all valves are then on the player's
right, about 0.37 m from the right shoulder, with the first valve under the index finger. This is how
[Yamaha's guide](https://www.yamaha.com/en/musical_instrument_guide/tuba/mechanism/) describes top-action tubas. It shows a player
whose right arm reaches the valves from behind the bell.

The [Yamaha image](https://usa.yamaha.com/files/9EF61E8B83ED4F3C9B494120BB1A7AA0_12073_tcm152-1738693.jpg) shows the tuba from the
audience's side. The leadpipe, the tube that carries the mouthpiece, crosses in front of the bell, and the back of the cup faces the camera.
The cup of the model sits at (355, −35, −105) mm. This keeps the leadpipe clear of the bell and projects within 3 pixels of the cup in the image.

## Third valve slide

Trumpet music writes notes two semitones higher than they sound. Written D4 and C♯4, which sound as C4 and B3, use valves 1 and 3
or all three. Their tubes are tuned one by one, so together they are too short. In this model the two notes are 30 and 54 cents
(hundredths of a semitone) too high by tube length. Players push the third slide out with a finger in its ring.

The joint `slide` moves the outer part of the third valve's loop toward the bell, from 0 to 35 mm. It stays where it is left.

| Written note | Valves | Slide in | In tune at |
| --- | --- | ---: | ---: |
| D4 | 1, 3 | 30 cents too high | 17 mm |
| C♯4 | 1, 2, 3 | 54 cents too high | 32 mm |

- **Travel.** [A brass teaching text](https://pressbooks.palni.org/brasstechniquesandpedagogy/?p=218) gives roughly 1/3 inch for D4
  and 1/2 inch for C♯4, 8 and 13 mm, and says that the distance varies. The model needs more than twice as much. One reason is that each
  valve here adds exactly its own semitones, while [makers cut the tubes of the first two a little long](https://acousticstoday.org/issues/2016AT/2016Winter/files/basic-html/page38.html).
  The limit of 35 mm is an assumption that lets both notes come into tune.
- **Ring.** In [Yamaha's picture](https://www.yamaha.com/en/musical_instrument_guide/trumpet/mechanism/) it stands on the upper tube.
  Measured against the 24 mm between the valves, its middle is 44 mm in front of the third valve. The inner width of 21 mm lies in the 20 to 22 mm that
  [US10535327B2](https://patents.google.com/patent/US10535327) names for one common size, next to 24 to 25 mm for another. The wire is 3 mm thick,
  within the 1 to 5 mm of the patent.
- **Saddle.** The same picture shows an open hook on the first valve's slide, 25 mm behind the first valve, for the left thumb. It is fixed here, as is the first slide.
- **Mass.** Two tubes of 122 mm and the crook, 13 mm wide with a wall of 0.45 mm, weigh 42 g in brass. Ring and stem add 13 g. The 55 g are part of
  the 946 g of the fixed parts. With the slide in, mass, balance and inertia of the trumpet are the same as without it.
- **Friction.** We found no measurement. [Yamaha](https://www.yamaha.com/en/musical_instrument_guide/trumpet/maintenance/maintenance002.html) asks for oil on the first and third slides so that they move while playing.
  We assume 1 N of dry friction, about twice the weight of the slide, and 2 N·s/m from the oil. The slide holds with the bell straight up or down and through a trill. MuJoCo
  lets it creep by 25 µm per second when it hangs.

The slide is part of the default model. Pushed in, it changes neither forces nor pitch. Its joint follows the three valves.

### Another place for the ring

[Many real rings can be adjusted](https://pressbooks.palni.org/brasstechniquesandpedagogy/?p=218). Give the middle of the ring along x and z and its inner width in mm.

```sh
python -m orchestra_menagerie.generator --model trumpet --ring -68 -53 21 --out variants     # the default
python -m orchestra_menagerie.generator --model trumpet --ring -70 -113 23 --out variants    # for a robot
```

The second configuration places the ring below the slide to accommodate thicker fingers.
Treat this as a custom geometry. We found no documented production trumpet with this placement.

[The tests](../../tests/test_third_slide.py) check that the slide holds, that a 15 mm finger enters either ring and moves the slide over its whole travel, and the tuning.

## Mass budget

- Ishibashi lists YTR-1335 tube weights of [1070 g](https://reverb.com/en-br/item/84590077-yamaha-ytr-1335-225-sn-c37225-09-11),
  [1075 g](https://reverb.com/item/71864214-yamaha-trumpet-ytr-1335-beautiful-sn-421640-07-31)
  and [1080 g](https://reverb.com/item/71864185-yamaha-trumpet-ytr-1335-sn-714004-07-31).
  Use the median as assembled mass. Mouthpiece inclusion is unclear.
  Repair specialist James Becker reports [33 and 39 g Bach pistons](https://www.trumpetherald.com/forum/viewtopic.php?p=1559236)
  and [2 g aluminium stems and 5 g buttons on Olds parts](https://www.trumpetherald.com/forum/viewtopic.php?p=1425765).
  Assume 43 g moving mass per valve, using the midpoint 36 g plus 7 g.
  The patent cited below gives 45 to 60 g for a trumpet piston, so 43 g may
  be too light.
  The weighed piston contents are uncertain and the components are from
  different makes. The stationary mass is 1075 − 3 × 43 = **946 g**.
- [Thomann's YBB-321 listing](https://www.thomann.co.uk/yamaha_ybb_321.htm)
  gives 10.00 kg. [US 2024/0371344 A1, piston design examples](https://patents.google.com/patent/US20240371344A1/en)
  describes possible 90–130 g tuba pistons, with the stem and button separate.
  These are illustrative machined designs. Assume 95 g plus 15 g of moving
  fittings, giving 110 g per valve and **9560 g** stationary. No actual YBB
  piston weight was available.

## Spring and friction estimates

Use the [Tokai compression spring relation and Table 2](https://www.tokaibane.com/en/spring-design/compression-springs-formulas).
For circular wire of diameter d, mean coil diameter D, n active turns and shear
modulus G, k = Gd⁴/(8D³n). With G in N/mm² and dimensions in mm the result
is N/mm. Multiply by 1000 for N/m. Use G = 68,500 N/mm² for SUS304 at room
temperature. A cylindrical equivalent cannot resolve progressive engagement.

- [Fusehatsu's trumpet example](https://www.fusehatsu.co.jp/product/product-01/trumpet-SP.html)
  specifies SUS304-WPB, 0.65 mm wire, 40 mm free length, 10.25 total turns,
  14.17 mm outside ends and 15.75 mm main outside diameter. Use the main
  mean diameter 15.10 mm for the working coils and assume four inactive
  turns for the doubled ends. This gives **71.0 N/m**. Taking 6.25–8.25
  active turns and 13.52–15.10 mm mean diameters gives 53.8–99.0 N/m.
- The [parts catalog, p. 9, SP445280](https://www.buffetcrampongroup.com/wp-content/uploads/2021/04/Spares-BS-MW-JS-HH-v2.pdf#page=9)
  lists approximately 56 × 16.7 mm for the MW 2011TA spring. Assume outside
  diameter, 8 active turns plus two end turns from the picture, and stainless
  wire. A customer reports a shop reading of 0.8 mm on a **different** [Windcraft
  light spring, GBR7078](https://www.dawkes.co.uk/windcraft-euphonium-valve-spring-light-brass-valve-springs/8833).
  Use 0.8 mm only as a trial wire diameter. This gives **109.1 N/m**. Varying
  wire from 0.75 to 0.85 mm and active turns from 7 to 9 at fixed outside
  diameter gives 74.2–160.4 N/m. Material uncertainty is additional.

These are sensitivity scenarios. The selected precompressions of 12 and 15 mm
leave 12 and 15.2 mm of spring length at full travel. Compare against a
screening estimate of solid height (total turns + 1) × wire diameter for
un-ground ends. Both choices leave a positive opening force against gravity.
A change of 1 mm in preload changes button force by 0.071 or 0.109 N throughout
the stroke.

Viscous damping is an assumption. For scale, shear of an oil film gives
c ≈ ρνπDL/h using piston diameter D, effective wetted length L and radial
gap h. [One Eclipse third valve](https://www.trumpetherald.com/forum/viewtopic.php?p=1222988)
was reported as 0.6595 inch in a 0.6600 inch casing (±0.0001 inch each).
With h = 6.35 µm, [Bach oil at 2.3 cSt](https://connselmer.com/accessories/lubricants/bach-synthetic-plus-piston-valve-oil-bvo1zsg),
assumed density 800 kg/m³ and L = 50 mm, this gives about 0.76 N·s/m.
For D = 27 mm and L = 80 mm at the same gap it gives 1.97 N·s/m.
Adopt 0.8 and 2.0 N·s/m provisionally. Oil, eccentricity, wetted area,
venting and side load can all change the result. There is no dry friction or
sticking in this model.

## Spring scenarios

Light and heavy explore spring uncertainty at fixed moving mass, stroke,
initial compression and damping. Use the midpoint in each input dimension
between nominal and the corresponding soft or stiff corner of the
[sensitivity ranges](../../orchestra_menagerie/provenance.json). This deliberately avoids the most
extreme combinations. For trumpet, vary active turns and effective outside
diameter at fixed total turns. For tuba, vary active turns and wire diameter
and keep two inactive turns. The nominal inputs and distributed XML stay
unchanged.

| Model | Action | Active turns | Varied diameter (mm) | Rate (N/m) | Halfway (N) | 90% return (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Trumpet | Light | 7.25 | 15.75 | 61.2 | 0.80 | 37.4 |
| Trumpet | Nominal | 6.25 | 15.75 | 71.0 | 1.00 | 33.4 |
| Trumpet | Heavy | 6.25 | 14.96 | 83.5 | 1.25 | 29.7 |
| Tuba | Light | 8.5 | 0.775 | 90.0 | 1.43 | 58.1 |
| Tuba | Nominal | 8 | 0.800 | 109.1 | 1.96 | 49.1 |
| Tuba | Heavy | 7.5 | 0.825 | 132.2 | 2.61 | 42.2 |

The table assumes the instrument is supported and the press axis points down. The spring equation
gives the static force. The simulation uses a 0.125 ms time step for the return.
To generate a heavier trumpet action, run this from the repository root.

```sh
python -m orchestra_menagerie.generator --model trumpet --valve-action heavy --out variants
```

Light, nominal and heavy settings pass the same force and return tests. More extreme springs
can fail them. A 0.75 mm tuba spring with nine active turns gave just 0.034 N of opening force
and failed to settle within 150 ms. At the stiffest settings, upward presses produced errors of
0.056 mm on trumpet and 0.060 mm on tuba, above the 0.055 mm limit. These extremes bound
the sensitivity study. They are outside the three settings in the table.

## Button force

For a supported instrument, let q increase from the open stop toward the
depressed stop. In the interior, m q″ + c q′ + k(q + preload) = F + m g_axis.
The held button force F excludes piston weight. For a vertical downward
press at 9.81 m/s² the predicted forces just inside the top, halfway and
just inside the bottom are 0.43, 1.00, 1.57 N on trumpet and 0.56, 1.96,
3.37 N on tuba. Stop reactions are separate.

A [modified Courtois with reworked flugelhorn springs, post 17](https://trumpetboards.com/threads/valve-springs.1207/)
reportedly took 100 gf (0.98 N) at halfway. Another [informal comparison](https://www.reddit.com/r/euphonium/comments/1b3sctx/how_much_weightforce_is_needed_to_press_a/)
reports 280 gf (2.75 N) at full closure on an unspecified Yamaha student
trumpet. Neither report includes a force curve or release time. [Widholm and Campidell, pp. 57 and 59](https://www.widholm.at/wp-content/uploads/2021/01/1996_Ventile.pdf#page=6)
plot impedance over a displacement axis reaching 17 mm on an experimental
trumpet. This does not measure release time. Treat predicted forces and
timings as hypotheses until a specimen is measured.

See [force comparisons](../validation.md#valves-and-levers) for the limits of these estimates.

## How quickly the pistons return

[The return test](../../tests/valve_rig.py) fixes the instrument, sets q(0) to the full stroke S,
sets velocity to zero and removes all external force. With a = c/(2m),
w = √(k/m − a²) and b = mg_axis/k − preload, the free solution is

    q(t) = b + (S − b) exp(−at) [cos(wt) + (a/w) sin(wt)].

Both catalog springs are underdamped and b is negative in all three poses.
The first crossing of 0.1 S is bracketed between zero and π/w. Compare
against the free motion only up to that crossing. The solver's soft stop
then controls penetration and rebound. Its 0.5 ms time constant and 1.5
damping ratio are numerical choices. They do not estimate pad properties.
Halving the time step must reduce the error, and each piston must settle
within 0.1 s.
