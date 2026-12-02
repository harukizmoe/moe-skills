# Operations

This file names operations, not menus. The same contract can be implemented in
any layered editor. Backend-specific steps are in [backends.md](backends.md).

## Capability probe

Before starting, check what the editor can actually do. Record the answers.

| Primitive | Needed for | If missing |
| --- | --- | --- |
| Layers and layer groups | non-destructive work | duplicate the file; work destructively and keep the original |
| Layer masks | local edits without erasing | use feathered selections on duplicates; say it is destructive |
| Gaussian blur | frequency separation, local softening | no frequency separation; use heal and dodge/burn only |
| Subtract with offset, or a high-pass filter | frequency separation | no frequency separation |
| Linear light, grain extract/merge or equivalent | recombination | use high-pass + overlay/linear light if it exists; otherwise no FS |
| Soft light or overlay | dodge and burn on a grey layer | use two curves layers with masks |
| Curves or levels | tone, contrast, cast | hue/saturation + colour balance approximations; lower precision |
| Hue/saturation with colour ranges | skin colour | selective colour, colour balance, or masks |
| Heal or clone | temporary defects | clone only; accept more texture repetition |
| Warp, liquify, mesh or cage | reshaping | no reshape; do not fake it with crop or perspective |
| Freeze or protect mask | reshaping near hands, text, background lines | duplicate and mask the warp, or exclude the area with a selection |
| Reconstruct or restore brush | softening a warp | lower the warp layer opacity or mask it |
| 16-bit or float precision | clean frequency separation | smaller radius, avoid speculars, accept clipping |
| Histogram or clipping warning | exposure checks | read values with an eyedropper; lower confidence |

If a required primitive is missing, say what cannot be done. Do not substitute a
generative redraw for a manual operation without telling the user.

## Primitive contracts

| Operation | Contract |
| --- | --- |
| Duplicate | a new layer or document with identical pixels; the original is never edited |
| Blur | a low-pass copy; radius in pixels at the working resolution |
| Subtract with offset | `high = original - low + 128`, clipped to the channel range |
| Recombine | `result = low + high - 128`, or the equivalent blend mode |
| Mask | a greyscale channel controlling where an edit lands; feather edges |
| Curve | a monotonic input-output mapping per channel; used for tone and cast |
| Levels | black point, white point, midtone gamma; per channel for cast |
| Hue/saturation | hue rotation, saturation and lightness limited to a colour range |
| Colour balance | shadows, midtones, highlights shifted along R/C, G/M, B/Y |
| Heal | copy texture from a source while blending colour from the destination |
| Clone | copy pixels from a source, including colour and texture |
| Dodge | lighten along the existing light |
| Burn | darken along the existing light |
| Warp | move pixels locally along a displacement field; reversible |
| Freeze | protect a region from warp movement |
| Reconstruct | pull a warped region back toward its original position |
| Selection | a region, ideally feathered, used to limit an edit or build a mask |

## Frequency separation

Frequency separation splits the image into a low-frequency layer (tone and
colour) and a high-frequency layer (texture). Edit the low layer to even out
colour and broad tone; edit the high layer only to repair texture defects. Never
blur the high layer.

### The math

```
low  = blur(original, r)
high = original - low + 128
result = low + high - 128
```

`high` is a mostly grey image: values above 128 are brighter than the local
average, values below are darker. The offset keeps negative differences inside
the channel range.

Three correct recipes:

- **Normal composite.** `high = original - low + 128`; stack `high` over `low`
  in **Normal** mode. This is exact. Do not put this unscaled high layer in
  Linear Light: that doubles the texture and does not reconstruct the original.
- **Scaled high + Linear Light.** `high = (original - low) / 2 + 128`; set
  `high` to **Linear Light** over `low`. This is the 8-bit Photoshop recipe. At
  16-bit the midpoint is 32768, so `high = (original - low) / 2 + 32768`; the
  layer mode is still Linear Light.
- **Grain extract + grain merge.** In an editor with those modes, set the
  blurred low layer to Grain Extract over the original, take a new layer from
  visible as `high`, then set **`low` back to Normal** and set `high` to Grain
  Merge over `low`. Without resetting `low` to Normal, the result is
  `2H-128`, not the original.

If the recombined image does not match the original, stop. The split is wrong,
and every edit after it will be wrong too.

### Choosing the radius

The radius must be large enough to remove pores from the low layer, and small
enough to keep facial structure (nose shadow, cheekbone highlight, jaw) in the
low layer.

| Image size | Starting radius |
| --- | --- |
| 1 to 2 MP | 3 to 6 px |
| 6 to 12 MP | 4 to 8 px |
| 24 MP and up | 6 to 12 px |

Choose the smallest radius at which the low layer shows no pores. A measured
example at 1.3 MP: 2 px left visible texture in the low layer, 3 px removed most
of it, 5 px removed almost all. Too large a radius moves structure into the high
layer and creates halos at edges.

### Working the layers

- **Low layer**: tone and colour only. Use a soft brush, clone, or a small
  blurred selection. Sample nearby skin. Stay inside the skin mask. Do not
  paint over eyes, lips, nostrils, eyebrows or the hairline.
- **High layer**: texture defects only. Heal or clone small blemishes, dust and
  stray hairs. Sample texture with the same pore direction and lighting. Do not
  blur, smear or denoise this layer.
- **Mask**: restrict the split to skin. A hard-edged mask is a visible seam;
  feather it. Keep the mask off eyelashes, eyebrows, lips and hair.
- **Strength**: lower the layer opacity or paint the mask with grey. It is
  better to build two weak passes than one strong pass.

### Failure modes

| Failure | Cause | Fix |
| --- | --- | --- |
| Plastic skin | high layer blurred or denoised | rebuild; leave high untouched |
| Orange peel | low layer over-flattened | restore low-frequency variation; reduce smoothing |
| Halo at jaw or nose | edit crossed an edge | keep the mask inside skin; feather |
| Grey or dead colour | low layer desaturated too far | restore chroma; do not neutralise skin |
| Banding | 8-bit rounding over a large smooth area | work in 16-bit; add a tiny amount of noise at output if needed |
| Specular clipping | 8-bit split at very bright pixels | 16-bit, smaller radius, or exclude the specular from the split |

At 8-bit, the split can clip a small number of specular pixels. In a measured
1.3 MP portrait at radius 5, about 0.017 percent of channel values clipped, the
mean reconstruction error was 0.002/255, and the worst pixel differed by
73/255. The image looked identical, but a large print or a strong grade can
reveal the clipped area. Use 16-bit when the editor supports it.

## Dodge and burn

Dodge lightens, burn darkens. Both change luminance only; texture stays. Burn
first: most uneven skin needs more darkening than lightening, and over-dodging
makes a face flat and bright.

### Method A: grey layer and soft light

1. New layer filled with 50 percent grey.
2. Blend mode Soft Light (Overlay is stronger; halve the opacity if used).
3. Soft round brush, 3 to 10 percent flow, white to dodge, black to burn.
4. Build 3 to 5 passes. Lower the layer opacity at the end.

### Method B: two curves layers

1. One Curves layer pulled up (dodge), one pulled down (burn).
2. Invert both masks to black.
3. Paint white on the mask at low opacity where the effect belongs.
4. Keep the curves gentle; the mask carries the precision.

Method B is more controllable and easier to revise. Method A is faster and
enough for a natural headshot.

### Placement

Follow the key light from the diagnosis. A front-above key is the common case:

| Area | Dodge | Burn |
| --- | --- | --- |
| forehead | centre, top of the T-zone | temples, hairline shadow |
| eyes | under-eye highlight, iris | eyelid crease, outer corner, socket |
| nose | bridge, tip | sides, under the tip |
| cheeks | top of the cheekbone | hollow under the cheekbone |
| mouth | cupid's bow, lower lip centre | corners, under the lower lip |
| chin | centre | under the chin, jaw edge |
| neck | front plane if it is the light side | under the jaw, side of the neck |

If the key is from the side, the table flips. If the light is soft and flat, use
less; do not invent a key.

### Working rules

- Macro pass at fit view for shape; micro pass at 100 percent for evenness.
- Burn first. Then dodge only what is genuinely too dark.
- Never lighten both sides of the nose or both sides of the face.
- Keep the under-eye fold. Soften the transition; do not erase the anatomy.
- Use a black-and-white or high-contrast help layer to see light, then turn it
  off before judging colour.
- Do it fully, then pull the layer back until it looks natural. Stopping halfway
  often leaves the face both uneven and painted.
- Curves move saturation. Recheck colour after the light pass.

## Healing and cloning

- **Heal** for small temporary defects on smooth skin: pimples, dust, lint. It
  copies texture and blends colour from the destination.
- **Clone** for edges and larger texture: hairline, jaw, nostrils, clothing,
  stray hair. It copies colour and texture, so sample from the same lighting and
  skin zone.
- Work at 100 percent. Sample from a nearby area with the same pore direction
  and tone. Vary the sample source; repeated stamps are visible.
- Do not clone across the nose, from cheek to forehead, or from lit skin to
  shadowed skin.
- Keep the brush small. Feather the edge. Check the repair at fit view and at
  100 percent.
- If a repair needs more than two or three attempts, the source is wrong. Pick a
  better source instead of dabbing.

## Warp and reshape

Reshape is opt-in. Read [reshape.md](reshape.md) for consent, budget, face and
body protocols, and the geometry audit. This section is only the tool contract.

### Order

Base correction, then reshape, then cleanup, tone separation and dodge and burn.
Retouching should land on the final geometry. If a late reshape is unavoidable,
re-check every retouch layer afterwards.

### Mechanics

- Work on a duplicate layer or a smart object. Keep the original untouched.
- Save a snapshot or the tool's mesh state before the first stroke.
- Use a brush larger than the area being moved, low pressure or strength, and
  short strokes. Small brushes pinch and smear.
- Work at 50 to 75 percent zoom; check at fit view after every few strokes.
- Freeze or protect eyes, nose length, chin height, hands, wrists, fingers,
  jewellery, text, logos, clothing patterns, background lines and the horizon.
- Match both sides when the request is symmetric, but keep the natural
  asymmetry. A mathematically perfect face looks manufactured.
- Use reconstruct or the warp layer's opacity to soften the strongest moves.
  Do not stack many small pushes; cumulative drift is how identity is lost.

### Budget

| Area | Working ceiling |
| --- | --- |
| Body silhouette, per side | 1 to 3 percent of frame width |
| Waist or arm, per side | 1 to 3 percent of frame width |
| Face width, per side | 1 to 2 percent of face width |
| Nose width, per side | 1 to 2 percent of nose width |
| Eyes, nose length, chin height, limbs, hands | 0 |

The budget is **per side**. A symmetric 2-percent-per-side face edit changes the
total width by 4 percent. Compare each side's displacement to the per-side
ceiling; do not compare the total width to it.

If a background line bends, a pattern warps, a hand melts, or a landmark moves
more than the budget, undo. The executable audit is
`scripts/geometry.py audit landmarks.json`; the protocol is in
[reshape.md](reshape.md).

## Features

### Eyes

- Sclera: desaturate 10 to 20 percent and lift slightly. Never pure white.
- Iris: dodge at low opacity to reveal colour; do not change the iris colour.
- Limbal ring: a soft burn around the iris adds depth.
- Catchlight: keep it. Do not paint a new one unless the original has none and
  the client asks.
- Sharpen only the iris and lashes, with a mask. Do not sharpen the whole eye.
- Never enlarge the eye or change its shape. That is an identity edit.

### Teeth

- Reduce yellow saturation by 15 to 25 percent.
- Lift brightness by 5 to 10 units, no more.
- Feather the selection. Keep the shadow at the tooth edge; without it the smile
  goes flat.
- Do not whiten the gums or the lip line.

### Lips

- Even the tone, keep the texture.
- A small saturation lift is usually enough; avoid a painted edge.
- Keep the natural shadow under the lower lip.

### Hair

- Remove flyaways only where they cross a clean background or the face.
- Clone in the direction of the hair; sample from the same lit side.
- Keep volume. Zero flyaways reads as CGI.
- Sharpen strands with a masked high-pass; never sharpen the skin with the same
  pass.

## Output

- Crop last, after the retouch is approved at the delivery ratio.
- Resize once, with a good resampler, before output sharpening.
- Sharpen after resize. Mask to eyes, lashes, lips, hair and strong edges.
- Web: sRGB, long edge 2048 to 2500 px, radius 0.5 to 1.0, amount 50 to 80.
- Print: keep the working profile, sharpen for the paper, 300 ppi at final size.
- Strip location and personal metadata when the image is sensitive, unless the
  client needs it.

## Non-destructive conventions

Name layers so the next person can read the file:

```
BASE            original pixels, locked
RESHAPE         warp or liquify layer / smart filter
CLEANUP         healed and cloned defects
FS LOW          blurred low frequency
FS HIGH         extracted texture
DB DARK         burn layer or curve mask
DB LIGHT        dodge layer or curve mask
EYES            sclera, iris, lashes
COLOUR          grade and skin unification
OUTPUT          resize and sharpening
```

Put groups around reshape, cleanup, frequency separation, light and colour. Save
the layered master next to the export. The export is a deliverable; the master
is the work.

## Substitutions

| Missing | Substitute | Cost |
| --- | --- | --- |
| Subtract with offset | high-pass filter + Linear Light/Overlay | verify the recombination; offset may differ |
| Grain extract/merge | same as above | mode names differ |
| Masks | feathered selections on duplicates | destructive; harder to revise |
| Curves | Levels + Hue/Saturation + Colour Balance | less precise, more steps |
| Soft light | Overlay at about half opacity | stronger contrast; watch skin |
| Heal | Clone with a soft brush | more texture repetition |
| 16-bit | smaller FS radius, exclude speculars | clipping risk at bright highlights |
| Frequency separation | heal + dodge and burn only | cannot separate tone from texture; slower for large patches |
| Warp or liquify | none | do not reshape; crop or perspective is not a body edit |
| Freeze mask | duplicate the layer and mask the warp result | more steps; still reversible |
| Reconstruct | lower the warp layer opacity or redo with smaller moves | less precise |

If the editor has no way to separate tone from texture, do not fake it with a
blur. Use heal for defects and dodge/burn for light, and say that large tonal
patches were not separated.

## What not to do

- Do not use a global blur, denoise or clarity slider as a skin retouch.
- Do not blur the high-frequency layer.
- Do not paint dodge and burn across eyes, lips, nostrils or hair.
- Do not sharpen skin.
- Do not flatten all skin colour zones to one tone.
- Do not erase folds, moles, freckles or scars by default.
- Do not use pucker or a small brush for quick slimming.
- Do not warp across hands, fingers, text, jewellery, clothing patterns or
  background lines.
- Do not reshape eyes, nose length, chin height, limbs or hands.
- Do not use generative fill for a retouch unless the user asked for it and the
  result passes an identity check.
