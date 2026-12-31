# French horn and rotary valves

This page records where the numbers in the models come from, and the choices we made. You do not
need it to use the models. The [glossary](../glossary.md#brass) explains the instrument terms.

The left hand operates three finger levers and a thumb lever. The layout follows a Yamaha YHR-567GDB.
The [Yamaha specification](https://jp.yamaha.com/musical-instruments/brass-woodwinds/products/frenchhorns/yhr-567gdb/specs.html)
gives four rod-linked rotors, two complete sets of tubing in F and B♭ (a full double horn), 12 mm bore and
HR-32C4 mouthpiece.
The horn defaults to F. Pressing the thumb lever selects B♭. The real change
lever is [reversible](https://jp.yamaha.com/musical-instruments/brass-woodwinds/products/frenchhorns/yhr-567gdb/).
The [sound engine](../audio.md#brass) uses the four rotor angles to calculate the sounding tube length.

## Horn dimensions

[Kurosawa Wind Ochanomizu's comparison](https://www.kurosawagakki.com/sh_windocha/review/yamaha-hanshoyer-horn.html)
lists the measuring tools and the measurements in the left column. Use
2.59 kg total, 308 mm diameter across the coiled tubing (the wrap), 309 mm bell and 52 mm lever length.
Mouthpiece inclusion in the weighing is unclear. Assign no additional mass.
The inner rim diameter is [17.48 mm for HR-32C4](https://usa.yamaha.com/musical-instruments/brass-woodwinds/products/mouthpieces/frenchhorns/).

Normalize the [Yamaha photograph](https://jp.yamaha.com/files/8203F553A3364496A8536C9729DAA124_12073_tcm143-2961794.jpg)
to 3582 pixels across. The bell spans about 1940 pixels, giving 6.28 px/mm.
With X right and Y up, project mm to pixels using
`u = 1620 + 6.28 X` and `v = 960 − 6.28 Y`. The pads lie near (1015,342),
(1128,278) and (1244,211). The first three rotor centers run from
(1177,829) to (1556,610). Round pad and rotor pitches to 21 and 34.5 mm.
Use about 150 pixels for the mouthpiece outside diameter (24 mm).
The bell ellipse suggests a tilt of about 12°. Depth, the thumb location,
branch paths, hook and wrap cross sections are estimates. A 46 px
reprojection check catches layout and sign errors. It uses the same photograph, so it is
not an independent test.

In [Kurosawa's 800 × 600 lever detail](https://www.kurosawagakki.com/sh_windocha/review/img/yamaha_hanshoyer_furenchihorun/y5.png),
adjacent pivot centers are about 66 px apart. A 49 px wide pad gives
roughly 15 mm. Take 45 mm from pivot to pad center, allowing 7 mm
from center to tip within the reported 52 mm length. Coils either side
of each lever show about seven turns, 2.6 px pitch and 21 px outside
diameter. Assuming closely wound wire gives 0.8 mm wire and 6 mm
mean diameter. Perspective and end turns are unresolved.
The [Hornlist repair discussion](https://www.mail-archive.com/search?f=1&l=horn%40music.memphis.edu&o=newest&q=date%3A20030903)
mentions 0.039 inch music wire as a replacement. The upper sensitivity
endpoint converts this to 0.9906 mm. Spring stiffness scales as diameter
to the fourth power.

## Operating model

Use [R. J. Martz's reported 0.95 cm throw on a Conn 8-D](https://www.rjmartz.com/horns/Couturier_056/)
as a proxy for finger travel. Assume the same travel on the thumb.
With lever radius R = 45 mm the stop angle is asin(9.5/45) = 0.21271 rad.
Use a [conventional quarter turn](https://www.sweetwater.com/insync/piston-and-rotary-valves-explained/)
at the rotor and a constant angle ratio G = 7.385. Separate hinge bodies
coupled by a MuJoCo joint equality give each rotor its own inertia.
The crank indicates rotation. No rods, backlash or variable gearing are resolved.

- [Conn parts 16503 and 16502](https://topebandsupplyco.com/products/conn-french-horn-repair-parts)
  give 35.8 mm barrels of diameter 22 and 17.2 mm respectively.
  Use a cylinder at 55% of [C260 brass density](https://alloys.copper.org/alloy/C26000)
  (8530 kg/m³) to allow for ports. This gives 63.85 g for each finger rotor
  and 39.02 g for the thumb. Assume 12 g per lever as a uniform 6 mm
  diameter bar. Subtract these moving masses from the total. Body inertia
  is an equivalent box. For the lever coordinate, inertia is
  J = Jlever + G² Jrotor about the respective pivots.
- With two parallel coils, k = 2 E d⁴/(64 D n) = 0.06278 N·m/rad,
  using [Maruho equation 3](https://www.maruho-htj.co.jp/en/mnet/design/torsion/)
  and [Tokai table 2](https://www.tokaibane.com/en/spring-design/torsion-springs-formulas)
  for piano wire at 206 GPa. Assume 25° preload and neglect spring leg
  flex. With gravity perpendicular to the stroke, the static load parallel
  to the initial press axis at pad center is k(q + preload)/(R cos q).
  It rises from 0.61 to 0.93 N before stop reactions.
- [Schmid repair guidance](https://www.engelbert-schmid-horns.com/en/knowledge/repair-guidance-for-repairmen)
  gives 0.05–0.08 mm diametral clearance. Use half the midpoint as radial
  film thickness h = 32.5 µm. For [Bach RO1886SG](https://connselmer.com/accessories/brass-accessories/bach-rotor-oil-ro1886sg)
  at 4 cSt and assumed 800 kg/m³, dynamic viscosity η = 0.0032 Pa·s.
  Full wetting gives shear stress η r ω/h on the rotor. Integrating over
  the cylindrical surface and reflecting to the lever gives damping
  c = G² 2π η r³ L/h, or 0.00161 and 0.00077 N·m·s/rad. Ports,
  bearing and linkage drag, lubricant choice and wear can change this.

[Mechanical tests](../../tests/test_rotary.py) compare free release with the
zero-gravity oscillator at two timesteps and check a guided 75 g probe,
full travel and withdrawal on every control. They also check that a
40 mm sphere enters the horn bell and meets its inner wall around the
circumference. Convex sectors approximate the contact surface. The bell
does not model air pressure or sound. No force or release
measurement of a matching horn was found. On an Arnolds and Sons single horn
[Raes measured](https://www.logosfoundation.org/instrum_gwr/horny.html) 2 N to start
the lever and 2.5 N at the bottom, about three times the forces here.
