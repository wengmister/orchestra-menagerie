# Bowed strings and bows

This page records where the numbers in the models come from, and the choices we made. You do not
need it to use the models. The [glossary](../glossary.md#strings-and-bows) explains the instrument terms.

The violin, viola, cello and double bass combine dimensions from several instruments.
The table gives the main distances. All lengths in this section are in millimetres. Use the [catalog](../../orchestra_menagerie/catalog.json)
for the full geometry and the [string data](../../orchestra_menagerie/strings.json) for each string.

[Setup](#setup) · [Bows](#bows) · [String tension and bending](#string-tension-and-bending)

## Setup

The speaking length is the part of an open string that vibrates, from the nut to the bridge. Action is
the height of the lowest and highest string above the bridge end of the fingerboard.

| Model | Speaking length | Body | Nut span | Bridge span | Board length | Board widths | Low to high action |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Violin | 325 | 356 | 16.3 | 33.5 | 270 | 23.5 → 42 | 5 → 3.5 |
| Viola | 370 | 410 | 17 | 37 | 300 | 25 → 45 | 5.5 → 5 |
| Cello | 690 | 755 | 22 | 47 | 580 | 32 → 62 | 6.5 → 5.75 |
| Double bass | 1060 | 1110 | 30 | 80 | 850 | 42 → 94 | 8 → 5 |

### Sources

- [Pirastro](https://www.pirastro.com/public_pirastro/pages/en/Vibrating-String-Length/) supplies the speaking lengths. Each actual three-dimensional string path has this length at rest. Splay and crown move the bridge contact points slightly along X.
- [William Harris Lee sizing charts](https://whlee.com/news/string-teacher-tips/) supply body and board lengths, first-to-fourth string spacing, board projection, tailpiece length and bridge foot width. The rows used are 4/4 violin, medium viola, 4/4 cello and 3/4 bass. The viola feet span the middle of the 48–50 range. This chart uses 330, 375, 695 and 1060 for speaking length. We adopted the string manufacturer's lengths to keep the tuning model consistent.
- [V. Richelieu fingerboard specifications](https://www.vrichelieu.com/tips-for-fingerboard-fittings) give width pairs for regular violin, 16-inch viola and bass, and edge heights for all four. Widths were applied over the catalog lengths, shortening the nominal viola and bass boards by 5 and 28. [David Alabaster](https://guitars.davidalabaster.com/cello-specification-pricing/) supplies the cello widths.
- Action means vertical clearance **from the underside of the string** to the upper surface at the bridge end of the board. Low and high values use the midpoints of [these workshop ranges](https://adbowsllc.com/2019/11/12/checking-over-a-setup-on-a-violin-viola-and-cello/) for violin through cello. [Medium-low bass setup](https://www.theluthier.us/neck-geometry-and-playability) gives 8, 7, 6, 5. Other inner values are linear interpolations.
- The violin nut clearance of 0.25 uses the low end described in the workshop article. Viola, cello and bass nut clearances are estimates. Relief is the shallow hollow along the board, `scoop_mm` in the catalog. Violin and viola relief of 0.5 follows the Richelieu specifications. Cello and bass relief are estimates. Crown radii are design choices. No measured bridge template has been digitized.

### Construction and checks

The spans are interpreted as transverse centre-to-centre distances with equal projected steps, not arc lengths. A circular crown places the four anchors at each end. The underside depends on the radius of each string. The board spans six longitudinal sections. Each convex mesh connects the four desired contact heights and the two edges at adjacent stations. For position u along the board the sampled gap is (1−u)·nut + u·action + 4u(1−u)·relief. The projection is from the extended centre chord to the body crown at the bridge.

The [setup tests](../../tests/test_setup.py) ray-cast against compiled collision surfaces near each end and at the midpoint for all 16 strings. A guided 650 g test mass deliberately pushes the second string onto the board at one-quarter scale. Its removal must leave the string free. This is a stress test. The chosen load does not estimate playing force. Preserve the supplied `ccd_tolerance=1e-10` and `ccd_iterations=150` when attaching models. A looser tolerance produced spurious opposing normals and trapped a pressed string after unloading.

The body follows the nominal length. The arching, neck, bridge and contact surfaces are simplified.
Convex sections follow the body outline. The scroll, pegs and tailpiece have their own
[contact surfaces](../contact.md). String ends outside the playing length are decorative. An equivalent box
approximates the body's inertia. Its center of mass is estimated. For tasks involving a chin rest,
endpin or string crossing, check the clearances and support points on the intended instrument.

### Carved body

The visible top is an arched plate with two open, f-shaped sound holes. Through them you see the
inside of the back. The plate edges are rounded and overhang the sides, and three thin bands draw the
inlaid border (purfling). On the 356 mm violin the upper ends of the sound holes are
[42 mm apart](https://www.makingtheviolin.pro/front/marking-and-fluting-the-f-holes/), and their inner
notches line up with the bridge. The other instruments use the same shape scaled to their own size.
The colors follow the [Gould violin](https://www.metmuseum.org/art/collection/search/503045) in the
Metropolitan Museum of Art.

These meshes have no mass and no contact. The simpler body sections described above still stop a finger,
also over the sound holes. [The plate tests](../../tests/test_carved_plates.py) check that each top is a
closed surface with two openings and cast rays through both ends and the middle of every sound hole.

## Bows

Each instrument has its own bow. All four are rigid, with friction on the hair but no model of rosin, of the
curve of the stick (camber) or of bending. The balance point and swing weight are measured from the frog end of the hair,
next to the hand. Swing weight is the moment of inertia about that point.

| Bow | Mass | Balance | Swing weight | Total length | Hair | Head | Frog | Ribbon |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Violin | 60.05 g | 195 mm | 4.92 g m² | 730 mm | 647 mm | | 45 mm | 10 mm |
| Viola | 70 g | 195 mm | 5.74 g m², estimated | 745 mm | 650 mm | 31 mm | 48 mm | 11 mm |
| Cello | 80.3 g | 170 mm | 5.58 g m², estimated | 715 mm | 600 mm | 31 mm | 51 mm | 12 mm |
| Double bass, French | 137.3 g | 133 mm | 8.03 g m², estimated | 711 mm | 559 mm | 44 mm | 68 mm | 15 mm |

### Violin

The model combines measurements from different bows. [Ablitzer, Dauchez and Dalmont (2012), Table III](https://doi.org/10.3813/AAA.918544) report 730 ± 1 mm from the stick origin and 647 ± 1 mm hair length for bow B1 without hair tension. [Schoonderwaldt, Guettler and Askenfelt (2003)](https://knutsacoustics.com/files/Bow-width-SMAC03-.pdf#page=1) describe a roughly 10 mm ribbon width.

[Salvador-Castrillo et al. (2023), Table 1, configuration A](https://dael.euracoustics.org/confs/fa2023/data/articles/000877.pdf#page=5) give a mass of 60.05 g, balance 195 mm from the beginning of the ribbon at the frog, and moment of inertia 4.92 g·m² about that pivot. Their experimental bow carried added masses. These values represent that particular configuration. They do not establish the typical distribution for a production bow.

### Viola, cello and double bass

- **Frog and ferrule** of all four bows follow
  [James, *Practical Acoustics of Instruments of the Violin Family*, Table 7.1](https://www.henrystrobel.com/chapter_7_the_bow.pdf#page=6),
  which lists standard measurements. The ribbon is taken as 3 mm narrower than the ferrule, as on the violin.
- **Viola.** 70 g is the standard in the same table, with a range of 68 to 74 g. A
  [bow by Olivier Connet](https://olivierconnet.com/en/product/viola-bow/) gives the length and hair, and weighs
  70.5 g. James recommends a balance point 24 to 25 cm from the end of the wooden shaft. The model uses the middle.
- **Cello.** Mass, length, hair and balance point, 25.4 cm from the screw, belong to one
  [bow by Olivier Connet](https://olivierconnet.com/en/product/cello-bow-in-silver-olivier-connet/). They agree with
  the standard 80 g and 71.5 cm, and with the balance point James recommends.
- **Double bass.** Medians of ten French bows sold by Upton Bass, which lists the weight, length, hair and balance point
  of each one ([1](https://uptonbass.com/shop/sold-french-style-brazilwood-double-bass-bow-lightweight/),
  [2](https://uptonbass.com/product/sold-blonde-french-style-bow/),
  [3](https://uptonbass.com/product/sold-johann-mennig-double-bass-bow-french-style/),
  [4](https://uptonbass.com/product/sold-brazilwood-double-bass-bow-french-style/),
  [5](https://uptonbass.com/product/sold-a-schroetter-double-bass-bow-french-style/),
  [6](https://uptonbass.com/product/sold-german-stamped-workshop-double-bass-bow-french-style/),
  [7](https://uptonbass.com/product/sold-ary-france-french-style-double-bass-bow-2/),
  [8](https://uptonbass.com/product/sold-f-c-pfretzschner-bass-bow-french-style/),
  [9](https://uptonbass.com/shop/sold-ary-france-french-style-double-bass-bow/),
  [10](https://uptonbass.com/product/sold-morizot-french-style-double-bass-bow/)). The listings do not say where the
  balance point is measured from. Bass players [measure it](https://www.talkbass.com/threads/bow-balance.272695/) from the
  end of the stick without the button, so the model does too. Two listings give a 25 mm button.
- **Head, button and depth** come from bows in the
  [Historical Instrument Collection of Birmingham City University](https://www.bcu.ac.uk/conservatoire/research/hic/the-collection/string-bow).
  Heads are the mean of two violas (30 and 31.5 mm), four cellos (29.5 to 33 mm) and two basses (40.5 and 47 mm). Hair and
  stick are separated by the frog height less 2 mm, as on the violin. Cello and bass sticks have the mean width of the
  sticks there. The viola stick is assumed to match the violin.

A balance point given from the end of the bow is moved to the end of the hair by subtracting the part behind the hair,
which is the total length less hair and head. For the cello this is 254 − (715 − 600 − 31) = 170 mm.

**Swing weight is an estimate for these three.** No published measurement was found. On the violin bow, mass spreads
around the balance point by 209 mm, or 28% of a standard 745 mm bow. A uniform rod gives 29%. The other bows use the same
28% of their length:

    swing weight = mass × (balance² + depth² + (0.281 × length)²)

Here depth is the height of the hair below the center of mass. A spread of 25 to 31% changes the result by 11 to 15%.
A cruder estimate from the weights of stick, frog, hair and head comes out 7 to 15% higher for all four bows, including
the measured one. To measure a bow, let it swing from a nail at the frog and time it.

### Construction

The center of mass lies at mid-height of the violin frog. The transverse moments are equal. The radius of gyration about the
long axis is assumed to be a third of the distance between hair and stick. Ribbon thickness and hair elevation are
approximations. The violin bow has no separate head, so its stick ends with the hair.

[The tests](../../tests/test_bow.py) hang each bow from a hinge to recover its mass, balance and swing weight, rest it on a rod
and compare the force with the lever rule, and check that it reaches every string of its instrument.

**The hair has round edges.** A tilted bow plays on one edge of its ribbon. MuJoCo pushes a string that has sunk into
a sharp box out through the nearest side. Once a thin string sinks in deeper than its own radius, 0.165 mm on the
violin's E string, that can be the narrow side, and the bow gets a knock along the string. The hair is therefore a
box that is 0.3 mm smaller on every side, with a contact `margin` of 0.3 mm. Its outside keeps the published
width and length and 0.8 mm of thickness. Read the outside as `geom_size + geom_margin`. The viewer
draws the smaller box.

The [guided bow](../../tests/bow_tilt.py) leans 15° and strokes a string at 0.4 m/s. The table compares a sharp ribbon
of the same outside with the round one on MuJoCo 4.0.1.

| String and stroke | Peak along the string | Mean across it | Time in contact |
| --- | ---: | ---: | ---: |
| Violin E, 1 N after a 3 mm drop | 328 → 0.4 N | 0.92 → 0.91 N | 98.4 → 98.4% |
| Violin E, 2.5 N | 787 → 0.9 N | 2.32 → 2.34 N | 98.6 → 98.8% |
| Viola A, 3 N after a 3 mm drop | 644 → 4.4 N | 2.79 → 2.77 N | 98.7 → 98.8% |
| Intermediate violin E, 5 N after a 5 mm drop | 34 → 4.3 N | 4.75 → 4.75 N | 84.8 → 85.0% |

On MuJoCo 4.2.0 the sharp ribbon also stayed below 6 N in all four cases.
For example, the first stroke peaked at 0.46 N with sharp edges and 0.42 N with round edges.
The test checks the force limit, mean load and contact time on both MuJoCo versions.

The first three use a violin and viola whose strings do not stretch, at 6.25 µs steps. The catalog violin at 1 µs steps lets the E string
sink in by 0.12 mm at most, even with 8 N after a 5 mm drop, and gave no knocks with either ribbon. Cello and
double bass strings are thicker and gave none either. Run `python tests/bow_tilt.py` with the repository root
and its `tests` folder on `PYTHONPATH` to repeat the comparison.

### Moving added masses on the violin bow

The [2025 journal paper on the same bow, Table 1 and §3.2](https://acta-acustica.edpsciences.org/articles/aacus/pdf/2025/01/aacus240059.pdf#page=8)
measures four more arrangements of the added masses. [A test](../../tests/bow_loads.py) moves the point
masses in the model from arrangement A to B, C, D and E and compares the result with the
measurements, which played no part in choosing the model.

| Arrangement | Mass error | Balance error | Swing weight error |
| --- | ---: | ---: | ---: |
| B | 0.200% | 0.510 mm | 0.495% |
| C | 0.067% | 0.587 mm | 0.292% |
| D | 0.033% | 0.357 mm | 0.171% |
| E | 0.199% | 1.092 mm | 0.169% |

This shows that the rigid-body bookkeeping is right. It says nothing about how the stick or
hair bend, because every arrangement uses the same bow and the masses are known.

## String tension and bending

These calculations describe the forces a hand or bow feels in MuJoCo.
The [sound engine](../audio.md#bowed-strings) computes the audible vibration separately.

### String measurements

[Charlotte G. M. Desvages, *Physical Modelling of the Bowed String and Applications to Sound Synthesis*, PhD thesis, University of Edinburgh, 2018, pp. xxix–xxx](https://era.ed.ac.uk/server/api/core/bitstreams/339a88bd-99b0-4a6d-b0f4-3dff86a836b2/content#page=30) compiles estimates and measurements from Pickering, Percival and Guettler. The bass source is an unpublished report. [The data file](../../orchestra_menagerie/strings.json) records the speaking length, linear density, radius and reference tension. These are representative strings from the literature. No commercial string set or individual instrument is claimed.

The source uses 320, 380, 690 and 1060 mm. The catalog uses [Pirastro's 325, 370, 690 and 1060 mm](https://www.pirastro.com/public_pirastro/pages/en/Vibrating-String-Length/). Retuning a given string to the same fundamental at a different length requires changing the tension. The model preserves linear density and radius and computes tension at the catalog length. Its frequency convention is equal temperament and A4 = 440 Hz.

### Equations and units

The model includes linear bending. It follows the pinned stiff-string equation in Desvages, §2.1, with both the displacement and bending moment zero at each end. The instrument body is rigid. Frequency, force and stiffness are separate observables.

- For speaking length L in metres, linear density μ in kg/m and open frequency f in Hz, total string mass is μL. The ideal tension-only estimate is T₀ = μ(2Lf)² in newtons.
- Young's modulus E is in pascals. For a circular core of radius r, flexural rigidity EI = Eπr⁴/4 in N·m². The [data file](../../orchestra_menagerie/strings.json) uses the thesis moduli and its **assumption** that a wound core has half the overall radius. We model the violin E as plain and every other string as wound. Bass E = 200 GPa is an assumed steel value. The construction of these particular strings has not been measured. Changing a core fraction from 0.5 to 1 multiplies EI by 16.
- For a mode n, let q = nπ/L. Then (2πfₙ)² = (Tq² + EI q⁴)/μ. To tune the first mode, set T = T₀ − EI(π/L)². The correction is small but significant to the parameter definition.
- Under a small transverse point load at x, the tension-only stiffness is TL/[x(L−x)] in N/m. This follows by summing the transverse restoring forces from the two straight sections. See [Zollner, §1.5.1](https://www.gitec-forum-eng.de/wp-content/uploads/2020/08/poteg-1-5-1-deconvolution-dispersion.pdf#page=1). This limiting expression gives 4T/L at midspan and 2.78 times that at 10% of scale.
- With bending, solve EI y'''' − T y'' = P δ(x−a) with pinned ends. At the load point a, define λ = √(EI/T). The static compliance y(a)/P equals [a(L−a)/L − λ sinh(a/λ) sinh((L−a)/λ) / sinh(L/λ)] / T. [The implementation](../../orchestra_menagerie/generator/strings.py) uses decaying exponentials to avoid overflow. Stiffness is the inverse compliance. The result is valid before board contact.
- A small pull along a straight string at distance x from the nut gives displacement per unit force x(L−x)/(EA L). The two lengths of string act as springs in parallel. This approximation assumes fixed ends and no slip.

Derived values run from low to high. The numbers are continuum predictions. No physical force curve has been measured in this project.

| Instrument | Tension (N) | Flexural rigidity (µN·m²) | Midpoint stiffness (N/m) |
| --- | --- | --- | --- |
| Violin | 45.28, 58.66, 58.89, 75.28 | 7.67, 8.39, 7.75, 36.38 | 559, 724, 726, 931 |
| Viola | 45.63, 45.65, 59.50, 86.93 | 14.92, 4.95, 6.36, 4.19 | 495, 494, 644, 941 |
| Cello | 172.71, 112.66, 102.65, 153.01 | 295.49, 56.56, 46.00, 24.27 | 1005, 654, 596, 888 |
| Double bass | 310.47, 301.21, 291.64, 285.73 | 26851, 7996, 2344, 707 | 1193, 1148, 1106, 1081 |

### Stretch along the string

Axial rigidity EA relates a change in tension to a fractional change in length.
A larger value means less stretch for the same pull.

| Instrument | EA from lowest to highest string (N) | Physics step (µs) |
| --- | --- | ---: |
| Violin | 2175, 2099, 2450, 6986 | 1 |
| Viola | 1842, 706, 2102, 2069 | 2.5 |
| Cello | 9120, 2472, 3801, 2761 | 6.25 |
| Double bass | 259778, 141764, 76749, 42148 | 5 |

[Pickering, Table 1](https://knutsacoustics.com/files/pickering-elasticity-of-violin-strings.pdf#page=2)
gives example violin spring rates of 6630, 6400, 7470 and 21300 N/m (medium
Dominant G, D and A and a thin Supersensitive E). Multiply by the assumed 328 mm
test length to estimate EA. Another 110 mm of string lay outside the speaking
length. The [vibrato sensitivity case](../vibrato.md#longitudinal-string-compliance)
checks what happens if that length also stretched. These are representative
strings, with no measurements on the particular set used for the other parameters.

For viola, cello and bass we estimate EA = Eπr² with the same assumed core radius
and modulus used for bending. Doubling the core radius quadruples this estimate.
Winding and core construction are especially uncertain on bass. The resulting
forces have yet to be checked against measurements on these twelve strings.

### How MuJoCo represents a string

Each of the 27 interior points can move down, sideways and along the string.
Each of the 28 spans contributes half its mass to each endpoint. One-dimensional
flex edges carry collisions. The nut and bridge anchors stay fixed in the body frame.

For initial span length h, a spatial tendon has stiffness EA/h and free length
h(1−T/EA). At the tuned length it carries tension T. Force follows the instantaneous
span direction. Lengthening the span by Δh adds EA Δh/h to tension. A slack span
carries no elastic tension. The small transverse stiffness T/h already comes from
the change of direction, so the transverse tendons contribute damping only.

For each interior point, two further fixed tendons penalize the difference in adjacent slopes, one per direction. With neighbouring lengths h₁, h₂ and slope difference Δ, the bending energy is EI‖Δ‖²/(h₁+h₂). A localized displacement checks the passive restoring work of both mechanisms for every string and transverse axis. Endpoints have no slope constraint.

The nodal spacing limits off-node accuracy. For a load at fraction a between two nodes, the linear interpolant underestimates tension-only compliance by h·a(1−a)/T. This error grows relative to the correct value close to an anchor. Bending introduces a further challenge because a grid coarser than λ cannot resolve the neighborhood of a concentrated load. Numerical dispersion can outweigh the physical shift of high partials, the upper frequencies in a note. A stopped note with a short residual length has fewer effective spans, so the open-string frequency test cannot certify high positions.

The mesh uses approximately equal increments of log(u/(1−u)) between 5% and 95%, where u = x/L. The mesh concentrates nodes near the ends. This bounds the estimated relative interpolation error for a tension-only point load in that region to 5.77%. Loads in the first or last 5% can still have much larger errors.

We use 0.02 N·s/m transverse difference damping, 0.01 N·s/m edge damping and
0.025 N·s/m spatial tendon damping. A 10⁻¹² m lower spring bound preserves
damping in slack spans across the [MuJoCo cable change](https://mujoco.readthedocs.io/en/stable/changelog.html).
These values, friction and solver impedance are engineering choices. They do not
describe measured decay or rosin friction. Use Euler at the steps above to resolve
the fast longitudinal motion. The [stability check](../../tests/test_longitudinal.py)
covers small oscillations around a taut string.

Upper partials are flat because the mesh has only 28 spans. On the violin the fundamental is within
0.3 cents (hundredths of a semitone), the fifth harmonic is 43 cents flat and the tenth 144 cents flat. The [audio model](../audio.md)
solves the strings separately and does not inherit this error.

### Checks

[The string tests](../../tests/test_strings.py) press each string with a 60 g ball at 10%, 25%, 50%
and 87.5% of its length. They compare the deflection with stiff-string theory and measure
the pitch of each freely vibrating string. Model and theory share the same inputs.
See [validation](../validation.md#strings-and-bows) for the size and scope of the pitch errors.
The [training strings](../training_strings.md) are a simpler version derived from the same data.
