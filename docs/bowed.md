# Bowed instrument setup

These are composite setups in millimetres. A row describes a nominal instrument for repeatable simulations. No single specimen supplied all of its dimensions. The inputs are in [catalog.json](../orchestra_menagerie/catalog.json) and [strings.json](../orchestra_menagerie/strings.json). [String physics](string_physics.md) derives the tension and stiffness.

| Model | Speaking length | Body | Nut span | Bridge span | Board length | Board widths | Low to high action |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Violin | 325 | 356 | 16.3 | 33.5 | 270 | 23.5 → 42 | 5 → 3.5 |
| Viola | 370 | 410 | 17 | 37 | 300 | 25 → 45 | 5.5 → 5 |
| Cello | 690 | 755 | 22 | 47 | 580 | 32 → 62 | 6.5 → 5.75 |
| Double bass | 1060 | 1110 | 30 | 80 | 850 | 42 → 94 | 8 → 5 |

## Provenance

- [Pirastro](https://www.pirastro.com/public_pirastro/pages/en/Vibrating-String-Length/) supplies the speaking lengths. Each actual three-dimensional string path has this length at rest. Splay and crown move the bridge contact points slightly along X.
- [William Harris Lee sizing charts](https://whlee.com/news/string-teacher-tips/) supply body and board lengths, first-to-fourth string spacing, board projection, tailpiece length and bridge foot width. The rows used are 4/4 violin, medium viola, 4/4 cello and 3/4 bass. The viola feet span the middle of the 48–50 range. This chart uses 330, 375, 695 and 1060 for speaking length. We adopted the string manufacturer's lengths to keep the tuning model consistent.
- [V. Richelieu fingerboard specifications](https://www.vrichelieu.com/tips-for-fingerboard-fittings) give width pairs for regular violin, 16-inch viola and bass, and edge heights for all four. Widths were applied over the catalog lengths, shortening the nominal viola and bass boards by 5 and 28. [David Alabaster](https://guitars.davidalabaster.com/cello-specification-pricing/) supplies the cello widths.
- Action means vertical clearance **from the underside of the string** to the upper surface at the bridge end of the board. Low and high values use the midpoints of [these workshop ranges](https://adbowsllc.com/2019/11/12/checking-over-a-setup-on-a-violin-viola-and-cello/) for violin through cello. [Medium-low bass setup](https://www.theluthier.us/neck-geometry-and-playability) gives 8, 7, 6, 5. Other inner values are linear interpolations.
- The violin nut clearance of 0.25 uses the low end described in the workshop article. Viola, cello and bass nut clearances are estimates. Violin and viola relief of 0.5 follows the Richelieu specifications. Cello and bass relief are estimates. Crown radii are design choices. No measured bridge template has been digitized.

## Construction and checks

The spans are interpreted as transverse centre-to-centre distances with equal projected steps, not arc lengths. A circular crown places the four anchors at each end. The underside depends on the radius of each string. The board spans six longitudinal sections. Each convex mesh connects the four desired contact heights and the two edges at adjacent stations. For position u along the board the sampled gap is (1−u)·nut + u·action + 4u(1−u)·relief. The projection is from the extended centre chord to the body crown at the bridge.

The [setup tests](../tests/test_setup.py) ray-cast against compiled collision surfaces near each end and at the midpoint for all 16 strings. A guided 650 g test mass deliberately pushes the second string onto the board at one-quarter scale. Its removal must leave the string free. This is a stress test. The chosen load does not estimate playing force. Preserve the supplied `ccd_tolerance=1e-10` and `ccd_iterations=150` when attaching models. A looser tolerance produced spurious opposing normals and trapped a pressed string after unloading.

The body outline follows the nominal length between its end stations. Widths, arching, rib depth, neck, pegbox, bridge cut, feet, rests, endpin extension and collision envelopes are simplified. The heel connects the neck to the upper body. The tailpiece length includes its rounded ends. Tailpiece, peg strings and afterlengths are decorative. The inertial model is an equivalent box with an assumed centre of mass. A real setup also needs inspection of string heights between stations, bridge and neck angles, clearances for string crossings, actual mass properties and support contacts. These are outstanding measurement tasks.

## Bows

Each instrument has its own bow. All four are rigid, with friction on the hair but no rosin law, camber or
flex. The balance point and swing weight are measured from the frog end of the hair.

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

[The tests](../tests/test_bow.py) hang each bow from a hinge to recover its mass, balance and swing weight, rest it on a rod
and compare the force with the lever rule, and check that it reaches every string of its instrument.

### Moving added masses on the violin bow

The [2025 journal paper on the same bow, Table 1 and §3.2](https://acta-acustica.edpsciences.org/articles/aacus/pdf/2025/01/aacus240059.pdf#page=8)
measures four more arrangements of the added masses. [A test](../tests/bow_loads.py) moves the point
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
