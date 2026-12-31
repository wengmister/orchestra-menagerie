# Comparing the violin string models

The **intermediate violin** uses fewer points per string than the full model.
The benchmark pairs it with a fingertip whose contact settings apply only to the string.
Use it for fast feedback on stopping, sliding and rolling. In a sweep of finger loads and speeds it reproduced the
onset of sustained sliding within 2.2 ms of the full violin on MuJoCo 4.0.1 and 4.2.0.
It still exaggerates longitudinal motion during rolling and takes longer to settle
after a fast stroke. Check these effects and impacts on the full violin.

The [glossary](glossary.md#strings-and-bows) explains the violin terms. The reference here is the simulated catalog violin. These tests replay prescribed finger
movements to measure the response of the string model.

| Violin | Physics step | String coordinates | Use |
| --- | ---: | ---: | --- |
| [Full](modeling/bowed_strings.md) | 1 µs | 324 | Reference, free vibration and plucking |
| Intermediate | 200 µs | 132 | Stopping, finger slip, shear and rolling vibrato |
| [Training](training_strings.md) | 1 ms | 16 | Fast contact tests with two sprung pieces |

## Run it

Follow the [development setup](../CONTRIBUTING.md#set-up) including the native audio build.
Generation alone needs no solver build. The catalog and other instruments are unchanged.
For independent scenes, [select the same grid in Instrument or Orchestra](mechanics.md#choosing-bowed-strings).

```sh
python -m orchestra_menagerie.generator --intermediate-strings --model violin --out variants
python benchmarks/violin_transfer.py --case roll --models intermediate --seconds 10 --paced --out build/pace
python benchmarks/violin_slip.py --out build/violin-slip
python benchmarks/violin_transfer.py --out build/violin-transfer
```

The last command runs all gestures and rigid probes. Allow several minutes per full gesture.
Use `--case roll`, `slide`, `offset` or `probes` to select one. The
[benchmark](../benchmarks/violin_transfer.py) writes JSON summaries and, for each gesture,
a sensor CSV, pitch CSV and normalized WAV per model. Use separate output folders for different
MuJoCo versions and record the Git revision. Include `full` in `--models` for signed trace errors.
Add `original` to also run the intermediate violin with the full violin's fingertip settings.
For example, use `--case slide --models full original intermediate`.

```python
import mujoco as mj
from orchestra_menagerie.generator import xml
from orchestra_menagerie.mechanics import StringSensor

spec = mj.MjSpec.from_string(xml("violin", intermediate_strings=True, fixed=True))
model = spec.compile()
sensor = StringSensor(model, 2)  # A, with the same API as the full violin
```

Use stock MuJoCo and keep the violin's solver and collision settings. When composing a
scene, the parent controls the step. The [guided bow](../benchmarks/training_strings.py)
uses the violin as parent and copies its options to the bow before attachment. Keep a
smaller step if another part of the scene needs it. In a mixed scene give the sensor the
[attachment prefix](mechanics.md#press-and-pull-a-string).

## Use the finger contact calibration

The intermediate violin’s MuJoCo XML file defines a set of contact settings named
`violin_string_pad`. A collision shape (a MuJoCo `geom`) can inherit these settings. The
benchmark automatically applies it to the centre of the compliant fingertip. An
existing hand needs to opt in on its string-facing surface. For example, a sphere
on a separately sprung skin body can use

```xml
<geom class="violin_string_pad" type="sphere" size="0.008" mass="0.001"/>
```

With the Python API, pass `default=spec.find_default("violin_string_pad")` when
adding the geom. Include the violin's prefix if looking up the class after attachment.
The class supplies the test pad's collision masks (8 and 2), friction (0.75, 0.001,
0.0001) and priority 5. Check the masks against other objects in a composed scene.
Use separate contacts for the flanks that press the board. The class alone does
not create the [test probe and skin springs](vibrato.md).

The pad's higher priority overrides the flex's contact settings. With the full violin's
`solref="0.00015 1"` and `solimp="0.99 0.999 0.0001 0.5 2"`, the intermediate model often
held the string too long, then jumped and briefly lost contact. At a 0.2 ms step,
`solref="0.0019 0.28"` and `solimp="0.97 0.999 0.0001 0.5 2"` spread the response
over more steps and let the surface creep as the shear builds. These are numerical
settings chosen using the sweep and vibrato gestures. All trials use the same
finger geometry, skin springs, friction and commanded motion for a given gesture.
One setting covers all loads, all speeds and both MuJoCo versions. The bow, the rigid probes,
the board contacts and the full and training models do not use it.

## Sliding and reversing

The [slip benchmark](../benchmarks/violin_slip.py) samples three violins at 5 kHz. They are the
full violin, the intermediate violin with `violin_string_pad`, and the intermediate violin with the
full violin's pad settings. The last one shows what the pad settings contribute.

The fingertip hangs on springs from a moving [support](vibrato.md#what-moves). It presses the
A string for 200 ms before the support travels 5.4 mm toward the bridge, rests
for 60 ms, travels 10.8 mm toward the nut and rests again. Each leg has 5 ms
acceleration and braking ramps. The support stays level with zero commanded
rotation. The pad can still roll on its springs.

Use `--case sweep` for all nine combinations of 1.95, 2.35 and 2.65 mm equivalent
preload depth with 30, 60 and 120 mm/s support speed. Full-model mean normal
loads ranged from 2.28 to 2.96 N. Depth sets the press command, and the measured
force varies with motion. Contact area and pressure in pascals are unknown.
Use `--case check` for two pairs held back during calibration, 2.15 mm at
45 mm/s and 2.50 mm at 90 mm/s. The default runs both groups and writes a
JSON report per group plus named NumPy sensor arrays for each trial.

In the table, near-stick duration is the longest time the finger stays almost still during a
stroke. Sustained onset is the moment when steady sliding starts. See the
[exact definitions](#reading-the-slip-report).

| Sweep, MuJoCo 4.0.1 | Full | Intermediate, full violin's pad | Intermediate |
| --- | ---: | ---: | ---: |
| Lowest loaded fraction in any trial | 100% | 97.81% | 100% |
| Highest observed slip speed (mm/s) | 148 | 1,010 | 141 |
| Sustained sliding onsets detected | 18/18 | 6/18 | 18/18 |
| Mean speed late in the holds (mm/s) | 9.13 | 1.04 | 9.09 |
| Signed slip velocity error (mm/s) | — | 30.80 | 0.90 |
| Signed string shear error (N) | — | 0.276 | 0.018 |
| Near-stick duration error (ms) | — | 69.89 | 2.57 |
| Sustained onset error, matched legs only (ms) | — | 10.70 | 0.70 |

At 2.35 mm and 30 mm/s the longest nearly stationary interval on the return
stroke lasted 18.8 ms on the full violin and 19.0 ms on the intermediate one. With the full
violin's pad settings the intermediate violin held for 189.4 ms.
Across the sweep the intermediate interval was within 1.8 ms on reversal. The initial
grip was harder to reproduce, with errors up to 6 ms. The finger also took up to
2.8 ms longer to return to slow creep after a stop. Very brief spikes in the full
model can still be absent in the intermediate trace.

On MuJoCo 4.2.0 the sweep gave 0.79 mm/s signed velocity error, 0.020 N string
shear error and 0.72 ms mean onset error for the intermediate violin. Both versions found
all four onsets in the **held-out trials** within 1 ms. Mean velocity error there
was 0.91 mm/s on 4.0.1 and 0.71 mm/s on 4.2.0. On the intermediate violin the finger stayed loaded in every trial.

### Reading the slip report

- Each 0.2 ms sample uses the relative velocity at the contacting surfaces,
  including rotation. Positive signed velocity points toward the bridge.
  The normal load weights each contact. Speed averages the magnitudes, so
  opposite slips at different contacts cannot cancel.
- A sample counts as loaded above 0.1 N. Near-stick duration is the longest
  uninterrupted loaded interval at or below 1 mm/s in a moving leg.
- Sustained onset starts the first two consecutive loaded 1 ms windows whose
  mean directed velocities both reach 35% of commanded speed or 15 mm/s,
  whichever is higher. The report also gives mean signed shear over those 2 ms.
  Missing onsets can mean short jumps or loss of contact during sliding.
- After a detected onset, settling starts when speed stays at or below 12 mm/s
  under load through the end of the hold for at least 2 ms. Times are measured
  from launch or stop to the start of the qualifying interval. These thresholds
  describe the traces. They cannot identify exact static friction limits.
  Creep averages loaded speed over the final 40 ms, even if onset was missed.
- From launch through the last hold, the velocity error averages absolute
  differences on jointly loaded samples. The shear error is the root mean
  square difference over all samples, including contact losses. The summary
  averages each metric equally across trials or matched legs. Missing events
  stay `null` and the matched counts show the denominators.

## Real-time test

On an Intel Core Ultra 9 285K running Windows, the intermediate violin averaged
**6.31–9.15 ms of work per 10 ms of sound** at normal priority. Many blocks
finished late. Windows reported nearly 100% CPU use during spot checks, even
with the other benchmark jobs stopped. Each row uses the 10-second `--paced`
command above with `--case roll` or `--case slide`, run separately. The benchmark
includes 400 ms of setup motion for 1,040 blocks per pass.

| MuJoCo / Python | Gesture | Mean work | 99th percentile work | Mean paced finish | Worst paced finish | Late finishes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4.0.1 / 3.12 | Roll | 6.31 ms | 10.77 ms | 9.08 ms | 20.63 ms | 295 / 1,040 |
| 4.0.1 / 3.12 | Slide | 8.12 ms | 16.92 ms | 19.47 ms | 73.70 ms | 838 / 1,040 |
| 4.2.0 / 3.13 | Roll | 9.11 ms | 28.13 ms | 151.31 ms | 326.80 ms | 1,028 / 1,040 |
| 4.2.0 / 3.13 | Slide | 9.15 ms | 32.28 ms | 48.38 ms | 125.52 ms | 1,014 / 1,040 |

The first pass times consecutive blocks of control, MuJoCo, sensing and 48 kHz audio
generation. The second starts a fresh trial on a fixed schedule and measures finish
time from each scheduled release, including wake-up delay and backlog. No steps are
dropped. Both passes exclude compilation, stream construction, pitch analysis, file I/O
and audio hardware. The full violin missed all 240 work budgets in the two-second roll
while other reference trials were running.

With just the benchmark process at Windows Above Normal priority, mean work was
6.08–8.05 ms. Late finishes in the same row order were 379, 319, 121 and 243
per 1,040. The worst finish was 40.91 ms. The benchmark leaves process priority
unchanged by default.

The pad settings do not change the computing cost in a consistent way. Across roll and slide, the
simulation thread used 5.92 ms of CPU time per block with `violin_string_pad` and 6.25 ms with
the full violin's pad settings on 4.0.1. On 4.2.0 it used 5.53 and 5.27 ms.

These runs show enough average throughput for one fixed violin with a compliant
fingertip and prescribed audio bow. **A 10 ms deadline was unreliable under load.**
The 5 kHz diagnostic slip sweep uses more frequent sensing and runs separately
without sound.
Test your own scene with any added hands or physical bow. See the separate
[orchestra timings](performance.md) for simultaneous instruments.

## How the intermediate strings are built

Merging adjacent intervals reduces each string from 28 spans to 12.
The retained nodes are 0, 1, 4, 6, 8, 9, 10, 12, 14, 19, 24, 25 and 28.
Two stations bracket the usual bow contact. A coarser grid there let the hair pass through
the thin E string. The anchors, board, total mass, tension, bending law and axial rigidity
come from the full model.

Added joint inertia slows the fast modes. With adjacent span lengths `a` and `b`, the
straight-string stiffness estimate is `k = (1/a + 1/b) S`. Use tension for transverse
motion and axial rigidity for longitudinal motion. The armature is
`max(0, factor × dt² × k − node mass)`. The factor is 2 for transverse motion at the two
bow stations and 1 elsewhere. Span damping is `0.25 × dt × S / span length`, in addition
to the full model's flex edge damping. Flex contact uses a 0.5 ms time constant and impedance
0.994. Increasing it to 0.996 halved the G string's sampled contact time under the
sliding rigid tip at quarter length. We chose the grid, inertia and contact parameters using the roll,
sliding probes and bow tests. They change transients and make the mechanical modes
unsuitable for synthesizing pitch.

## Finger motion and sound

The [vibrato rig](vibrato.md#what-moves) holds the violin fixed and rolls a compliant fingertip on
the A string. Only the motion of its support is prescribed. `slide` removes rotation and
`offset` moves the centre 2 mm toward the bridge. Each trial begins with 400 ms of setup
motion followed by two seconds of scoring. The full and intermediate violins use the same
0.2 ms support and spring updates. Training uses its native 1 ms step and update.
`training_matched` steps and updates at 0.2 ms, keeping the training springs, contacts
and implicitfast integrator. This control matches the clocks only.

At 1 kHz the rig reads force and position and streams the same continuous bow stroke
through the [audio solver](audio.md#bowed-strings). The flexible strings use the
stretch-corrected sound stop. Training uses the measured contact location directly.
Only the central pad touches the string. The flanks touch the board. The training
joint limit supplies no mesh reaction and the string cannot stretch, so the report omits
total board force and bridge tension for training.

The table uses MuJoCo 4.0.1. String shear is tangential force along the string. Tip force
includes all fingertip contacts projected toward the bridge. Each force column gives twice
the fitted amplitude at 5.2 Hz. Errors are root mean square differences of the **signed**
1 kHz samples from full, including lost contacts, without shifting the traces. Slip is mean
absolute axial surface speed during contact. Width and rate come from the waveform. Rows marked
"full pad" use the intermediate violin with the full violin's pad settings.

| Gesture and model | String (N) | Tip (N) | String / tip error (N) | Slip (mm/s) | Contact | Width (cents) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Roll, full | 0.917 | 1.943 | — | 1.42 | 100% | 41.47 |
| Roll, intermediate, full pad | 0.912 | 1.947 | 0.019 / 0.014 | 0.45 | 100% | 41.00 |
| Roll, intermediate | 0.930 | 1.961 | 0.027 / 0.010 | 1.34 | 100% | 41.36 |
| Roll, training | 0.965 | 1.955 | 0.083 / 0.116 | 13.79 | 100% | 41.81 |
| Roll, matched training | 0.962 | 1.939 | 0.036 / 0.009 | 0.51 | 100% | — |
| Offset, full | 0.977 | 1.935 | — | 1.30 | 100% | 41.70 |
| Offset, intermediate, full pad | 0.962 | 1.941 | 0.050 / 0.043 | 0.41 | 100% | 42.90 |
| Offset, intermediate | 0.996 | 1.957 | 0.027 / 0.013 | 1.36 | 100% | 41.98 |
| Slide, full | 4.602 | 6.143 | — | 9.64 | 100% | 10.98 |
| Slide, intermediate, full pad | 4.634 | 5.918 | 0.237 / 0.377 | 0.95 | 99.9% | 6.61 |
| Slide, intermediate | 4.607 | 5.942 | 0.026 / 0.268 | 9.73 | 100% | 11.13 |
| Slide, training | 0.327 | 0.354 | 1.648 / 2.184 | 124.87 | 87.8% | — |
| Slide, matched training | 4.576 | 5.879 | 0.177 / 0.334 | 7.71 | 99.65% | 7.01 |

Both flexible models produced 5.2 Hz within 0.01 Hz for all three gestures. A missing
width means the pitch track did not give a reliable modulation estimate. Matched training
had accepted pitches throughout the roll but no consistent modulation. Native training
lost about 2.5% of its pitch estimates during sliding. The JSON retains these failures as
`null` alongside the voiced fraction. Matching clocks improved several training scores
even though longitudinal displacement stayed zero.

In the roll the intermediate board carried 2.18 N on average against 2.19 N in full.
Median peak-to-peak board shear was 1.81 N in both and downward swing was 0.431
versus 0.446 N.

Compared with the full violin's pad settings, `violin_string_pad` lowers the string shear error in
sliding from 0.237 to 0.026 N and raises it in rolling from 0.019 to 0.027 N. It also raises the
axial travel at quarter length from 5.29 to 7.79 µm peak to peak, against 4.46 µm in full.
With **MuJoCo 4.2.0**, which merges vertex contacts differently, that travel rises from 8.91 to
10.37 µm against 5.03 µm in full. Rolling shear still agrees within 2%, but the roll width is
39.36 cents instead of 40.72, against 40.96 cents in full.
Use one MuJoCo version for both sides of a comparison.

## Independent contact checks

[Four rigid tips](../benchmarks/violin_probe.py) run together with gravity off. At 1 ms
intervals each receives the same normal command and axial spring target in every model.
Press at 0.2 N for 45 ms and 0.4 N for 30 ms. Fork the state for opposite 50 µm pulls
with a 1000 N/m spring for 25 ms. Then advance the target at 50 mm/s for 25 ms and lift
at 0.2 N for 25 ms. Average the last ten samples of each stage. The ratio of opposite
changes in material position and measured reaction estimates **finite-duration** compliance.
The off-node probe tracks a fixed point by interpolating the undeformed span.

| Axial motion per unit reaction (µm/N), G through E | G | D | A | E |
| --- | ---: | ---: | ---: | ---: |
| Quarter length, full | 28.11 | 29.02 | 24.88 | 8.73 |
| Quarter length, intermediate | 30.03 | 31.05 | 26.76 | 9.66 |
| Three sixteenths, full | 21.57 | 22.32 | 19.11 | 6.71 |
| Three sixteenths, intermediate | 22.28 | 23.04 | 19.83 | 7.11 |

Training gave zero axial motion at both positions despite similar 48–50 mN pull reactions.
The intermediate downward compliance was within 0.3% at quarter length and about 4.5% low
between nodes. The sliding tip stayed in contact for 80–100% of the sampled windows
against 95–100% in full. On the E string at quarter length the sliding reaction reached
157 mN against 110 mN in full, a 43% overestimate. Residual displacement after lifting
had a root mean square of 41–49 µm, compared with 5–30 µm in the full model. The added inertia matters even when static stiffness agrees.

The separate physical bow test uses `benchmarks.training_strings.play("violin", i, n,
training=False, intermediate=True)` for each string at two and seven semitones. Both
MuJoCo versions held the string on the board throughout the scored interval. The mean hair
force was 0.91–0.98 N, but contact lasted only 57.9–68.6% of the interval, compared with
[94–99% in full](training_strings.md#agreement-with-the-full-strings). A 2.5× press,
a 5 mm drop and their combination kept the hair above the strings. The combined test
peaked at 12.7 N on the E string. Hard strokes can touch neighbors. This bow is
separate from the prescribed audio bow in the gesture runs.
