# Violin vibrato

Vibrato is a small, regular swing in pitch. A violinist makes it by rocking the finger
that holds down a string. How much of that rocking reaches the string? Here a compliant
fingertip presses the A string of the violin at the note D5. The benchmark measures the forces on the fingerboard, slip, string
stretch and the pitch of a continuous bow stroke. The hand motion is prescribed. The
contact forces and pitch emerge from the simulation.

The [string model comparison](violin_transfer.md) repeats this gesture on a coarser stretchable
violin and the two-piece training strings, including the cost of streaming sound.

## Reproduce the experiment

Follow the [development setup](../CONTRIBUTING.md#set-up), including the native solver
build. Run the [benchmark](../benchmarks/violin_vibrato.py) from the repository root.

```sh
python benchmarks/violin_vibrato.py --case roll
python benchmarks/violin_vibrato.py --case level
python benchmarks/violin_vibrato.py --case all
python -m pytest tests/test_violin_vibrato.py
```

Each case writes a sensor CSV, a pitch CSV, a WAV and a JSON report to `build/vibrato`.
Use `--out` for another directory. Keep the Git revision alongside the package and
MuJoCo versions in the JSON. This is an offline experiment. The violin already
has four stretchable strings. The benchmark fixes its body and adds the optional
fingertip. A [robot hand](mechanics.md#press-and-pull-a-string) can use the same
strings directly.

## Board forces and pitch

With the same rolling motion, allowing the strings to stretch raises the measured
shear swing on the board from 0.97 N to 1.81 N. Pitch width changes by less than
one cent, 1/100 of a semitone. Keeping the stroke level reverses how pressure varies during the cycle.

Results below use MuJoCo 4.0.1. Load is mean downward force on the **board**. Shear and
downward force are median peak-to-peak swings over complete cycles. Positive lag means
fitted downward force peaks after bridgeward shear. Width is the distance between the
highest and lowest pitch in a cycle, measured in the rendered audio.

| Case | Load (N) | Shear (N) | Down (N) | Lag | Width (cents) |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Player, Fig. 13](https://www.jstage.jst.go.jp/article/biomechanisms/22/0/22_37/_pdf#page=7) | ~1.80 | ~1.74 | ~0.46 | ~22° | — |
| `roll` calibrated gesture | 2.19 | 1.81 | 0.45 | 5° | 41.5 |
| `level` remove inclination | 2.18 | 1.83 | 0.56 | −173° | 41.7 |
| `linear` constant normal stiffness | 2.20 | 1.24 | 0.42 | 15° | 38.9 |
| `transverse` lock axial motion | 2.25 | 0.97 | 0.45 | −2° | 41.4 |
| `light` lower preload for Fig. 13 | 1.81 | 1.62 | 0.42 | 9° | 40.0 |
| [Player, Fig. 10A](https://www.jstage.jst.go.jp/article/biomechanisms/22/0/22_37/_pdf#page=6) | ~1.29 | ~1.24 | ~0.50 | ~3° | — |
| `lighter` lower preload for Fig. 10A | 1.30 | 1.36 | 0.39 | 11° | 38.6 |

The main trial targets the **group** load. [Obata and Kinoshita (2014), §3.2.1](https://doi.org/10.3951/biomechanisms.22.37)
report 2.17 ± 1.10 N during vibrato and 2.18 ± 1.18 N without vibrato. The steady
simulation gives 2.21 N on the board. The total rolling
fingertip load is 3.96 N. The 1.77 N difference
from the board load is comparable to the 2.1 N needed to bring their string down to
the board in a separate test (§4.1). Instrument, tension and string height differ.

The two figures show individual traces from the same study. We used the group mean
and Fig. 13 to choose preload, stroke and inclination. The lighter cases change only
preload to approximate each trace's mean. Their residual force and timing errors
show how far that gesture carries across loads. None of these comparisons is a blind
test on a new player. In particular, the 1° inclination is a hypothesis about motion.
It cannot be inferred uniquely from the published forces.

### Reading the comparisons

The paper records positive longitudinal force toward the bridge and positive normal
force down. To repeat the approximate digitisation, render the embedded figures at
300 dpi and follow the centre of each trace from left to right. Coordinates below
start at the top left of each figure, excluding the page margins.

| Figure | Horizontal window (px) | Time scale | Zero rows, down / along | Pixels per N, down / along |
| --- | ---: | ---: | ---: | ---: |
| 13 | 150–700 | 113 px per 100 ms | 150 / 224.5 | 45.5 / 42 |
| 10A | 300–492 | 96 px per second | 273.7 / 329 | 58 / 58 |

Fit an offset, cosine and sine to both forces at the rate that minimises shear
residuals (about 5.26 and 5.28 Hz respectively). The phase difference gives the
lag. Read the force ranges between successive shear maxima, two cycles in Fig. 13
and nine in Fig. 10A. Plot resolution and window choice limit precision. The group
shear amplitude has an unclear peak convention, so we exclude it.

For the simulation this fit uses the known rate of the finger motion. The report keeps the
whole-record range (`*_pp_N`), twice the fitted amplitude (`*_cycle_N`), and the
median range between fitted shear maxima (`*_median_pp_N`). A short contact impulse
can dominate the whole-record range. In the lighter trial, for example, the
whole-record downward range is 0.76 N and the median swing is 0.39 N.
The tests check the median swings against Fig. 13 and bound the unfiltered
range and rapid changes separately. Correlation of the two unfiltered channels
is +0.99 in `roll`, compared with about +0.90 in Fig. 13. The exact short
impulses can vary with platform and MuJoCo version.

## What moves

The test setup, called the **rig**, holds the violin fixed with gravity enabled. It moves a
**support**, which stands in for the bone of the finger. Three rolling elements hang from the
support on their own springs and form the fingertip. They move along the string and normal to it.
The centre rides the A string. Two flanks 2 mm to either side touch the fingerboard. Their stiffness and mass weights
are ½, ¼, ¼. Each element has an 8 mm local radius. The rig compensates the fingertip's
weight. Its moving mass of 2 g, normal damping of 3 N s/m, rotational stiffness of
0.8 N m/rad, rotational damping of 0.0004 N m s/rad and friction coefficient of 0.75
are assumptions.

The support starts 3 mm clear at 81.525 mm from the nut and ramps up pressure for
120 ms. At 200 ms it starts rocking through ±0.36 rad and moving ±3.6 mm at 5.2 Hz.
Its path inclines 1° down toward the bridge relative to the nut–bridge line. This
adds ±63 µm of vertical travel. Only the support moves by command. No force waveform is imposed.

### Fingertip deformation

[Barbagli et al., equation 22](https://ai.stanford.edu/~barbagli/publications/BFBS_HS04.pdf#page=4)
give an instantaneous loading curve for compression `c`. In SI units each element
with weight `w` has force `F = w (190/2100) expm1(2100 c)` and tangent stiffness
`190 w + 2100 F`. Every 0.2 ms the rig evaluates this curve and centres a tangent
spring at the current compression. MuJoCo resolves that spring and contact at each
physics step. Negative deflection can pull the element back toward its own support.
The contact itself cannot pull on the instrument.

The parameter `depth` sets the starting pressure, or preload. It is the compression of a
linear spring of 1328 N/m that would give the same load. A 2.65 mm setting plus half
the 0.6 mm string diameter gives a nominal 3.92 N. We invert the summed
curve for that load with the centre raised by one string diameter. This sets the
support position before solving contact. The measured central compression averages
2.00 mm against 1.44 and 1.53 mm on the flanks. The nominal tangent stiffness is
8.42 N/mm. The lighter settings use 2.35 and 1.95 mm on the same linear scale.

The [underlying fingerpad measurements](https://pubmed.ncbi.nlm.nih.gov/10211451/)
used a flat surface and 0–2 N loads. Applying that curve to a string at higher total
load is an extrapolation. The model omits tissue relaxation, internal coupling
between contact patches and changes in contact area. It reports three local deformations.

- The linear control uses the secant estimate of 1328 N/m at 2 N from
  [Dzidek et al., Table 2 and equations 4.2 and 4.7](https://doi.org/10.1098/rsif.2016.0935).
- The shear spring and damper use 1480 N/m and 1.78 N s/m from
  [Wiertlewski and Hayward, Table 2](https://cim.mcgill.ca/~haptic/pub/MW-VH-JBM-12.pdf#page=4)
  at 1 N. Their measurement frequencies were above the vibrato rate. `firm` uses
  the 2 N stiffness of 1886 N/m and `soft` uses 380 N/m from a
  [static grasp study, Table 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC2826970/).
  Damping stays fixed.
- `legacy` combines several simplifications: a level ±3.8 mm stroke, 2.8 mm depth, a linear
  fingertip, strings that do not stretch and 1 ms control updates. Use `linear`, `transverse`
  and `level` to test them one at a time.

### Longitudinal string compliance

The [catalog model](modeling/bowed_strings.md#stretch-along-the-string) uses the
same construction for all four strings. The violin A has 58.89 N initial tension
and about 2450 N of axial rigidity. The `stiffer` case assigns 3272 N to this
string alone. It covers the possibility that a longer piece of string stretched in the
measurement behind the catalog value.
The other strings retain the catalog parameters. Quarter-length motion falls
from 4.46 to 3.61 µm peak to peak. Median shear changes by less than 0.01 N.

The rig advances at the catalog step of 1 µs. In the `transverse` control
all strings move down and sideways but not along their length, at the same time step. The `refined` case halves the step to 0.5 µs.
Both median force swings change by less than 0.001 N. The estimated pitch width
changes from 41.5 to 39.9 cents.

## Sensors and sound

Every millisecond the rig recomputes forces at the current configuration. It maps
[contact frames](https://mujoco.readthedocs.io/en/stable/computation/index.html#contact)
to axes toward the bridge, across toward E and down. Board readings include direct
skin contact and string contact. The probe measures all its contacts. String shear
excludes the normal component. Slip is mean absolute pad surface speed relative to
the string along its axis, including rotation. Slip and stop location are weighted
by normal force across contacts.

In `roll`, the material point one quarter of the way along the string moves only
4.46 µm peak to peak (`axial_m`). The contact location moves 6.03 mm (`stop_m`).
The bridge span's elastic tension averages 59.10 N and varies by 0.045 N. Rolling
slip averages 1.42 mm/s. With translation alone (`slide`), slip increases to
9.64 mm/s, contact travel falls to 1.40 mm and vibrato width falls to 11.0 cents.
Both cases maintain contact. In the `air` control the finger stays above the string, and the open A sounds.

For each span, `h` is its length on the open string and `s` is its current length.
The initial tension is `T₀`. The [axial rigidity](modeling/bowed_strings.md#stretch-along-the-string)
`EA` sets how much the tension changes as the string stretches.
The new tension is `T = T₀ + EA (s/h − 1)`. The same mass now spans length `s`,
so the linear density changes by a factor of `h/s`. At the original wave speed the same
travel time corresponds to length `sqrt(h s T₀/T)`. The rig sums the portions between
the contact and bridge, including the partial span at the finger. Subtracting that
sum from the scale length gives `sound_stop_m` for the [audio engine](audio.md#bowed-strings).
This approximates the travel time of a wave along the vibrating part. The engine keeps its nominal impedance and has no
feedback to the finger. The bow moves at 0.19 m/s with 0.22 N force 35 mm from the
bridge. No target pitch, score or recorded samples enter synthesis.

The first 400 ms settle the gesture. The next two seconds supply the measurements.
The WAV adds 225 ms of release and decay. Pitch uses normalised autocorrelation on
25 ms windows every 5 ms from 350 to 800 Hz. A missing estimate suppresses rate and
width. Below 2 cents of variation the report gives zero rate and the observed range.
Otherwise it searches 2–10 Hz and requires a dominant periodic component and three
complete cycles. [MacLeod (2008), Table 2](https://doi.org/10.1177/0022429408323070)
reports 42 ± 8 cents and 5.64 ± 0.37 Hz across violin notes played next to the nut (first position). These
data pool strings, notes and dynamics. Our measured 41.5 cents and 5.2 Hz come from
one modelled note with a prescribed motion rate.

The `fast` case changes the gesture rate to 6 Hz. For one player's D5 at this rate,
[Fukuhara et al. (2019), Table 1](https://doi.org/10.1299/jsmermd.2019.1P1-P02)
report a 27 Hz range. The simulated range after settling is 14.1 Hz.
[Obata et al. (2009), p. 44](https://performancescience.org/wp-content/uploads/2024/12/ISPS-2009-Program.pdf#page=44)
observed players pressing and shaking harder at higher rates. Here the rig keeps
the stroke and preload fixed. It has no muscles or feedback controller.
