# Diagnosis

The first pass is reading, not editing. Write the readings down before you open
a tool. A retouch needs six; a reshape request adds a seventh. If a reading is
unavailable, write `unknown` and say why; do not guess.

## The readings

### 1. Light direction

Find the key side and the light quality.

- Catchlight position in the eyes: the highlight sits on the key side.
- Nose shadow: it falls away from the key.
- Jaw and neck shadow: it falls away from the key.
- Background shadows: they follow the same direction if the light is real.
- Specular highlights on forehead, nose and cheekbones: they face the key.

Write:

```
key azimuth: left / right / front / back / unknown
key elevation: high / eye level / low / unknown
quality: hard / soft / mixed
fill: strong / weak / none
rim: present / absent
```

If the light is mixed (window plus lamp, shade plus sun), say which part of the
face each source hits. Do not average them into one direction.

### 2. Exposure

Read the histogram and the face separately.

- Highlight clipping: forehead, nose, cheekbones, white clothing, sky.
- Shadow clipping: eye sockets, hair, dark clothing, under the chin.
- Face exposure relative to the frame: is the face the brightest readable
  region, or is it lost?
- Speculars: a small clipped highlight on the nose is normal; a clipped
  forehead is lost detail.

Write:

```
frame: p05 __ p50 __ p95 __  highlight clip __%  shadow clip __%
face:   under / correct / over
clipped regions: ...
recoverable: yes / no / partly
```

A clipped channel cannot be recovered by retouching. If the forehead is blown,
say so before promising a fix.

### 3. White balance

- Find neutral candidates: grey card, white shirt, sclera (weak), teeth (weak),
  a known white wall. Low-saturation pixels are candidates, not proof.
- Decide whether a cast is accidental or intentional. Sunset warmth, neon and
  coloured gels are part of the image.
- Check mixed light: face warm, neck cool, one cheek green.
- Check the skin's undertone, not only the neutrals. Neutralising the wall can
  leave the face sickly.

Write:

```
cast: warm / cool / green / magenta / none / mixed
confidence: high / medium / low
intentional: yes / no / unsure
neutral reference: ...
```

If confidence is low, do not force an automatic white balance. Use a visual
override and say so.

### 4. Skin

Inspect at 100 percent, region by region. Do not judge from the fit view.

| Region | Look for |
| --- | --- |
| forehead | shine, lines, uneven tone, hairline |
| temples | shadow, recession, hair |
| brow and eyes | brow shape, sclera, iris, catchlight, eyelid crease, under-eye |
| nose | bridge highlight, sides, tip redness, nostrils |
| cheeks | redness, pores, cheekbone light, hollow |
| nasolabial | fold depth, redness, shadow |
| mouth | lip colour, dryness, corners, teeth |
| chin and jaw | shadow, stubble, hair pattern, jaw edge |
| ears | redness, shadow, edges |
| neck | tone versus face, folds, shadow |
| hands | tone versus face, veins, nails |

For each defect, classify:

```
temporary: pimple, whitehead, dust, lint, smudge, stray hair
stable: mole, freckle, scar, birthmark, line, pore, asymmetry
light: shine, shadow, flat transition
colour: redness, yellow cast, grey patch, zone mismatch
texture: enlarged pore, damaged patch, repeated clone, denoise smear
```

Write a list with region and classification. This list drives the tool choice
and the final verification.

Texture note: if the file is already denoised, compressed or upscaled, the
texture floor is lower. Say so; do not invent pores.

### 5. Edges and background

Edges fail before colour does.

- Hairline: flyaways, gaps, hard cut against background.
- Jaw: double chin, shadow edge, clothing contact.
- Nostrils and lips: colour bleed, sharpening halos.
- Eyes: eyelashes, tear line, catchlight, sclera edge.
- Glasses: reflections, frame shadow, distortion.
- Background: bright patches, saturated objects, tangencies (a line growing out
  of the head), photobombers, clutter.

For each distractor, decide: crop, tone down, remove, or keep. Keep anything
that carries place, era or story unless the user asks otherwise.

### 6. Composition

- Headroom: enough, too tight, too much.
- Gaze room: space in front of the face, not behind.
- Crop lines: avoid joints, hands, hair edges and the top of the head.
- Subject size: is the face large enough for the requested retouch level?
- Delivery ratio: 4:5, 3:2, 1:1, print, web.

Write a crop plan, even if the plan is "no crop". The crop is part of the
composition, not an afterthought.

### 7. Shape and silhouette, only for a reshape request

Do not read this for a default retouch. Read it when the user names an area to
reshape.

- Current proportions: face width, jaw width, nose width, chin height,
  interocular distance, waist, arms, shoulders, legs.
- Target: which area, which direction, how much. "Slim the jaw" is a target.
  "Make me thin" is not.
- Budget, per side: body 1 to 3 percent of frame width; face 1 to 2 percent of
  face width; eyes, nose length, chin height, limbs and hands are zero. The
  total silhouette change is the sum of both sides.
- Protect: eyes, nose length, chin height, hands, wrists, fingers, jewellery,
  text, logos, clothing patterns, background lines, horizon.
- Background: straight lines, frames, windows, walls, floor, architecture.
- Clothing: stripes, checks, prints, seams, straps, belts.
- Posture: shoulder slope, neck, spine, ground contact.
- Consent: explicit, guardian, or not given. Without it, stop.

Write the brief from [reshape.md](reshape.md). If the target or the budget is
unclear, ask one focused question before editing.

## Worksheet

Copy this into the working notes and fill it before editing:

```
SOURCE: path, dimensions, bit depth, colour profile
LIGHT: key azimuth __, elevation __, quality __, fill __, rim __
EXPOSURE: frame p05/p50/p95 __, highlight clip __%, shadow clip __%, face __
WB: cast __, confidence __, intentional __, reference __
SKIN temporary: ...
SKIN stable: ...
LIGHT defects: ...
COLOUR defects: ...
TEXTURE: current level __, risk __
EDGES: ...
BACKGROUND keep/remove: ...
CROP: ratio __, headroom __, gaze room __, joints __
SHAPE: current __, target __, budget __, protect __
RESHAPE CONSENT: explicit / guardian / not given
INTENT: natural / polished / beauty / editorial; requested strength __
CAPABILITY: masks __, blend modes __, blur __, curves __, heal __, clone __, warp __, 16-bit __
```

## Triage

After the readings, sort every finding:

| Bucket | Meaning | Action |
| --- | --- | --- |
| Must fix | breaks the photograph or the brief | fix in this retouch |
| Should fix | visible at normal size | fix if the budget allows |
| Leave | identity, story, intentional mood | protect explicitly |
| Reshape | explicitly requested geometry change | write the brief and audit |
| Reject | cannot be fixed without invention or identity change | say so before starting |

Examples:

- A pimple on the cheek is must fix.
- A mole is leave, unless the user names it.
- A blown forehead highlight is reject for recovery; you can only make it less
  obvious.
- A missing limb or a face turned away is not a retouch problem.
- A background photobomber is should fix if crop cannot solve it; generative
  removal needs explicit approval.
- A jaw or waist request is reshape only with a named area, consent and budget.

## Group photos

This version is single-subject. A group adds:

- per-face exposure and colour consistency;
- spacing, gestures and edge subjects;
- the risk of optimising only the centre face;
- a stronger identity and consent burden.

If the request is a group, say that this skill covers one subject and either
handle each face as a separate job or stop.

## What to say before editing

A short brief prevents most rework:

```
I read the image as: key from the left, soft; face slightly underexposed;
cool cast on the neck; temporary blemishes on the cheek and forehead;
stable mole on the left jaw (keeping); mild shine on the nose.
Plan: base tone, cleanup, local tone separation on the cheeks,
light dodge and burn, small eye lift, unify neck, no crop.
I will keep the mole and the laugh lines.

Reshape request: slim the jaw and the left waist by up to 2 percent of the
frame width; keep the chin height, nose length, hands and background lines;
audit landmarks after the pass.
```

If the user disagrees, fix the brief before touching pixels.
