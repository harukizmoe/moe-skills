# Principles

Read this before the first brush stroke. The operations are in
[operations.md](operations.md); this file explains why they exist and what they
are allowed to change.

## Retouching is a decision problem

A retoucher is not applying a filter. They are deciding, region by region, which
of four kinds of information is wrong:

- **Tone and colour** that should be even but is blotchy, red, grey or dark.
- **Texture** that contains something temporary: a pimple, dust, lint, a stray
  hair.
- **Light** that is flat, harsh or uneven across the face.
- **Geometry** that the user explicitly asked to reshape: jaw, cheek, nose
  width, waist, arms, back, posture.

Each kind has a different tool. Using a blur on a light problem flattens the
face. Using dodge and burn on a pimple leaves the pimple. Using a warp on a
pimple moves the pimple. Using a generative redraw on any of them changes the
person.

## Three layers of information

| Layer | Carries | Edited by | Destroyed by |
| --- | --- | --- | --- |
| Low frequency | broad tone, colour zones, blotches, under-eye tone, shadows | frequency separation on the low layer; broad dodge and burn | over-smoothing, global blur, flattening all zones to one colour |
| High frequency | pores, fine hair, fabric weave, hard edges | healing, cloning, high-layer texture repair | blurring the high layer, aggressive denoise, repeated clone stamps |
| Global light and colour | exposure, white balance, contrast, grade | levels, curves, colour balance, HSL, split tone | clipping, double white balance, stacking looks |

Frequency separation is not "the skin tool". It is a way to edit layer one while
leaving layer two alone. Dodge and burn is not "the skin tool" either. It edits
luminance only, so it cannot destroy texture, but it can make the face look
painted if the light direction is wrong.

## Geometry is a fourth axis

Geometry is not a frequency layer. A warp moves edges, landmarks and background
lines. It is a separate, opt-in operation:

- It changes soft-tissue contours and silhouette, not bone structure.
- It needs an explicit request, a named area and a written budget.
- It runs before cleanup and light, so the retouch lands on the final geometry.
- It is audited with landmarks and background lines, not with the texture gate.

A reshape that changes the jaw, nose width or waist can still keep the person
recognisable. A reshape that changes eye size, nose length, chin height or limb
length has crossed from retouching into reimagining. The line is the landmark,
not the amount of effort.

## Skin is not a surface

Skin is a living surface with structure:

- **Pores** and fine hairs create the high-frequency texture. Once removed, skin
  reads as plastic, regardless of how good the colour is.
- **Sebum** creates specular highlights, especially on the forehead, nose and
  cheekbones. These are light, not colour; fix them with tone, not by painting
  grey.
- **Capillaries** create redness around the nose, cheeks, ears and under the
  eyes. Redness is a colour-zone feature, not an evenness defect.
- **Melanin** sets the complexion and its undertone. It is identity. Never
  lighten it to fit a style.
- **Fine lines and folds** are expression and age. Soften them; do not erase
  them.

Temporary versus stable:

| Temporary, usually removable | Stable, keep by default |
| --- | --- |
| active pimples, whiteheads | moles, beauty marks |
| dust, lint, sensor spots | freckles |
| a stray hair crossing the face | scars, birthmarks |
| food or makeup smudge | laugh lines, crow's feet, forehead lines |
| a temporary red mark | asymmetry, pores, skin texture |

When in doubt, keep it and ask. Removing a stable feature is an identity edit.

## The face has colour zones

A face is not one colour. The three zones are a useful default:

| Zone | Tendency | Why |
| --- | --- | --- |
| Forehead and temples | lighter, more yellow or white | thin skin over bone, fewer visible capillaries |
| Nose, cheeks, ears | redder, warmer | dense capillary network near the surface |
| Chin and neck | cooler, sometimes grey or bluish | hair follicles, shadow, less direct light |

Unifying skin does not mean making all three zones identical. It means making
the transitions believable and keeping face, neck and hands in the same light.
A face that is one flat colour reads as a mask.

## Light is the subject

Portrait light has a direction and a quality. Before retouching, find:

- **Key side**: the side the main light hits. Catchlights sit on that side;
  cast shadows fall away from it.
- **Fill**: how much detail survives in the shadow side.
- **Rim or edge light**: a bright line on the shadow side, often on hair or
  shoulder.
- **Shadow quality**: hard-edged (small source, sun, flash) or soft (large
  source, overcast, window).

Dodge and burn must agree with this reading. A common failure is a face that is
bright on both sides of the nose, or a jaw shadow that points the wrong way.
If the source light is soft and flat, do not invent a hard key.

Facial planes, from the front:

| Protrudes, catches light | Recedes, holds shadow |
| --- | --- |
| centre of forehead | temples, hairline |
| brow ridge | eye sockets |
| nose bridge and tip | sides of the nose, under the tip |
| cheekbones | hollows under the cheekbones |
| chin | under the chin, jaw edge |
| collarbones | neck under the jaw |

Dodge the protrusions that face the key. Burn the recesses and the shadow side.
Build in several low-opacity passes. If a stroke is visible at fit view, it is
too strong.

## Identity is the invariant

Identity lives in proportions and marks, not in a single feature:

- distances between eyes, nose, mouth and jaw;
- face width relative to height;
- eye size and spacing;
- nose bridge height, length and tip shape;
- lip shape and volume;
- age cues: folds, texture, hollows;
- asymmetry;
- moles, scars, freckles;
- expression and gaze.

Retouch mode does not move these. Reshape mode may move soft-tissue contours
within the budget in [reshape.md](reshape.md), but it still does not move eye
size or spacing, nose length, chin height, limb length, hands or fingers. "Make
me look better" is not consent to change identity; it is a request for light,
colour and temporary cleanup.

## The invisible standard

A retouch is judged at the size the image will be seen, not at 400 percent.

- **Fit view**: does the face read as one light and one person? Does the
  silhouette look like the same body? Are background lines and text still
  straight?
- **Normal view**: is the skin believable; do face and neck match?
- **100 percent**: are pores present; are there halos, clone repeats, mask
  seams, jagged hair, warped hands?

Three habits separate a retoucher from a filter user:

1. Toggle the retouch layers against the original at the same zoom.
2. Step back to fit view after every few strokes.
3. Leave the image for 30 minutes, then look again. Tired eyes normalise
   over-editing.

If the difference is obvious at fit view, you have probably gone too far. Good
retouching is noticed as a good photograph, not as editing.

## Why the order is fixed

| Move earlier | Breaks |
| --- | --- |
| reshape after cleanup or light | drags healed pixels and dodge and burn strokes |
| local light before global tone | you sculpt around a cast or exposure error that later moves |
| dodge and burn before cleanup | you paint light around a pimple, then have to repair both |
| dodge and burn before tone separation | a later low-frequency edit undoes the light you painted |
| grade before light | curves change saturation; skin colour drifts after you matched it |
| sharpen before resize | the resize softens the sharpening and adds halos |
| crop before retouch | you may retouch pixels that will be discarded |

The order is not a ritual. Each step removes a variable the next step would
otherwise fight.

## Ethics and boundaries

- Retouching corrects light, colour and temporary defects. It does not
  misrepresent identity, age or ethnicity.
- Reshaping is a body and identity edit. It needs explicit consent, a named
  area and a budget. For a minor, get a guardian's consent. In commercial,
  editorial or documentary work, follow the disclosure rules that apply.
- Do not create unrealistic proportions, erase cultural features, or imply that
  the person is unacceptable as photographed. If the request is deceptive or
  harmful, say no and offer a retouch instead.
- A portrait belongs to the person in it. Do not publish, upload or use it as an
  example without permission.

## What this skill optimises

Natural results, repeatable decisions, and a measurable floor under the work.
It is not optimised for speed, for a fashionable look, or for removing every
pore. A fast retouch that destroys texture is a failure even if the client
initially asks for "more smooth". A reshape that changes the person is a failure
even if the silhouette is slimmer.
