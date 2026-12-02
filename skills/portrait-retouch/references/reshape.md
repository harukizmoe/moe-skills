# Reshape

Reshaping is the geometry axis. It moves edges, not tone or texture. It is
opt-in, it has a budget, and it is audited before the skin work is judged.

## What reshape is

Reshape changes soft-tissue contours and silhouette:

- jaw and cheek bulk;
- nose bridge and nostril width;
- under-chin fullness;
- waist, arms, back, shoulders, legs;
- posture and clothing silhouette.

It does not change:

- eye size, shape or spacing;
- nose length, tip height or septum;
- chin height or face height;
- limb length;
- hand or finger shape;
- bone structure beyond the budget;
- the background's straight lines, text, logos or patterns.

Those are identity or scene edits. A request for them is not a retouch request;
say so before editing.

## Consent and brief

Reshape only when the user names the area and asks for it. "Make me look
better" is not a brief. Ask one focused question, or default to retouch.

Write the brief before touching the warp tool:

```
TARGET: jaw / cheek / nose width / under-chin / waist / arms / back / legs / posture
DIRECTION: inward / upward / forward / outward
BUDGET: max ___% of frame width (body) or face width (face), per side
PROTECT: eyes, nose length, chin height, hands, jewellery, text, background lines
DELIVERY: same crop, same size, layered master
CONSENT: explicit / guardian / not given
```

If consent is missing, stop. If the target is a minor, get a guardian's consent.
If the request is for an unrealistic or deceptive proportion, say what you will
not do and offer a retouch instead.

## Budget

| Area | Working ceiling | Hard stop |
| --- | --- | --- |
| Body silhouette, per side | 1 to 3 percent of frame width | any background line bends |
| Waist or arm, per side | 1 to 3 percent of frame width | clothing pattern warps |
| Face width, per side | 1 to 2 percent of face width | jaw angle or chin height changes |
| Nose width, per side | 1 to 2 percent of nose width | nose length or tip height changes |
| Eyes, nose length, chin height, limbs, hands | 0 | always |

The budget is **per side**. A symmetric 2-percent-per-side face edit changes the
total cheekbone-to-cheekbone width by 4 percent. Compare each side's
displacement to the per-side ceiling; never compare the total width to it.
The budget is cumulative: ten small pushes can add up to a new face. Take a
snapshot before the first stroke and compare landmarks after every few passes.

These are natural-retouch ceilings. This skill stops here. A larger editorial
reshape, an identity, age or ethnicity change, or an unrealistic proportion is
a different job and is not performed under this skill. Say so and stop; do not
use a consent exception to negotiate past the budget.

## Order

Reshape before cleanup, tone separation and dodge and burn:

1. base correction;
2. reshape on a duplicate or smart object;
3. cleanup of temporary defects;
4. tone separation;
5. dodge and burn;
6. features;
7. colour;
8. output.

Why: retouching should land on the final geometry. Warping after cleanup drags
healed pixels; warping after dodge and burn drags the light you painted. If a
late reshape is unavoidable, re-check every retouch layer and redo the affected
areas.

## Tool mechanics

Any of these implements the contract:

- brush warp or liquify (forward warp, push, pucker, bloat);
- mesh warp;
- cage transform;
- puppet warp with pins;
- a displacement map, only if it is precise and reversible.

Work on a duplicate layer or a smart object. Keep the original untouched. Save a
snapshot or the tool's mesh state before starting.

Settings that keep the result natural:

| Setting | Starting point | Why |
| --- | --- | --- |
| Brush size | larger than the area being moved | small brushes pinch and smear |
| Pressure or strength | 30 to 50 percent | low pressure builds gradually |
| Density | about 50 percent | enough falloff without dragging the background |
| Zoom | 50 to 75 percent | enough detail without losing the whole silhouette |
| Stroke | short, slow, few | long drags smear texture and over-shoot |
| Passes | 2 to 4 | more passes mean the budget is being exceeded |

Freeze or protect before moving:

- face and neck, when reshaping the body;
- hands, wrists and fingers;
- jewellery, straps, logos and text;
- background lines, frames, windows and horizon;
- clothing patterns and seams that must stay straight.

If the tool has no freeze mask, warp a duplicate and mask the result, or use a
selection that excludes the protected areas. Re-check the protection after every
pass.

If the tool has a reconstruct or restore brush, use it at the end to soften the
strongest moves. If the warp is a separate layer or smart filter, lower its
opacity or mask it instead of redoing the whole pass.

## Face

### Jaw and cheek

- Work below the jawline and below the cheekbone, where the soft tissue is.
- Push inward in short strokes, following the existing jaw angle.
- Keep the chin height and the jaw's corner. A smooth V-line erases the person.
- Match the two sides, but keep the natural asymmetry. A perfectly symmetric jaw
  looks manufactured.
- Check the ear, earlobe, neck and collar. Warping the jaw often drags them.

### Nose width

- Narrow the bridge and the nostrils separately.
- Keep the nose length, tip height and septum. A shortened nose changes the
  profile and the identity.
- Check nostril symmetry and the shadow under the tip.
- Do not pinch the tip with a small brush. Use a larger brush and a small move.

### Under-chin and neck

- Push the under-chin tissue up and slightly forward, not flat.
- Keep the neck's natural curve and the shadow under the jaw.
- Do not liquefy the throat into a cylinder; the neck has muscles and a
  sternocleidomastoid line.

### What not to reshape on a face

- Eye size, eye spacing, eye tilt.
- Nose length, tip height, septum.
- Chin height, face height, forehead height.
- Lip width or volume, unless the user explicitly asks for a lip edit and
  understands it is an identity change.
- Ears, unless the request is specific and the result is audited.

## Body

### Waist

- Find the natural waistline. Enhance the curve that exists; do not create a
  waist where there is none.
- Push the outer silhouette inward from both sides. Match the amount, not the
  exact shape.
- Check the clothing folds, belt, seams and the background line behind the
  waist.

### Arms

- Push the outer edge inward with a brush wider than the arm.
- Keep the elbow, wrist, hand and fingers. Freeze them before starting.
- Check the gap between arm and torso; it should not collapse or become a
  different shape.

### Back and shoulders

- A gentle inward push along the outer back or shoulder streamlines the
  silhouette.
- Keep the posture and the shoulder slope. Do not turn a relaxed shoulder into a
  military line.
- Check the neckline, straps and hair.

### Legs

- Work on the outer contour, not the knees or ankles.
- Keep the ground contact and the foot shape.
- Check the background and the fabric folds at the knee and hem.

### Posture

- Use a cage or mesh warp for a whole-body posture change.
- Check verticals, the horizon, the floor line and any architecture.
- A posture change is a bigger identity edit than a waist push. Confirm it
  explicitly.

## Protect list

Before the first stroke, mark what must not move:

- eyes, nose length, chin height;
- hands, wrists, fingers, nails;
- jewellery, watch, glasses, straps;
- text, logos, signs, tattoos with meaning;
- background verticals and horizontals;
- clothing patterns, stripes, checks, seams;
- hair edges and the hairline;
- the ground contact and the horizon.

After every pass, check the list at fit view and at 100 percent.

## Geometry audit

Run this before the skin checks. The measured gate cannot see internal warps.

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
| Arm width | outer to inner edge at mid-upper-arm, each side | 1 to 3 percent of frame width per side |
| Shoulder width | shoulder point to shoulder point | keep the slope |
| Leg width | outer to inner at mid-thigh, each side | 1 to 3 percent of frame width per side |

Measure each side separately. A move is `abs(edited - original)` for that side;
compare it to the per-side budget, not to the total width. If a zero-budget
landmark moves at all, revert.

For an executable audit, record the measurements in JSON and run:

```sh
python3 scripts/geometry.py audit landmarks.json
```

The file needs `frame_width`, `face_width`, `nose_width`, and a `landmarks`
object. Each landmark has `original`, `edited` and a `budget` of
`face_per_side`, `body_per_side`, `nose_per_side` or `zero`. The script mirrors
the table above and exits non-zero on any violation.

### Background and props

- Straight lines: door frames, windows, walls, horizon, floor, table edges.
- Text and logos: letters should not stretch or lean.
- Patterns: stripes, checks, prints, knit, seams.
- Jewellery and straps: circles should stay circular; clasps should not melt.
- Hands and fingers: count them; check the wrist and the gap between fingers.
- Hair: the hairline and flyaways should not smear into the background.

### Human checks

- Fit view: does the silhouette look like the same person?
- Flip horizontally: asymmetric warps become obvious.
- Squint: the silhouette should not read as a different body.
- 30-minute break, then fit view again.
- Compare the before and after at the same zoom, toggling the warp layer.

## Failure modes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Background line bends | warp crossed a protected line | undo; freeze; larger brush; shorter stroke |
| Hands or fingers melt | warp near wrists or hands | undo; freeze hands; move the edit away |
| Text or logo stretches | warp crossed text | undo; freeze text; crop instead if possible |
| Clothing pattern warps | warp crossed a pattern | undo; freeze the pattern; reduce the move |
| V-line mask | jaw and chin over-slimmed | restore chin height and jaw angle; reduce budget |
| Pinched nose | small brush, nostrils over-narrowed | rebuild from the original; larger brush; keep length |
| Rubbery silhouette | many small pushes, long strokes | revert to snapshot; fewer, larger passes |
| One-sided asymmetry | only one side pushed | match the other side; keep natural asymmetry |
| Ear or neck dragged | jaw warp reached the ear or collar | freeze the ear and neck; mask the warp |
| Identity loss | cumulative warps beyond budget | revert; audit landmarks; stop reshaping |
| Waist too high or low | moved the wrong point | find the natural waist; undo; re-mark |
| Shoulder line unnatural | over-straightened | restore the slope; reduce |

## Ethics

Reshaping is a body and identity edit. It needs more care than skin work.

- Get explicit consent for the named area. Record it for client work.
- For a minor, get a guardian's consent.
- Do not create unrealistic proportions, and do not imply that a body is
  unacceptable as photographed.
- Do not erase ethnic or cultural features to fit a single beauty standard.
- In commercial, editorial or advertising work, follow the disclosure rules that
  apply. Heavily reshaped imagery may need a label.
- If the request is deceptive or harmful, say no and offer a retouch or a
  different brief.

The goal is the person on a good day, not a different person.

## Backend notes

The editor-specific warp tools are in [backends.md](backends.md). If the editor
has no warp, liquify, mesh or cage tool, do not reshape. A perspective transform
or a crop is not a body reshape.
