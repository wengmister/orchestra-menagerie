# Changelog – Double bass

All notable changes to this model are documented in this file.

## [2026-12-31]
- Draw the body with arched plates, open sound holes, recessed sides and rounded edges. The contact shapes and masses are the same. The visual geoms `soundhole*` are gone.

## [2026-12-30]
- Make the outline of the body, the scroll, the pegs and the tailpiece solid. They have the names `scroll`, `peg0` to `peg3` and `tailpiece`. Geoms `body0` to `body8` replace `upper`, `waist` and `lower`.
- Name the sound holes and string ends (`soundhole*`, `nut_end*`, `tail_end*`). They have no contact.
- Add longitudinal motion to all four strings. The full model now uses 324 string coordinates and 5 µs steps.
- Add a 1 ms training variant and a 200 µs intermediate variant to the generator.

## [2026-12-29]
- Initial release.
