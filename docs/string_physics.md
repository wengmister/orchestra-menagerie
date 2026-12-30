# String physics

How the tension, bending and mesh of the bowed strings are derived, and how well the simulation follows the theory.

## Source

[Charlotte G. M. Desvages, *Physical Modelling of the Bowed String and Applications to Sound Synthesis*, PhD thesis, University of Edinburgh, 2018, pp. xxix–xxx](https://era.ed.ac.uk/server/api/core/bitstreams/339a88bd-99b0-4a6d-b0f4-3dff86a836b2/content#page=30) compiles estimates and measurements from Pickering, Percival and Guettler. The bass source is an unpublished report. [The data file](../orchestra_menagerie/strings.json) records the speaking length, linear density, radius and reference tension. These are representative courses from the literature. No commercial string set or individual instrument is claimed.

The source uses 320, 380, 690 and 1060 mm. The catalog uses [Pirastro's 325, 370, 690 and 1060 mm](https://www.pirastro.com/public_pirastro/pages/en/Vibrating-String-Length/). Retuning a given string to the same fundamental at a different length requires changing the tension. The model preserves linear density and radius and computes tension at the catalog length. Its frequency convention is equal temperament and A4 = 440 Hz.

## Equations and units

The model includes linear bending. It follows the pinned stiff-string equation in Desvages, §2.1, with both the displacement and bending moment zero at each end. The instrument body is rigid. Frequency, force and stiffness are separate observables.

- For speaking length L in metres, linear density μ in kg/m and open frequency f in Hz, total string mass is μL. The ideal tension-only estimate is T₀ = μ(2Lf)² in newtons.
- Young's modulus E is in pascals. For a circular core of radius r, flexural rigidity EI = Eπr⁴/4 in N·m². The [data file](../orchestra_menagerie/strings.json) uses the thesis moduli and its **assumption** that a wound core has half the overall radius. We model the violin E as plain and every other course as wound. Bass E = 200 GPa is an assumed steel value. The construction of these particular courses has not been measured. Changing a core fraction from 0.5 to 1 multiplies EI by 16.
- For a mode n, let q = nπ/L. Then (2πfₙ)² = (Tq² + EI q⁴)/μ. To tune the first mode, set T = T₀ − EI(π/L)². The correction is small but significant to the parameter definition.
- Under a small transverse point load at x, the tension-only stiffness is TL/[x(L−x)] in N/m. This follows by summing the transverse restoring forces from the two straight sections. See [Zollner, §1.5.1](https://www.gitec-forum-eng.de/wp-content/uploads/2020/08/poteg-1-5-1-deconvolution-dispersion.pdf#page=1). This limiting expression gives 4T/L at midspan and 2.78 times that at 10% of scale.
- With bending, solve EI y'''' − T y'' = P δ(x−a) with pinned ends. At the load point a, define λ = √(EI/T). The static compliance y(a)/P equals [a(L−a)/L − λ sinh(a/λ) sinh((L−a)/λ) / sinh(L/λ)] / T. [The implementation](../orchestra_menagerie/generator/strings.py) uses decaying exponentials to avoid overflow. Stiffness is the inverse compliance. The result is valid before board contact.
- Axial extension stiffness EA/L, rosin friction, frictional hysteresis and the change in tension at large deflections are outside this model. Solver impedance is a numerical parameter.

Derived values run from low to high. The numbers are continuum predictions. No physical force curve has been measured in this project.

| Instrument | Tension (N) | Flexural rigidity (µN·m²) | Midpoint stiffness (N/m) |
| --- | --- | --- | --- |
| Violin | 45.28, 58.66, 58.89, 75.28 | 7.67, 8.39, 7.75, 36.38 | 559, 724, 726, 931 |
| Viola | 45.63, 45.65, 59.50, 86.93 | 14.92, 4.95, 6.36, 4.19 | 495, 494, 644, 941 |
| Cello | 172.71, 112.66, 102.65, 153.01 | 295.49, 56.56, 46.00, 24.27 | 1005, 654, 596, 888 |
| Double bass | 310.47, 301.21, 291.64, 285.73 | 26851, 7996, 2344, 707 | 1193, 1148, 1106, 1081 |

## Discretization

For each of 28 spans with length h, the energy increment is T‖u₂−u₁‖²/(2h). Two unactuated fixed tendons implement the two transverse components with coefficient T/h. Each span contributes half its mass to each endpoint. 1D flex edges carry collision geometry. No numerical armature changes the string mass. The model is linearized around a taut reference. It does not transmit static longitudinal preload to a moving bridge.

For each interior point, two further fixed tendons penalize the difference in adjacent slopes, one per direction. With neighbouring lengths h₁, h₂ and slope difference Δ, the bending energy is EI‖Δ‖²/(h₁+h₂). A localized displacement checks the passive restoring work of both mechanisms for every course and axis. Endpoints have no slope constraint.

The nodal spacing limits off-node accuracy. For a load at fraction a between two nodes, the linear interpolant underestimates tension-only compliance by h·a(1−a)/T. This error grows relative to the correct value close to an anchor. Bending introduces a further challenge because a grid coarser than λ cannot resolve the neighborhood of a concentrated load. Numerical dispersion can outweigh the physical shift of high partials. A stopped note with a short residual length has fewer effective spans, so the open-string frequency test cannot certify high positions.

The mesh uses approximately equal increments of log(u/(1−u)) between 5% and 95%, where u = x/L. The mesh concentrates nodes near the ends. This bounds the estimated relative interpolation error for a tension-only point load in that region to 5.77%. Loads in the first or last 5% can still have much larger errors.

The 0.02 N·s/m difference damping, edge damping, solver impedance, friction and 6.25 µs integration step are numerical or engineering choices. They do not describe measured decay or rosin friction. Keep the Euler integrator: with `implicitfast` this damping detunes the violin E string by about a semitone.

Upper partials are flat because the mesh has only 28 spans. On the violin the fundamental is within
0.3 cents, the fifth harmonic is 43 cents flat and the tenth 144 cents flat. The [audio model](audio.md)
solves the strings separately and does not inherit this error.

## Checks

[The tests](../tests/test_strings.py) press every string with a 60 g ball at four positions and compare
the deflection with stiff-string theory. Across eight positions per string the largest error is 4.8%,
near the bridge of the cello, and 1.2% at midspan. They also release each string and measure its pitch.
Model and theory share their inputs, so agreement checks the implementation and not a real instrument.
