# Changelog

All notable changes to the `anime-into-photo` skill.
Format: Keep a Changelog; versioning: SemVer. Versions are tagged `anime-into-photo/vX.Y.Z`.

## 0.1.0 - 2026-12-02

First public release. A seven-pass pipeline for compositing a 2D anime
character into a photographed scene: read the scene, prepare the character,
place and ground it, match colour and light, bridge the silhouette, unify
texture, and verify with recorded measurements.

- Painted-light pre-flight: key the character on its already-lit side; on a
  diffuse plate, keep the grade soft and add no opposite key.
- Ground pass: separate contact, ambient and cast shadows; cast only when the
  plate has a directional key.
- Colour pass: constrain the Luminosity correction with a local-contrast stop,
  a black floor, and a white ceiling.
- Edge pass: handle background fringes and the art's own pale outline.
- Texture pass: distortion, bidirectional defocus, grain, and one final camera
  pass over the flattened frame.
- Verify pass: recorded checks for black floor, white ceiling, local contrast,
  contact attachment, outline, grain and scale.
- Optional GIMP MCP lane for parts of passes 3 to 6; it stops at export and
  cannot do masks, transforms, merge, or the final camera pass.
