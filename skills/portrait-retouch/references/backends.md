# Backends

The skill is editor-agnostic. This file is an optional lookup for operators who
want exact menus. Read it only after choosing an editor; the pipeline and the
gate do not depend on any entry here.

Menu names change between versions. The notes below are a map, not a promise.
When a name differs, find the operation by its contract in
[operations.md](operations.md).

## Capability matrix

| Primitive | GIMP 3.x | Photoshop | Affinity Photo | PhotoCraft |
| --- | --- | --- | --- | --- |
| Layers and groups | yes | yes | yes | yes |
| Layer masks | yes | yes | yes | yes |
| Gaussian blur | yes | yes | yes | yes |
| Subtract with offset | no Apply Image; Grain Extract | Apply Image | check version | check blend modes |
| High-pass filter | yes (Filters > Enhance) | yes | yes | check version |
| Linear light | yes | yes | yes | yes (Photoshop modes) |
| Grain extract / merge | yes | no | no | check version |
| Soft light | yes | yes | yes | yes |
| Curves | yes | yes | yes | yes |
| Hue/saturation ranges | yes | yes | yes | yes |
| Heal | yes | yes | yes | yes |
| Clone | yes | yes | yes | yes |
| Dodge / burn | yes | yes | yes | yes |
| Warp / liquify | Warp, Cage | Liquify | Liquify Persona, Mesh Warp | check version; not listed in 0.x |
| Freeze / protect | via duplicate + mask or selection | Freeze Mask | Freeze Tool | check version |
| Reconstruct | erase/smooth warp mode, undo | Reconstruct | Reconstruct | check version |
| 16-bit | yes | yes | yes | yes |
| Headless or scripted | gimp-console, MCP | actions, scripting | limited | CLI, MCP |

## GIMP 3.x

Verified on GIMP 3.2.8. Layer mode identifiers include `GRAIN_EXTRACT`,
`GRAIN_MERGE`, `SOFTLIGHT`, `DODGE` and `BURN`; the PDB exposes `gimp-heal`,
`gimp-clone` and `gimp-image-convert-precision`.

### Encoding

`Image > Encoding` to 16-bit integer or float before retouching. GIMP 3.2.8
calls this submenu Encoding, not Precision. 8-bit is enough for a web JPEG but
clips speculars during frequency separation.

### Frequency separation

1. `Image > Duplicate`; work on the copy.
2. Duplicate the background layer; name it `LOW`.
3. Blur `LOW` with `Filters > Blur > Gaussian Blur`, radius from
   [operations.md](operations.md).
4. With `LOW` above the original, set its mode to `Grain Extract`. The visible
   result is now the high-frequency image.
5. `Layer > New from Visible`; name it `HIGH`.
6. Set `HIGH` to `Grain Merge`; set `LOW` back to `Normal`.
7. Toggle `HIGH`: hidden shows the blurred low layer, visible reconstructs the
   original. If it does not reconstruct, stop.

Edit `LOW` for tone and colour, `HIGH` for texture defects. Mask the group to
skin.

### Dodge and burn

- Grey layer: new layer, fill with 50 percent grey, mode `Soft Light`, paint
  white or black at 3 to 10 percent opacity.
- Curves: two `Colors > Curves` layers, one up and one down, with inverted
  masks; paint white on the masks.

### Cleanup and features

- Heal: `Tools > Paint Tools > Heal` (`H`); `Ctrl`-click the source; enable
  `Sample Merged`; keep `Hard edge` off for skin.
- Clone: `C`; `Ctrl`-click the source; `Sample Merged`.
- Curves: `Colors > Curves`; per-channel, linear or perceptual.
- Colour balance: `Colors > Color Balance`; shadows, midtones, highlights;
  `Preserve luminosity`.
- Hue/saturation: `Colors > Hue-Saturation`; six ranges; `Overlap` controls the
  transition between them.

### Reshape

- Warp Transform: `Tools > Transform Tools > Warp Transform` (`W`). Modes:
  move pixels, grow, shrink, swirl, erase warping, smooth warping. Options:
  size, hardness, strength, spacing, interpolation, abyss policy.
- Cage Transform: `Tools > Transform Tools > Cage Transform` (`Shift`+`G`).
  Place anchors around the area, then drag the anchors; `Enter` confirms.
- GIMP has no face-aware liquify and no freeze mask on the warp tool. Protect
  areas by warping a duplicate layer and masking the result, or by using a
  feathered selection that excludes hands, text and background lines. The
  erase-warping and smooth-warping modes are the closest equivalents to
  reconstruct.
- Use a large brush, low strength and short strokes. Check at fit view; GIMP's
  warp is destructive on the active layer, so keep the duplicate.

### Headless and MCP

`gimp-console` with the Python-Fu batch interpreter can open, convert precision,
run PDB procedures and export. The GIMP MCP plugin exposes the same operations
over a socket and returns snapshots for verification. PDB signatures:

```
gimp-heal(drawable, src-drawable, src-x, src-y, strokes)
gimp-clone(drawable, src-drawable, clone-type, src-x, src-y, strokes)
gimp-image-convert-precision(image, precision)
```

Check argument order against your build before scripting. A failed heal is
usually a source coordinate outside the source drawable. GIMP's warp tool is not
a simple PDB call; for scripted reshaping use GEGL `gegl:warp` or the MCP
`warp_region` tool, and verify the result by snapshot.

## Photoshop

Verify menu names on your version.

### Frequency separation

1. Duplicate the background twice: `LOW` below, `HIGH` above.
2. Blur `LOW` with Gaussian Blur.
3. On `HIGH`: `Image > Apply Image`; Layer `LOW`; Blending `Subtract`; Scale
   `2`; Offset `128` for 8-bit, `32768` for 16-bit.
4. Set `HIGH` to `Linear Light`. At 8-bit the composite should match the
   original; at 16-bit the midpoint is 32768, not 128. If it does not match,
   stop and rebuild the split.

### Dodge and burn

- 50 percent grey layer, `Soft Light`, white/black brush at 3 to 10 percent
  flow.
- Or two Curves adjustment layers, one up and one down, with inverted masks.

### Cleanup and features

- Spot Healing Brush with `Sample All Layers`; Healing Brush; Clone Stamp.
- Layer masks, `Select and Mask`, feathering.
- `Camera Raw` filter for global tone; `Curves`, `Hue/Saturation`,
  `Color Balance`, `Selective Color` for the grade.
- `Image > Mode > 16 Bits/Channel` before retouching.
- Smart Objects and Smart Filters keep blurs and grades editable.

### Reshape

- `Filter > Liquify` (`Ctrl`+`Shift`+`X` on Windows, `Cmd`+`Shift`+`X` on Mac).
- Tools: Forward Warp (`W`), Pucker, Bloat, Push Left, Twirl, Reconstruct (`R`),
  Freeze Mask (`F`), Thaw Mask.
- Face-Aware Liquify exposes sliders for eyes, nose, mouth and face shape. Keep
  face-shape sliders near zero, and do not use eye sliders for a retouch.
- Set brush size larger than the area, pressure about 30 to 50, density about
  50. Turn on `Show Mesh` and `Show Backdrop` for checking.
- Convert the layer to a Smart Object first, so Liquify stays re-editable.
  `Save Mesh` stores the deformation.
- Freeze the face before body work, and freeze hands, jewellery, text and
  background lines.

### Output

`Convert to Profile` to sRGB for web; `Export As` JPEG or PNG. Sharpen after
resize with a masked High Pass or Unsharp Mask.

## Affinity Photo

- RAW: develop in the Develop persona or a RAW editor, then retouch.
- Frequency separation: `Filters > Frequency Separation` (check your version);
  set the radius, then edit the low and high layers. If the version lacks the
  filter, build it with two layers and blend modes.
- Dodge and burn: 50 percent grey `Soft Light`, or Curves layers with masks.
- 16-bit: `Document > Colour Format`.
- Live filters keep blurs and grades editable; check which filters are live in
  your version.

### Reshape

- Liquify Persona. Tools: Push Forward, Push Left, Twirl, Pinch, Punch,
  Turbulence, Mesh Clone, Reconstruct, Freeze, Thaw.
- Mesh Warp tool for a grid-based deformation.
- Brush settings are in the Brushes panel. Use a large brush and low strength.
- Freeze the face before body work, and freeze hands, jewellery, text and
  background lines. Reconstruct softens a warp.

## PhotoCraft

PhotoCraft is an open-source, early-alpha layered editor. It has Spot Healing,
Healing Brush, Clone Stamp, Dodge, Burn, adjustment layers (Curves, Levels,
Vibrance, Hue/Saturation and others), masks and PSD support. It can be driven
through `photocraft-cli` or its MCP server.

- Build the frequency split with layers, Gaussian blur and the available blend
  modes. Check whether your build has Subtract, Linear Light or a high-pass
  filter; if not, fall back to heal plus dodge and burn.
- The 0.x tool list has transforms and smart-object warps, but no dedicated
  Liquify is listed. Check whether your build has a mesh warp or a usable warp
  command.
  If not, do not reshape in PhotoCraft. Export to an editor with a warp tool only
  with the user's approval, and keep the layered master.
- Early alpha means verify the result by exporting and reopening it. Do not
  assume a command did what its name says.
- The measurement gate runs on the exported file, independent of PhotoCraft.

## Generic editor

If the editor is not listed:

1. Find the operations in [operations.md](operations.md) by contract.
2. Test frequency separation on a copy: the recombined image must match the
   original. If it does not, do not use the split.
3. If there is no mask, use a feathered selection on a duplicate and accept that
   the edit is destructive.
4. If there is no curves, use levels for tone and hue/saturation plus colour
   balance for colour.
5. If there is no 16-bit, reduce the separation radius and exclude specular
   highlights.
6. If there is no heal, clone with a soft brush and vary the source.
7. If there is no warp, liquify, mesh or cage tool, do not reshape. A crop, a
   perspective transform or a puppet tool that cannot freeze the background is
   not a substitute.

## Scripted pipelines

The gate is backend-neutral: it reads the exported image. A scripted pipeline
can drive GIMP, PhotoCraft or another editor, but the same rules apply:

- export at the same size as the original for comparison;
- keep the original untouched;
- run the geometry audit for a reshape, then the measured gate;
- keep the layered master, not only the export.
