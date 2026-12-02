# Verification

A retouch is done when it survives three viewing scales and every invariant
holds. "It looks fine at 100 percent" is not verification; neither is a file
that opens. A reshape adds a geometry audit that the measured gate cannot do.

## Three scales

### Fit view

The size the audience sees.

- Does the face read as one person in one light?
- Is the overall colour believable?
- Does the subject separate from the background?
- Is the crop intentional?
- Is any retouch visible as a patch, a halo or a plastic area?
- For a reshape: does the silhouette look like the same body; are background
  lines, text and patterns still straight?

### Normal view

Roughly 50 percent, or the delivery size.

- Identity: would the person recognise themselves?
- Skin: pores and fine lines still present?
- Face, neck and hands in the same light and undertone?
- Light direction still coherent?
- Eyes, lips and teeth believable?

### 100 percent

- Pores and fine hair present.
- No repeated clone texture.
- No halo at jaw, nose, eyes, lips or hairline.
- No mask seam.
- No jagged hair or chewed edges.
- No warped geometry, stretched background or melted anatomy.
- No banding in smooth skin or background.
- For a reshape: hands, fingers, jewellery, text and clothing patterns intact.

Toggle the retouch layers against the original at the same zoom. Then step away
for 30 minutes and look again at fit view.

## Geometry audit

Run this before the skin checks when the image was reshaped. The measured gate
does not see internal warps; `scripts/geometry.py` is the executable landmark
audit, and the manual background and prop checks remain mandatory.

### Landmarks

Measure in pixels on the same crop, before and after:

| Landmark | What to measure | Budget |
| --- | --- | --- |
| Face width | cheekbone to cheekbone, each side separately | 1 to 2 percent of face width per side |
| Jaw width | jaw corner to jaw corner, each side | soft tissue only; keep the jaw angle |
| Nose width | nostril outer edge to outer edge, each side | 1 to 2 percent of nose width per side |
| Interocular distance | pupil centre to pupil centre | 0 |
| Eye width | inner to outer canthus; iris diameter | 0 |
| Nose length | nasion to bridge tip | 0 |
| Chin height | lower lip to chin bottom | 0 |
| Limb length | shoulder to wrist; hip to ankle | 0 |
| Hand / finger width | palm width; middle-finger length | 0 |
| Waist width | left silhouette to right at the natural waist, each side | 1 to 3 percent of frame width per side |
| Arm width | outer to inner at mid-upper-arm, each side | 1 to 3 percent of frame width per side |
| Shoulder width | shoulder point to shoulder point | keep the slope |
| Leg width | outer to inner at mid-thigh, each side | 1 to 3 percent of frame width per side |

Measure each side separately. A move is `abs(edited - original)` for that side;
compare it to the per-side budget, never the total width. If a protected
landmark moved at all, revert. A cumulative drift across several small passes is
still a violation.

For an executable audit, put the measurements in JSON and run:

```sh
python3 scripts/geometry.py audit landmarks.json
```

The file needs `frame_width`, `face_width`, `nose_width`, and a `landmarks`
object. Each landmark has `original`, `edited` and a `budget` of
`face_per_side`, `body_per_side`, `nose_per_side` or `zero`. The script exits
non-zero on any violation; the manual background and prop checks still apply.

### Background and props

- Straight lines: door frames, windows, walls, horizon, floor, table edges.
- Text and logos: letters should not stretch, lean or change weight.
- Patterns: stripes, checks, prints, knit, seams.
- Jewellery and straps: circles stay circular; clasps do not melt.
- Hands and fingers: count them; check the wrist and the gaps.
- Hair: hairline and flyaways should not smear into the background.
- Ground contact: feet and shadow still meet the floor.

### Human checks

- Fit view: does the silhouette look like the same person?
- Flip horizontally: asymmetric warps become obvious.
- Squint: the silhouette should not read as a different body.
- 30-minute break, then fit view again.
- Toggle the warp layer against the original at the same zoom.

The full reshape protocol is in [reshape.md](reshape.md).

## Identity checklist

Mark each item pass or fail. Any fail means the edit changed the person, not the
photograph.

1. Face shape and width-to-height ratio.
2. Eye size, spacing and shape.
3. Nose bridge height, length, width and tip.
4. Lip shape and volume.
5. Jaw and chin shape, including chin height.
6. Age cues: folds, texture, hollows.
7. Asymmetry and expression.
8. Moles, scars, freckles, birthmarks and other named marks.
9. Hairstyle, hairline and hair volume.
10. Body proportions, pose and silhouette.

Items 1 to 8 are non-negotiable in a retouch. In a reshape, soft-tissue contours
in items 1 and 5 may change within the budget; eye size and spacing, nose
length, chin height and limb length may not. Items 9 and 10 may change only if
the user asked for grooming, posture or body work, and then the result is a
separate reshape job with its own brief and audit.

## Measured gate

The gate is a second opinion, not a replacement for looking.

```sh
python3 scripts/measure.py analyze EDITED --region X,Y,W,H
python3 scripts/measure.py compare ORIGINAL EDITED --region X,Y,W,H
python3 scripts/measure.py compare ORIGINAL EDITED --orig-crop X,Y,W,H
```

Use a skin patch for `--region` when the question is skin-specific: a cheek or
the forehead, avoiding eyes, lips, nostrils and hair. Use the whole frame for a
global grade or a final sanity check. The same region is applied to both images.
The region must be at least 8x8 pixels; a smaller patch has no measurable
high-frequency signal. With `--orig-crop`, `--region` is relative to the cropped
original.

What it checks:

| Metric | Meaning | Default |
| --- | --- | --- |
| Texture ratio | edited texture energy divided by original | fail below 0.75 |
| Texture correlation | high-frequency structure preserved | fail below 0.50; `n/a` when both patches have zero high-frequency variance |
| Highlight clipping | increase in luminance at or above 250 | fail above 0.5 percent |
| Shadow clipping | increase in luminance at or below 5 | fail above 1 percent |
| Channel clipping | worst channel at or above 250 / at or below 5 | fail above 1 percent hi / 1 percent lo |
| Hue shift | circular mean hue of saturated pixels | fail above 20 degrees |
| Local texture | share of textured 64 px tiles whose texture fell below 0.5 | fail above 5 percent |
| Blotch increase | low-frequency blotchiness got worse | fail above 15 percent |
| Blotch reduction | low-frequency tone flattened | fail above 65 percent |
| Luminance shift | median luminance change | fail above 0.12 |
| Edit evidence | the file actually changed | fail when nothing is measurable |
| Size match | compared pair has equal dimensions | fail on a crop or resize; use `--orig-crop` for a final crop |

The gate prints the numbers and the reasons. A fail is a prompt to look and fix,
not a score. A pass does not excuse a bad crop, a wrong expression, a warped
background or an identity change that the metrics cannot see.

Useful flags:

```sh
--texture-floor 0.80          # stricter, for natural/headshot work
--texture-floor 0.65          # looser, for a soft beauty style
--max-luma-shift 0.08         # stricter, for a matched set
--orig-crop X,Y,W,H           # align a final crop of the original with the edited crop
--allow-no-evidence           # only for sharpening; for a crop, use --orig-crop
```

The `--allow-no-evidence` flag exists so a sharpening-only step can be checked
for invariants without pretending it retouched anything. For a final crop, pass
`--orig-crop` so both sides have the same dimensions; the flag then only covers
the absence of a tone edit. Do not use it to pass an edit that did nothing.

A whole-frame pass is a sanity check, not a skin certificate. A small local blur
can be diluted by the rest of the frame; use a skin `--region` when the question
is skin-specific. The local-tile check catches gross loss but not a tiny patch.

Byte-identical copies, JPEG re-encodes and metadata-only changes fail with "no
measurable edit". That is intentional: a file that did not change is not a
retouch.

## Reject criteria

Reject or redo the edit when any of these is true:

- Skin looks plastic at normal view, or the texture ratio is below the floor.
- A halo, seam or repeated clone pattern is visible at 100 percent.
- The face is flat or dirty because dodge and burn overcorrected.
- Face and neck no longer belong to the same person.
- Highlights or shadows are worse than the original.
- The person would not recognise themselves.
- A stable mark was removed without being asked.
- The result only works at 100 percent and falls apart at fit view.
- A background line, text, logo, pattern or jewellery is warped.
- Hands, fingers or wrists are melted.
- The silhouette is over-slimmed beyond the budget, or the jaw/nose lost its
  landmark shape.
- The reshape was not requested, consented to, or audited.

## Report template

Deliver the image first, then a short report:

```
Changed: temporary blemishes on the left cheek and forehead; evened the
cheek tone; lifted the under-eye transition; shaped light from the left;
small sclera and iris lift; unified the neck; no crop.
Reshape: jaw reduced by up to 2 percent of face width per side; left waist
by up to 2 percent of frame width per side; chin height, eye size, nose length,
limb length and hands unchanged; background lines checked.

Preserved: mole on the left jaw, laugh lines, pores, face landmarks,
expression, hairline, clothing.

Not done: the blown highlight on the forehead cannot be recovered; the
background sign was left because cropping would cut the shoulder.

Measured: texture ratio 0.96, structure 0.98, clipping +0.0%, luminance
shift 0.01. Gate pass. Geometry audit (geometry.py) pass.
```

If the gate fails and the user still wants the image, say which invariant failed
and why. Do not hide it behind "finished".

## Limits

- The gate cannot see identity, expression, silhouette or taste. The identity
  checklist and the geometry audit are manual.
- The gate has no face detector. It compares the region you give it; a region
  over hair or background measures the wrong thing.
- The gate is blind to internal geometry. A warped background and a melted hand
  can pass the texture and clipping checks. Run `scripts/geometry.py` on the
  landmark JSON, then check the background and props; neither is optional.
- A generative redraw can pass the texture check and still be a different
  person. This skill does not use generative redraw for retouching; if another
  tool did, verify identity manually and label the result.
- Metrics are resolution-dependent. Compare before and after at the same size;
  for a final crop pass `--orig-crop`, and verify before a delivery resize. Do
  not compare a full-size original with a downscaled export.
- A pass is a floor, not a certificate.
