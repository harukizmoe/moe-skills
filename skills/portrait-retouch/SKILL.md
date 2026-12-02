---
name: portrait-retouch
description: "Retouch a portrait, and when explicitly asked, subtly reshape it: diagnose light, exposure, colour, skin and silhouette; heal temporary defects; separate tone from texture; shape light; slim face, nose or body within an identity-preserving per-side budget; grade for skin continuity; verify at three scales with a measured gate and an executable geometry audit. Use for 人像修图, 精修, 磨皮, 去痘, 瘦脸, 瘦鼻, 瘦体, 形体修图, 液化, portrait retouch, skin retouch, headshot cleanup, body shaping, liquify, or when a retouch looks plastic, blotchy, dirty or over-edited. Editor-agnostic: it names operations, not menus, and works with any layered raster editor that has masks, blend modes, blur, curves, a heal or clone tool and a warp or liquify tool."
license: MIT
compatibility: "Any layered raster editor with masks, blend modes, Gaussian blur, curves and a heal or clone tool. Reshaping additionally needs a warp, liquify, mesh or cage tool. Optional backend notes for GIMP 3.x, Photoshop, Affinity Photo and PhotoCraft. The measurement gate and geometry audit need Python 3.9+, Pillow and NumPy."
metadata:
  version: 0.1.0
  owner: harukizmoe
  source: https://github.com/harukizmoe/moe-skills
---

# Retouch a portrait

The job is not to smooth skin. It is to remove what should not be there,
redistribute light, and unify colour. Identity, bone structure and skin texture
are invariants, not settings. Reshaping is a separate, opt-in operation with its
own budget and audit.

## This skill is editor-agnostic

It names operations, not menus: duplicate, blur, subtract with offset, blend,
mask, curve, heal, clone, dodge, burn, warp, freeze, reconstruct. Before
starting, probe the editor for the primitives in
[the operations reference](references/operations.md). If one is missing, use the
documented substitute or say what cannot be done. Never claim a missing
operation ran.

[Backend notes](references/backends.md) map the primitives to GIMP 3.x,
Photoshop, Affinity Photo and PhotoCraft. They are optional. The pipeline,
numbers and checks below do not depend on any of them.

## Two modes

**Retouch** is the default. It changes light, colour and temporary texture. It
does not change geometry.

**Reshape** is opt-in. It changes soft-tissue contours and silhouette: jaw,
cheek, nose width, waist, arms, back, posture. It requires an explicit request,
a written brief, a small budget, and a geometry audit. It never changes the
landmarks that make the person recognisable.

A vague request such as "make me look better" is not a reshape request. Ask what
specifically bothers the person, or default to retouch. A request to slim a
named area is a reshape request; confirm the target and the limit before
touching pixels.

## What may change, what may not

| Axis | May change | Must not change |
| --- | --- | --- |
| Identity | nothing | face landmarks and proportions, landmark distances, age cues, asymmetry, expression, pose |
| Soft tissue | in reshape mode: jaw, cheek, nose width, waist, arms, back, posture, within budget | eye size or spacing, nose length, chin height, limb length, hands and fingers |
| Skin texture | temporary blemishes may go | pores, fine lines, freckles, moles, scars, normal colour variation |
| Light | redistribute existing light | invent a second key, flatten bone structure, blow highlights |
| Colour | correct casts, unify zones | bleach complexion, force every face to one target, break face-neck-hands |
| Background | crop, local tone, remove temporary clutter | bend straight lines, text, logos, jewellery, clothing patterns |
| Geometry | only in reshape mode, with consent and audit | implicit slimming, identity change, unrealistic proportions |

## Three layers of information

Every retouch decision follows from one model. A photograph carries three
separable kinds of information:

1. **Low-frequency tone and colour**: blotches, redness, under-eye tone, broad
   shadows, skin zones.
2. **High-frequency texture**: pores, fine hair, fabric weave, edges.
3. **Global light and colour**: exposure, white balance, contrast, grade.

Geometry is a fourth axis, not a layer. It moves edges and landmarks, so it is
handled before the retouch passes and audited separately. The techniques are not
interchangeable. Healing replaces local pixels. Frequency separation edits the
low layer while leaving the high layer alone. Dodge and burn changes only
luminance, so texture cannot be destroyed. Warping moves geometry, so it can
destroy identity and background integrity. Choose the technique that matches the
axis you need to change.

## Read before touching

Do not open a brush until the readings are written down. The full method is in
[the diagnosis reference](references/diagnosis.md).

1. **Light direction**: which side is keyed; where the catchlight and cast
   shadows sit.
2. **Exposure**: highlight and shadow clipping; face exposure separately from
   the frame.
3. **White balance**: neutral candidates; intentional versus accidental cast.
4. **Skin**: temporary defects versus identity marks; texture; colour zones.
5. **Edges**: hairline, jaw, nostrils, eyes, background tangencies.
6. **Composition**: headroom, gaze room, joints, delivery ratio.
7. **Silhouette**, only for a reshape request: current proportions, target
   areas, background lines, hands, text, jewellery, clothing patterns.

If the source is too degraded to judge, say so before editing.

## Pipeline

Each pass ends in a check. Do not start the next pass until the current one
passes.

| Pass | Operation | Gate before moving on |
| --- | --- | --- |
| 0 Diagnose | write the readings; for reshape, write the brief | every reading has a value or an explicit "unknown" |
| 1 Base | white balance, exposure, lens correction, crop, 16-bit if available | highlights retain detail; original untouched |
| 2 Reshape, opt-in | warp or liquify the named areas | silhouette plausible; lines, text, hands and jewellery intact; landmarks within budget |
| 3 Cleanup | heal and clone temporary defects on a separate layer | identity marks intact; no repeated texture |
| 4 Tone separation | frequency separation only on skin regions that need it | pores visible; no halos at eyes, lips, nostrils, hairline |
| 5 Light shaping | dodge and burn along the existing key | at fit view the face reads as one light, not painted |
| 6 Features | eyes, lips, teeth, hair, selective detail | no enlargement, no pure-white sclera, no glowing teeth |
| 7 Colour | grade and unify face, neck, hands | skin zones still readable; no seam at jaw or hairline |
| 8 Output | final crop, resize, output sharpening, colour profile | sharpening only where the eye should land |
| 9 Verify | three scales, `geometry.py` audit, measured gate on a size-matched pair | every invariant passes; limitations reported |

Why this order. Reshape goes before cleanup and light, so the retouch lands on
the final geometry. Warping after retouching drags healed pixels and dodge and
burn strokes; if the reshape has to happen late, re-check every retouch layer
afterwards. Local edits assume a stable base. Defects go before light, or you
sculpt around them. Tone separation goes before dodge and burn, or a later
low-frequency edit disturbs the light you just painted. Colour goes after light,
because curves move saturation. Crop and sharpening go last.

## Choose the tool by defect

| Defect | First tool | Avoid |
| --- | --- | --- |
| Pimple, dust, lint | heal on a separate layer | frequency separation over the whole face |
| Stray hair, hairline | clone at 100 percent, sample matching texture | painting skin over hair |
| Blotchy tone, redness | low-frequency separation or micro dodge and burn | global blur |
| Uneven light, flat face | dodge and burn | clarity or structure sliders on skin |
| Under-eye shadow | soften the transition, keep the fold | erasing the area to white |
| Dull sclera | local desaturation, small lift | global brightness |
| Yellow teeth | reduce yellow saturation, small lift | pure white |
| Flyaways | clone with the hair direction | over-cleaning to zero flyaways |
| Distracting background | crop or local tone first | generative fill unless asked |
| Jaw or cheek bulk | soft-tissue warp in reshape mode | pucker, V-line that erases the jaw angle |
| Nose width | narrow bridge and nostrils, keep length | shortening the nose or pinching the tip |
| Waist, arms, back | large-brush warp, frozen background | small-brush pulling, one-sided push |
| Posture | cage or mesh warp | bending verticals or the horizon |

## Hard rules

1. **Identity lock.** Face landmarks, landmark distances, age cues, asymmetry,
   expression and pose do not move. Moles, scars, freckles and character lines
   stay unless the user names a specific removal.
2. **Texture floor.** Pores and fine lines must survive. Measure before and
   after with [the gate](references/verification.md); do not trust "it looks
   fine" at 100 percent.
3. **One key light.** Dodge and burn follow the light already in the photograph.
   Never add a second key, never brighten both sides of the nose.
4. **Colour continuity.** Face, neck, ears and hands must belong to the same
   person in the same light. Preserve the natural zones: forehead warmer, cheeks
   and nose redder, chin and neck cooler.
5. **Non-destructive by default.** Work on copies, masks and named layers. Keep
   the original file untouched. Save a layered master when the editor supports
   it.
6. **One variable per pass.** Change geometry, then tone, then light, then
   colour. Comparing two variables at once hides which one broke the image.
7. **No generative redraw for retouching.** A redraw is a different job. If a
   generative tool is the only option, say so, lock identity, and label the
   result as reimagined rather than retouched.
8. **Reshape needs consent and a per-side budget.** Reshape only what was
   named. Keep each side within 1 to 3 percent of the frame width for the body
   and 1 to 2 percent of the face width for facial soft tissue. The total
   silhouette change is the sum of both sides, so a symmetric 2-percent-per-side
   edit moves the total width by 4 percent; compare each side, not the total, to
   the per-side ceiling. Never reshape eyes, nose length, chin height, limb
   length, hands or fingers. For a minor, get a guardian's consent. For
   commercial or editorial work, follow the disclosure rules that apply. A
   beyond-budget reshape, an identity, age or ethnicity change, or an unrealistic
   proportion is a different job: this skill stops and says so; it does not
   perform it under a consent exception.
9. **Honest capability boundary.** If the editor cannot mask, separate
   frequencies, warp or work in 16-bit, say what was not done. Never fill the gap
   with a claim.

## Failure diagnosis

| Symptom | Cause | Fix |
| --- | --- | --- |
| Plastic skin | high-frequency layer blurred, or low layer over-smoothed | rebuild the split; mask to skin; keep the high layer untouched |
| Orange-peel skin | low layer too flat, texture now reads as noise | restore low-frequency variation; reduce smoothing |
| Halo at jaw, nose or hairline | separation edited across an edge | keep the mask inside skin; avoid eyes, lips, nostrils, hairline |
| Dirty face | dodge and burn overdone, or light direction reversed | lower opacity; burn first; follow the key |
| Flat face | only dodged, never burned | put shadow back into sockets, sides of nose, jaw |
| Face-neck seam | colour mask stopped at the jaw | extend the mask; compare patches at fit view |
| Grey or dead skin | desaturated too far, or complexion whitened | restore chroma and undertone; do not neutralise skin to grey |
| Cartoon eyes | sclera too white, iris too bright, sharpening halo | pull all three back; sharpen only iris and lashes |
| Glowing teeth | whitening overdone | reduce lift; keep the shadow at the tooth edge |
| Skin too sharp | global sharpening | mask sharpening to eyes, lashes, lips, hair |
| Warped background | reshape crossed a straight line, text or pattern | undo; freeze the background; larger brush, shorter stroke |
| Melted hands or fingers | warp near wrists, hands or jewellery | undo; freeze hands and jewellery; keep the edit away from them |
| V-line mask | jaw and chin over-slimmed | restore chin height and jaw angle; reduce the budget |
| Pinched nose | nostrils or bridge over-narrowed, or nose shortened | rebuild from the original; keep length and tip height |
| Silhouette looks rubbery | small brush, long strokes, repeated pushes | revert; large brush, low pressure, few short passes |
| Identity loss | cumulative warps beyond the budget | revert to the last snapshot; audit landmarks before continuing |

## Verify before delivery

Look at three scales, in this order:

1. **Fit view**: composition, mood, overall colour, subject separation,
   silhouette, background lines.
2. **Normal view**: identity, believable skin, face-neck continuity, light
   direction.
3. **100 percent**: pores, repeated clone texture, halos, mask seams, jagged
   hair, geometry changes, warped hands and text.

For a reshape, run the executable geometry audit in
[the reshape reference](references/reshape.md) before the skin checks:

```sh
python3 scripts/geometry.py audit landmarks.json
```

The measured gate is blind to internal warps; it checks pixels, not identity or
silhouette. Then run the gate on a size-matched pair. The final delivery crop or
resize is not that pair: gate the edited master before the delivery resize, or
pass `--orig-crop X,Y,W,H` to align the original to the edited crop.

```sh
python3 scripts/measure.py compare ORIGINAL EDITED --region X,Y,W,H
python3 scripts/measure.py compare ORIGINAL EDITED --orig-crop X,Y,W,H
```

Use a skin patch for the region when the question is skin-specific. The gate
checks texture retention, high-frequency structure, channel clipping, hue,
local tile texture, low-frequency flatness, luminance shift and whether any edit
is measurable. It is a guardrail, not a taste judge. A pass does not prove the
retouch is good; a fail always needs attention.

The manual identity checklist and the full threshold list are in
[the verification reference](references/verification.md).

## When not to use

- Documentary, news, forensic or identity-verification images where alteration
  is prohibited.
- Group photos in this version. The pipeline is single-subject; group work adds
  cross-face consistency and is a separate problem.
- A reshape request without explicit consent, or where the target is "thinner"
  in general rather than a named area.
- Minors, without a guardian's consent.
- Requests to change identity, age, ethnicity, expression, or body shape beyond
  the per-side budget. This skill refuses them; they are reimagining or
  manipulation, not retouching. Do not use a consent exception to proceed.
- Deceptive or disorder-promoting changes, or commercial use where disclosure is
  required and absent.
- No access to the actual image. Do not retouch from a description.

## References

| File | Read it for |
| --- | --- |
| [principles.md](references/principles.md) | why the passes exist; skin, light, identity, geometry and the invisible standard |
| [diagnosis.md](references/diagnosis.md) | the readings, worksheet and triage |
| [reshape.md](references/reshape.md) | opt-in face, nose and body reshaping, budget, tools and geometry audit |
| [operations.md](references/operations.md) | editor-neutral primitives, frequency separation, dodge and burn, healing, warp, features |
| [color.md](references/color.md) | grading order, skin zones, HSL rules, style ranges, continuity |
| [verification.md](references/verification.md) | three scales, identity checklist, measured gate and thresholds |
| [backends.md](references/backends.md) | optional mapping to GIMP 3.x, Photoshop, Affinity Photo and PhotoCraft |
| [glossary-zh-en.md](references/glossary-zh-en.md) | bilingual terms for the user and the operator |
