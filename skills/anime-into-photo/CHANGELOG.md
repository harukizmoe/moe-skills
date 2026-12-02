# Changelog

All notable changes to the `anime-into-photo` skill.
Format: Keep a Changelog; versioning: SemVer. Versions are tagged `anime-into-photo/vX.Y.Z`.

## 0.1.0 - 2026-12-02

- Initial skill: a seven-pass pipeline for compositing a 2D anime character into a
  photographed scene, ordered by the failure it prevents: scene reading, character
  preparation, placement, grounding, colour match, edge bridging, texture unify.
- Add the physics behind each step (shadow length and elevation, horizon as camera
  height, light wrap), starting values, and a symptom-to-cause failure table.
- Add a bilingual term glossary, exact GIMP 3.x operations, and the limits of the
  optional GIMP MCP lane.
