# Trombones

This page records where the numbers in the models come from, and the choices we made. You do not
need it to use the models. The [glossary](../glossary.md#brass) explains the instrument terms.

Hold the fixed brace at `support` and move the outer slide at `grip`. The tenor model has one
trigger, a thumb lever that turns a rotor and opens extra tubing. The bass model has two. The slide moves along the X axis.

## B♭/F/G♭ bass

The [Bach 50B3](https://connselmer.eu/products/bach-50b3-bass-trombone/)
sets the 0.562 inch bore, 9½ inch bell, compact (closed) F tubing and two independent
rotors. Use the 0.592 inch stocking, the thicker end of the inner slide tube, from the [Allied 50/50B B220
entry](https://www.alliedsupplycorp.com/home/page/tech-tools-widgets)
and a [1½G cup](https://shop.marshallmusic.com/p-2786-bach-bass-trombone-mouthpiece-1-1-2g.aspx)
of 27 mm. Use the tenor mouthpiece’s outer rim diameter and mass as estimates.
The [IfM survey, Table 1](https://www.ifm-zwota.de/leichtb.pdf#page=1)
gives 2.2–2.6 kg. Assign the midpoint to the assembly excluding mouthpiece.
The survey does not establish mouthpiece inclusion or model identity.

Retain the same closed length, rear U-bend, grip and stroke as the B♭ tenor
below. Estimate the heavier moving assembly by adding the difference in
tube wall mass to 262 g. With unchanged fittings this adds
π × 0.25 × (0.592 − 0.578) × 25.4 × (1400 + 53π) × 0.00853 g,
giving 266 g after rounding. Both thumb levers (paddles) use the provisional tenor
action. The second linkage and loop are schematic. Measured bass travel, slide inertia,
trigger forces and drag are still missing.

## B♭/F tenor

The [Bach 42B](https://connselmer.com/instruments/trombones/bach-stradivarius-tenor-trombone-in-bb-42b-with-f-attachment)
supplies the large bore, bell and traditional F attachment layout.
Positive X runs forward along the slide. The mouthpiece face is the
origin, +Y is the player's left and +Z is up. The F trigger
works, but its parameters are borrowed from the horn.

## Mass and geometry

1. The [Bach catalog](https://bachloyalist.com/document/bach-instruments/)
   ([scan, printed p. 27, PDF p. 29](https://drive.google.com/file/d/16c44yIZhLKtw7LZUhIW_h9BCwmoTH_hT/view?usp=sharing))
   gives the 42B assembled length of 1158 mm including knob, 1857 g
   without mouthpiece and **262 g outer slide only**. Use 1595 g for
   the rest of the instrument, including the trigger and rotor.
   The current specification gives a 0.547 inch bore (13.8938 mm) and
   8½ inch bell (215.9 mm). The [side view](https://conn-selmer.cdn.picturepark.com/v/Ftmrivtl/?width=1100&height=780)
   places the rim about 270 pixels ahead of the playing face at a bell
   width near 179 pixels. Set X to 326 mm. The bell section is angled
   away from the slide. Use a 132 mm lateral offset, an estimated
   body inertia and simplified support braces and F tubing.
2. Use [Larry Roth's Bach 6½AL example, Tables 1–2](https://www.trombone.org/articles/view.php?id=297)
   as a separate 159.72 g body with 39 mm rim and 25.4 mm nominal opening
   (25 mm measured). The simulated total is 2016.72 g. The shank and
   receiver fit are assumed. The current 42B listing specifies a 6½HA.
3. Follow [Yamaha's manufacturing guide](https://www.yamaha.com/en/musical_instrument_guide/trombone/manufacturing/)
   for 700 mm tubes, 0.25 mm wall and 0.1 mm radial running gap. Use a
   [100 mm stocking](https://www.yamaha.com/en/musical_instrument_guide/trombone/manufacturing/manufacturing003.html)
   0.3 mm larger in diameter than the shaft. [Allied's Slide Tubing Finder](https://www.alliedsupplycorp.com/home/page/tech-tools-widgets)
   lists an outside diameter of 0.578 inches for the 42/42B stocking,
   the wider section at the end of the inner tube. Allowing for the gap and
   wall on each side gives the outer tube a diameter of 15.3812 mm. Two [reported clear gaps](https://trombonechat.com/viewtopic.php?t=18492)
   of 88 and 93 mm for Bach 42 slides give 106 mm center pitch after
   averaging, adding one outer tube diameter and rounding. These approximate dimensions
   describe the guide and collision radii. Capsules are solid proxies,
   with self-contact disabled and ideal axial guidance.
4. [Ekdahl, KTH, printed p. 24](https://www.mech.kth.se/thesis/2001/lic/lic_2001_gitte_ekdahl.pdf#page=30)
   gives approximate grip positions inferred from optical recordings.
   Both subjects span 110–720 mm relative to the model mouthpiece.
   Adopt 110 mm resting grip distance, **610 mm travel** and 90 mm
   remaining overlap. The grip is assumed 20 mm forward of the sleeves.
   The [seven positions](https://www.yamaha.com/en/musical_instrument_guide/trombone/mechanism/mechanism004.html)
   are continuous playing locations. There are no detents. An artificial
   upper limit keeps the slide assembled at the modeled seventh position.
   A real unlocked slide can come off.

[Handslide inertia](../../orchestra_menagerie/generator/handslide.py) uses two straight tubes and a semicircle
of radius half the pitch. Linear density is π × wall × (outer diameter −
wall) × [8530 kg/m³](https://alloys.copper.org/alloy/C26000). Allocate 75%
of the remaining mass to a uniform crossbar at the grip and 25% to the
end of the crook. Include straight tube wall radius in transverse moments.
The moving center lies 316.9 mm ahead of the sleeve ends. Body center,
component allocation, ferrules and the water key are estimates.

## Motion and limits

Use the midpoint μ = 0.04 of the 0.03–0.05 greased-metal range quoted
by [Ekdahl, pp. 45–46](https://www.mech.kth.se/thesis/2001/lic/lic_2001_gitte_ekdahl.pdf#page=52).
Apply constant dry friction μmg ≈ 0.103 N for the moving mass. The
study's 737 g value does not identify the bare moving outer slide.
Approximate oil shear with two partially wetted cylindrical bearings.
For [Bach slide oil](https://connselmer.com/accessories/lubricants/bach-synthetic-plus-slide-oil-bso1zsg)
at 13.5 cSt, assumed 800 kg/m³ and 50% effective coverage, use
c = 2π × stocking outside diameter × wetted length × dynamic viscosity / radial gap,
about 0.498 N·s/m. Damping and friction are held fixed through travel
and orientation. Actual wetting, side loads, misalignment, air pressure,
rotational play, friction transitions and viscous forces need measurement.

With speed v > 0 on a level support and no external force, m v′ = −cv − μmg.
The [coasting test](../../tests/test_slide.py) checks both directions and two timesteps
against the integrated solution. Other tests push the handle, reach each
limit and check the resulting center of mass and grip location. These
are consistency checks for the selected assumptions.

The F trigger uses [Hisey's measured 14.32° input range](https://utexas.atlassian.net/wiki/spaces/RMD/pages/51054173/2.+Kinematics+Analysis)
on an unspecified trombone. Use the conventional 90° rotor, an assumed
27 × 25 mm plug and a 45 mm thumb arm, giving 11.13 mm transverse
motion. The [rotary model](rotary_valves.md#operating-model) supplies provisional
spring, mass fraction, paddle dimensions and oil shear parameters. The
angular reading is an input. The published mechanism's calculated output
angle does not provide an independent rotor measurement.
