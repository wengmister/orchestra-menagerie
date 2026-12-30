# Evidence

What the models are based on, what has been checked, and what is missing.

**No model has been compared with measurements of the instrument it represents.** Parameters come from
published dimensions, service manuals and papers, often from several instruments. The tests check that
the simulation follows those parameters. They do not show that a real instrument behaves the same way.

## Parameters

[`provenance.json`](../orchestra_menagerie/provenance.json) classifies every number in
[`catalog.json`](../orchestra_menagerie/catalog.json):

| Class | Meaning |
| --- | --- |
| published | Printed in the source, possibly for another make or model |
| derived | Calculated from published values, or read from a picture |
| reported | Informal, such as a forum post |
| assumed | An estimate, with a range or marked as unquantified |

The reasoning and links are in the documents on [bowed strings](bowed.md),
[string physics](string_physics.md), [trumpet and tuba](valves.md), [French horn](rotary.md),
[trombones](slides.md), [woodwinds](woodwinds.md), [keyboards and harp](keyboards.md) and
[percussion](percussion.md).

In December 2026 over 100 of the published values were compared again with their sources. All that
could be opened matched, except the cymbal mass, whose source had since added an example. Some sources
could not be opened, including the listings behind the trumpet mass, the paper behind the length of the
bow, and the paper behind the cymbal frequency.

## Checks

- Every model compiles, falls freely under gravity, has the catalog mass and contains no motors.
- Open strings are within 0.3 cents of their pitch, and pressed strings follow stiff-string theory.
- Valves, levers, slides, keys and pedals travel the stated distance, need the calculated force and
  return on their own.
- Harp strings, drumheads and bars vibrate at their stated frequencies.
- Each bow has its stated mass, balance point and swing weight, and reaches every string of its instrument.
- [The fast solver](mechanics.md) agrees with MuJoCo.

## Published measurements

These readings were not used to build the models. None comes from a matching instrument with a
documented method, so they show plausibility and gaps, not accuracy.

| Instrument | Quantity | Reading | Model | Difference |
| --- | --- | ---: | ---: | ---: |
| Trumpet, three Yamaha YTR-1335 | Mass | 1079, 1088, 1101 g | 1075 g | −0.4 to −2.4% |
| Trumpet, two other makes | Valve travel | 15, 17 mm | 16 mm | ±1 mm |
| Trumpet, modified Courtois | Force at half travel | 0.98 N | 1.00 N | +2% |
| Trumpet, Yamaha student model | Force at the bottom | 2.75 N | 1.57 N | **−43%** |
| Tuba, two owners | Mass | 10.2, 10.4 kg | 10.0 kg | −2 to −4% |
| French horn, Arnolds and Sons single | Force to start the lever | 2.0 N | 0.61 N | **−70%** |
| French horn, Arnolds and Sons single | Force at the bottom | 2.5 N | 0.93 N | **−63%** |
| French horn, Arnolds and Sons single | Lever travel | 12 mm | 9.5 mm | −2.5 mm |
| Trombone, Bach 42B | Mass without mouthpiece | 1809 g | 1857 g | +2.7% |

The swing weights of the viola, cello and bass bows are [estimates](bowed.md#viola-cello-and-double-bass).

If the force matters for your task, measure an instrument or randomize the stiffness. The horn levers
in particular are probably too light.

## Sound

Pitch follows the physical input closely. Measured from the output, strings, brass, keyboards, harp,
percussion and the plain fingerings of the woodwinds are within 10 cents of their targets under steady
playing, with one exception: a heavy bow on a short string can crack or go flat, as it does in reality.

Tone is less certain. In earlier studies the simulated notes were compared with recordings, using
spectrum, attack and decay limits fixed in advance. Individual notes passed, but **no instrument passed
across its range and dynamics**. The earlier calibration and validation studies are archived separately.
