# Changelog

All notable changes to the `anime-into-photo` skill.
Format: Keep a Changelog; versioning: SemVer. Versions are tagged `anime-into-photo/vX.Y.Z`.

## 0.2.3 - 2026-12-02

- Colour pass: add a painted-light and local-contrast pre-flight; constrain the
  Luminosity correction with a 10 percent stop; add the black floor and an
  overcast branch.
- Ground pass: separate contact, ambient and cast shadows; cast only when the
  plate has a directional key.
- Edge pass: add the art's own white outline as a third edge case.
- Verify: add a recorded measurement table; move the failure table above the passes.
- MCP lane: state that it stops at export; scope the verification claim.
- Start values: one table with directional and overcast columns.

## 0.2.2 - 2026-12-02

- Texture pass: define the final camera pass as one grade above the flattened
  frame, one black and white point, overcast plates without an invented sun, and
  vignette/grain last with clipping kept under 1 percent.

## 0.2.1 - 2026-12-02

- Colour pass: require the key light to sit on the character's painted lit side;
  a key opposite the art cancels its own shadows. Broad feathered light masks must
  keep a solid core, or they land at a fraction of the set opacity.

## 0.2.0 - 2026-12-02

- Add the character-first branch: choose a pose that touches the world before
  choosing or shooting the plate.
- Replace uniform mask shrink with the edge/core split; a dark fringe now gets the
  edge colour rebuilt instead of a `Color to Alpha` that cannot remove it.
- Ground pass: harvest a painted or source shadow first, derive shadow value from
  the local surface (about half), treat shadow blur as an independent match, and
  add bounce light and colour spill.
- Colour pass: measure the luminance ceiling with Threshold, correct with clipped
  Levels in Luminosity, allow low-opacity dodge/burn relighting, and match ambient
  colour with the plate clipped in Color mode.
- Edge pass: rebuild light wrap as a band straddling the silhouette; separate
  backlight scatter from atmospheric haze, which is near zero at portrait distance.
- Texture pass: ordered camera chain (distortion, bidirectional depth of field,
  chromatic aberration/vignette, plate-sampled grain, one final camera pass).
- Add foreground occluders above the character and bidirectional defocus.
- Rewrite the AI section around a manual comp plus an optional relight pass, and
  add the verified tutorial sources.

## 0.1.0 - 2026-12-02

- Initial skill: a seven-pass pipeline for compositing a 2D anime character into a
  photographed scene, ordered by the failure it prevents: scene reading, character
  preparation, placement, grounding, colour match, edge bridging, texture unify.
- Add the physics behind each step (shadow length and elevation, horizon as camera
  height, light wrap), starting values, and a symptom-to-cause failure table.
- Add a bilingual term glossary, exact GIMP 3.x operations, and the limits of the
  optional GIMP MCP lane.
