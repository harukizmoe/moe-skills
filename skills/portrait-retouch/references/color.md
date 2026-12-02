# Colour

Colour is the last creative pass, but it starts with a correction. The order is
fixed:

1. White balance and neutral reference.
2. Exposure and contrast.
3. Hue and saturation by colour range.
4. Split tone or grade.
5. Skin continuity across face, neck and hands.

Grading before the base is stable makes every later correction fight the grade.
Grading before dodge and burn is also wrong, because curves move saturation and
the skin colour you matched will drift.

## Neutral reference

A neutral reference is a pixel or patch that should be grey or white. Use it to
find the direction and size of a cast, not to force the whole image to a target.

Good candidates, in order:

1. A grey card or colour checker.
2. A known white or grey object in the same light.
3. A low-saturation patch on clothing or background.
4. Sclera or teeth, with low confidence: they are rarely neutral.

Bad candidates:

- skin itself, unless you are checking continuity rather than neutrality;
- a white wall in shadow, which is often blue;
- a highlight that is already clipped.

If no reliable neutral exists, do not run an automatic white balance. Correct
the cast visually and say the confidence was low.

## Exposure and contrast

- Protect the forehead, nose and cheekbone highlights. A clipped channel is
  gone; retouching can only disguise it.
- Read the face separately from the frame. A correctly exposed background can
  still leave the face dull.
- Use a gentle S-curve for contrast. Keep the black point and white point just
  inside clipping.
- For a matte or film look, lift the black point a little. Do not lift it so far
  that shadows turn grey and the skin loses depth.
- Do not use clarity, structure or texture sliders on skin. Use local dodge and
  burn instead.

## Skin zones

Skin is three zones, not one colour:

| Zone | Natural tendency | Correction |
| --- | --- | --- |
| Forehead, temples | lighter, yellow or white | keep it slightly lighter; do not add red to match the cheeks |
| Nose, cheeks, ears | redder, warmer | tame excess redness; keep some flush |
| Chin, neck | cooler, sometimes grey | unify luminance and undertone with the face; do not make it as warm as the cheeks |

A face with one flat colour looks like a mask. A face with a hard seam at the
jaw looks retouched. The target is a believable transition, not a single value.

## HSL rules

Work on colour ranges, not the whole image.

| Problem | Move | Avoid |
| --- | --- | --- |
| Yellow cast | yellow saturation down, or hue slightly toward red | global magenta tint |
| Excess redness on cheeks or nose | red saturation down, small hue shift | lowering luminance until the flush dies |
| Dull or heavy skin | orange/yellow lightness up a little | global exposure |
| Orange skin | orange saturation down, luminance up | adding warmth globally |
| Grey or dead skin | restore saturation and undertone | neutralising skin to grey |
| Neon background | background colour saturation down | desaturating the whole image |
| Uneven face-neck | match luminance first, then hue | painting one colour over both |

Rules of thumb:

- Skin lives in the orange-red band. Small hue shifts, usually under 5 to 10
  units, are enough.
- Change luminance before saturation when skin looks heavy.
- Prefer vibrance or range-limited saturation over global saturation.
- After a curve, recheck saturation. A contrast curve often adds it.
- Do not whiten a complexion to fit a style. Correct the light, not the person.

## Style ranges

These are starting ranges, not presets. Judge at fit view and reduce if the
style is visible before the face is.

| Look | Tone | Colour | Skin |
| --- | --- | --- | --- |
| Natural | contrast 0 to +3 percent; protect highlights | saturation -2 to +2 percent; neutral white balance | luminance +0 to +5; keep zones |
| Warm neutral | gentle S-curve; warm highlights | highlights +2 to +4 warm, shadows +2 to +4 cool; saturation -3 to 0 | warm but not orange; keep neck |
| Matte film | black point lift 3 to 8; soft highlight rolloff | saturation -5 to -10 percent; split tone subtle | keep texture; avoid grey skin |
| Cool editorial | firmer curve; controlled highlights | saturation -8 to -15 percent; cool shadows | keep skin warm against cool background |
| Bright airy | lift midtones; gentle contrast | saturation -3 to 0; cool-neutral white balance | light skin, no clipping; keep pores |

Do not stack two looks. "Japanese plus film plus orange-teal" is a colour
accident. Pick one direction and let the skin stay the anchor.

## Continuity

Check four patches at the same zoom and light:

1. forehead centre;
2. cheek;
3. neck under the jaw;
4. hand or forearm.

Compare luminance first, then hue, then saturation. The neck is often darker
than the face; that is normal. The problem is a sudden seam or a different
undertone, not a natural difference in light.

If the face was graded with a mask, extend the mask to the neck and hands before
declaring the grade done. If the ears are much redder than the face, tame them
locally rather than warming the whole face.

## Failure modes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Orange skin | warmth pushed globally, or orange saturation up | reduce orange saturation; warm the light, not the skin |
| Grey skin | desaturated too far, or white balance forced to neutral | restore chroma and undertone |
| Face-neck seam | mask stopped at the jaw | extend mask; match luminance first |
| Neon background | global saturation up | range-limited saturation; desaturate background only |
| Clipped highlights after grade | curve or exposure pushed too far | pull back; recover before grading |
| Dirty shadows | contrast too strong, or split tone too heavy | lift black point slightly; reduce shadow colour |
| Inconsistent set | per-image grade with no reference | grade one frame, copy the recipe, adjust per image |

## Practical sequence

In any editor:

1. Set the working space and precision. Use 16-bit when available.
2. Correct white balance with a neutral reference or a visual override.
3. Set exposure and contrast with curves or levels.
4. Fix skin colour with range-limited hue/saturation.
5. Unify face, neck and hands.
6. Add the grade, if the brief asks for one.
7. Compare at fit view before and after. If the grade is the first thing you
   notice, it is too strong.
