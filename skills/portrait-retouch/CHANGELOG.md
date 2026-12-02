# Changelog

All notable changes to the `portrait-retouch` skill.
Format: Keep a Changelog; versioning: SemVer. Versions are tagged
`portrait-retouch/vX.Y.Z`.

## 0.1.0 - 2026-12-02

- Initial release. Editor-agnostic portrait retouching with an opt-in reshape
  mode: diagnose the readings, establish a stable base, reshape only what was
  named, clean temporary defects, separate tone from texture only where it
  helps, shape light with dodge and burn, unify skin colour, and verify at three
  scales.
- Defines operation contracts rather than menus, so the pipeline works in any
  layered raster editor with masks, blend modes, blur, curves, a heal or clone
  tool and, for reshape, a warp or liquify tool. Backend notes for GIMP 3.x,
  Photoshop, Affinity Photo and PhotoCraft are optional lookups, not
  dependencies.
- Retouch mode never changes geometry. Reshape mode is opt-in: explicit
  consent, a named area, a per-side 1 to 3 percent body / 1 to 2 percent face
  budget, a protect list and an executable geometry audit. Eyes, nose length,
  chin height, limb length, hands and fingers are out of bounds. Beyond-budget,
  identity, age and ethnicity changes are refused, not consent-gated.
- Adds `references/reshape.md`: face, nose and body protocols, tool mechanics,
  freeze and reconstruct, failure modes, the per-side landmark audit and the
  ethics of body reshaping.
- Adds `scripts/measure.py`, a Pillow/NumPy gate that compares an edit with the
  original on texture retention, high-frequency structure, channel and
  luminance clipping, hue, local tile texture, low-frequency flatness,
  luminance shift and whether any edit is measurable. It handles 16-bit and
  float masters, treats zero-variance structure as unmeasurable, and aligns a
  final crop with `--orig-crop`. The gate is blind to internal warps;
  `scripts/geometry.py` audits the landmark JSON and is mandatory for reshape.
- Adds skill-local tests with deterministic synthetic skin. The tests cover
  untouched files, JPEG re-encodes, over-smoothed skin, structure loss, shadow,
  channel and highlight clipping, luminance, blotch increase and flattening,
  hue swaps, local flat bands, region control, crop alignment, 16-bit input and
  the documented default thresholds.
- References cover principles, diagnosis, reshape, operations, colour,
  verification, the optional backend maps and a Chinese-English glossary.
- Corrects the frequency-separation recipes: unscaled high + Normal or scaled
  high + Linear Light, with the 16-bit midpoint; the grain recipe resets LOW to
  Normal. Corrects GIMP 3.2.8 High Pass and Encoding menus.
