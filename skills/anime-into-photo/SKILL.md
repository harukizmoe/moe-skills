---
name: anime-into-photo
description: "Composite a 2D anime character into a photographed real-world scene so it reads as standing there: read the scene's light and camera, place to the horizon, ground with contact and cast shadows, grade scene and character toward each other, bridge the silhouette with light wrap and atmosphere, then unify with grain and depth of field. Includes the physics behind each step, a bilingual glossary, exact GIMP 3.x operations, and optional GIMP MCP calls. Use for 溶图, 二次元人物合成, blending a character PNG into a photo, or when a cutout looks pasted on."
license: MIT
compatibility: "GIMP 3.x for the named operations; the optional GIMP MCP server drives the same edits from an agent. Any raster editor with layer masks, blend modes, curves, and Gaussian blur can follow the pipeline."
metadata:
  version: 0.2.2
  owner: harukizmoe
  source: https://github.com/harukizmoe/moe-skills
---

# Composite an anime character into a photograph

The character's lighting is already painted. Line art cannot be relit without
repainting the face. So the work is not "light the character". The work is to make
**the scene agree with the character**, then connect the character to the scene with
shadow, edge light, and atmosphere.

Five things make a composite fail: **geometry, ground, colour, edge, texture**.
Fix them in that order. Fixing colour before the horizon is right wastes the
grade; adding grain before the edge is clean hides the seam instead of removing it.

## What "it looks real" decomposes into

| Check | What must agree | Fails as |
| --- | --- | --- |
| Light direction | key-light side of the character = key-light side of the scene | sticker, two suns |
| Light colour | character highlights/shadows near the scene's sampled colours | blue character in golden-hour sun |
| Ground contact | feet touch the ground plane, with a shadow the scene's own shadows predict | floating, pasted |
| Silhouette | no light fringe, no hard 1 px cut, edges pick up scene light | cutout halo |
| Texture | same grain, same sharpness, same contrast range | collage of two images |
| Scale and camera | horizon crosses the figure at the camera's height, size matches nearby objects | miniature or giant |

## Pipeline

Do the passes in order. Each pass has a check before the next one starts.

| Pass | Answers | Check before moving on |
| --- | --- | --- |
| 0 Read the scene | where is the light, what colour, where is the camera | write the six readings down |
| 1 Prepare the character | is the alpha clean, is the resolution final | zoom 200% on the silhouette |
| 2 Place | does the character occupy the right part of the ground plane | squint: does the figure belong in the frame |
| 3 Ground | what does the character do to the ground | shadow direction, length, and blur match a real shadow in the photo |
| 4 Match colour | which way does the light travel through the images | Threshold: no pixel brighter than the light source |
| 5 Bridge the edge | what light lands on the silhouette | zoom 200%: no fringe, no dark outline |
| 6 Unify texture | what camera took this | at 100%: grain and sharpness indistinguishable |
| 7 Verify | can a stranger find the fake in one second | run the checklist at the end |

## Pass 0: read the scene before touching the character

When the frame is still a choice, pick the character first: a pose that touches the
world (sitting, leaning, a hand on a railing) gives pass 3 something to work with.
Then shoot, find, or generate a plate whose light matches that pose. A pose floating
in mid-air costs more than any grade can fix.

Six readings. Write them down; every later decision references them.

1. **Key-light azimuth.** Which side do the photo's cast shadows fall away from?
   That is the sun/lamp direction. A shadow falling left means the light is on the right.
2. **Key-light elevation.** Shadow length ÷ object height = cot(elevation).
   Shadow as long as the object → about 45°. Twice as long → about 27°.
3. **Light quality.** Hard-edged shadow = small/direct light (sun, flash). Soft or
   absent shadow = overcast or large source. Overcast scenes have no cast shadow;
   do not invent one.
4. **Colour of light and of shadow.** Sample the photo's brightest neutral and its
   shadow. Warm highlight + cool shadow = golden hour. Blue highlight + neutral
   shadow = overcast. These two samples are the grade targets.
5. **Camera height = horizon line.** The horizon is the camera's eye level. Find it
   from parallel ground lines, a road, a building's verticals, or the water line. A
   low horizon usually means the camera looks up; a high horizon usually means it
   looks down.
6. **Texture and depth.** Grain size, sharpness, and how fast focus falls off behind
   the subject. These are copied in pass 6, not guessed.

Also note any **bright source behind the character** (sun disc, window, sky). That
source is what makes pass 5 cheap and convincing.

## Pass 1: prepare the character

- Work at final size. Downscale the art once, to the size it will occupy in the
  composite, with a good resampler (Lanczos). Scaling after grading re-softens the
  lines and undoes the edge work.
- Check the alpha at 200%. Two fringes exist. A **light fringe** comes from a white
  or bright background; `Colors > Color to Alpha` against that colour fixes it. A
  **dark fringe** comes from a black background, and the same trick leaves a dirty
  outline; rebuild the edge colour instead, painting the 1 to 2 px boundary with
  colours sampled from the character.
- Do not shrink every edge. Hair, fur, and thin props live in semi-transparent
  pixels; a uniform 1 to 2 px erode deletes them. Keep the soft edge where it is
  and fix only the hard body edge. This is the edge/core split: one matte for the
  solid core, one for the soft edge.
- If the character is a screenshot on a solid background, extract with the Paths
  tool or Foreground Select, not a single fuzzy-select click. Hair and thin props
  need the path.

## Pass 2: place and scale

- The horizon crosses the character at **the camera's height**. Eyes on the horizon
  means an eye-level camera; waist on the horizon means a lower camera and a figure
  seen slightly from below. Place the figure so that crossing lands at that height.
- Scale from a known object, not from feel: a door, a car, a person, a railing.
  An adult is about 1.7 m; use the object to convert the photo's pixels to metres.
- Stand the figure on the **ground plane**, not on the frame bottom. Find where the
  ground meets the character's feet using the photo's perspective lines.
- Layer order is part of placement. Cut the plate's own foreground occluders
  (railing, grass, chair back, table edge) onto a layer above the character, so the
  world passes in front of the figure. They are blurred in pass 6, never left sharp.
- Do not warp the face to force perspective. Anime art is drawn near eye level. If
  the scene is a strong low or high angle, pick a different scene.
- **Mirror the character** (`Layer > Transform > Flip Horizontally`) when the
  painted highlight side disagrees with the scene's key light. A mirrored character
  is unrecognizable as mirrored; a wrongly lit one is instantly wrong. Check
  one-sided props and hair first; when they carry identity, change the scene
  instead.

## Pass 3: ground the character

This is the single largest "pasted" tell.

- **Harvest before you draw.** If the anime frame came with a painted shadow, cut
  it out with the character. If the source shadow sits on white, duplicate the
  layer, set blend mode `Darken`, then use `Colors > Curves` to map the white point
  left until near-white becomes pure white and disappears. That shadow is already
  shaped and blurred correctly.
- **Contact shadow**: darkest at the contact point, softer outward, following the
  shape of the foot or object. A soft brush on a Multiply layer does this better
  than an ellipse; the ellipse is only the starting block. Width about a third of
  the figure's height, blur 2 to 4 percent. Colour from the scene's shadows, never
  pure black.
- **Cast shadow**: length = figure height × cot(key elevation). Direction from
  pass 0. Opacity falls off away from the contact, 30 to 50 percent near the feet.
- **Shadow value follows the surface**: a shadow is about half the local value. A
  white wall (V100) falls to about V50, a mid-grey (V50) to about V25. This is a
  better target than a fixed opacity.
- **Shadow blur is a second, independent match.** Direction and length can be right
  and the shadow still reads false because the plate's shadows are sharper or
  softer. Match the plate's own shadow edges, and keep the blur growing with
  distance from the contact.
- **Ambient occlusion**: darken where the body meets itself or the ground (under
  shoes, behind legs). Multiply, small radius.
- **Bounce and spill**: add light from a bright neighbour on the shadow side
  (`Screen` 10 to 15 percent, in that neighbour's colour), and paint that colour
  onto the character's surfaces facing the neighbour: green on shoe sides near
  grass, warm on cloth near a wall.
- **Ground interaction**: put one real element in front of the feet. A blade of
  grass, a stone, a step edge, a splash. Clone it from the photo or paint it. This
  breaks the silhouette at the ground line and does more than any shadow.
- On water, snow, or wet ground, add a faint vertical reflection: duplicate the
  character, flip vertically, squash, blur, 10 to 25 percent opacity.

## Pass 4: match colour

Match two axes separately, or the grade fights itself.

**Luminance first.** The character's darkest and brightest areas must sit inside the
scene's range. Measure with `Colors > Threshold`: drag until the scene's light
source goes black. Nothing on the character may still be white; a highlight
brighter than the light that made it is impossible. Correct with `Colors > Levels`
on a duplicate of the character set to `Luminosity` mode, so colour is untouched.

**Colour second, one anchor.** Grade the scene's lit colour toward the character's
painted light. Grading both toward each other muddies both.

1. Sample the character's lit skin and lit cloth. Note hue and value.
2. On the background: `Colors > Curves` per channel, or `Colors > Color Balance`,
   until the scene's lit surfaces move toward the character's light colour. Small
   moves; the photo must stay plausible.
3. On the character: `Colors > Hue-Saturation` to pull saturation down 5 to 15
   percent. Photos are less saturated than cel art.
4. Add a **scene-light veil**: a solid layer of the scene's average light colour,
   blend mode `Soft Light` or `Overlay`, 3 to 8 percent opacity, over the character.
   On a colourful plate, use the plate instead: duplicate the blurred background,
   mask it with the character's alpha, blend `Color` at 15 to 25 percent.
5. **Local relight is allowed.** Do not repaint the line art, but a 50 percent grey
   layer masked to the character, in `Overlay` mode, with low-opacity Dodge/Burn
   (`Shift+D`) along the key direction restores the lit and shadow sides a global
   grade flattened. Shading, not redrawing.
   - **Put the key on the side the art is already lit from.** Sample the jacket and
     hair on both sides before adding a light. A key opposite the painted light
     cancels the art's own shadows and reads flat even when the layer is strong. If
     the scene's light is on the other side, mirror the character (pass 2) instead
     of lighting against its forms.
   - **A feathered mask needs a solid core.** An ellipse narrower than twice its
     feather has no fully opaque centre, so the layer lands at a fraction of its
     set opacity. Fill the selection solid, then blur the layer; check the layer
     alpha at the lit and shadow points, not just the layer opacity.
6. Keep the character's own shadow shapes. If the grade flattens the painted
   shading, back off.

Check: desaturate the composite (`Colors > Desaturate…`, Luminance). The figure's
value range must sit inside the scene's, not brighter or darker as a whole.

## Pass 5: bridge the silhouette

Edges are where the eye checks whether two images are one.

- **Light wrap**: the light must straddle the silhouette, not just sit inside it.
  Duplicate the background. Select the character's alpha, `Select > Grow` 2 px,
  invert and delete, so only the plate inside that grown silhouette remains. Select
  the alpha again, `Select > Shrink` 5 px, delete the inside; what remains crosses
  the edge. Blur it 4 px at a 1k-wide image (scale with resolution), blend `Screen`
  for a bright scene or `Soft Light` for a dark one, 10 to 25 percent opacity. Mask
  it off flat front planes (chest, front of skirt) and keep it on shoulders, hair
  tips, and top edges.
- **Rim light**: on the key side, a 2 to 4 px bright edge in the scene's key colour,
  blurred 1 px, `Screen` 30 to 60 percent. Build it from the alpha
  (`Layer > Transparency > Alpha to Selection`, then `Select > Border`), so it
  follows the real silhouette.
- **Atmosphere**: at portrait distances real haze is almost zero. A veil on the
  figure is backlight scatter or flare, not atmospheric perspective. Keep the
  gradient behind the figure, of the scene's haze or sky colour, 5 to 15 percent,
  stronger near bright sources.
- **Bloom**: when a bright source is behind the character, duplicate that source,
  blur it wide, `Screen`, and let it spill over the silhouette. A few percent is
  enough to fuse the edges.

Check at 200%: no light halo, no black sticker outline, and the edge colour comes
from the scene, not from the character's old background.

## Pass 6: unify texture

This is the camera chain. Apply it in order, and apply the lens parts to the
character before it merges with the plate.

1. **Distortion**: a flat cutout has none, so a figure near the frame edge of a wide
   shot bends wrong. Apply the plate's distortion to the character layer
   (`Filters > Distorts > Lens Distortion…`), matching the plate's curved verticals.
2. **Depth of field, both directions**: blur what is behind the character and the
   foreground occluders from pass 2. A sharp foreground leaf is a classic tell.
   Drive the falloff with a gradient mask or a depth ramp; leave the figure sharp.
3. **Chromatic aberration and vignette**: optional, on the element and on the
   frame, at about 0.02 dispersion and 2 to 4 percent. Keep both under 0.05.
4. **Grain**: sample it from a flat patch of the plate (sky, wall, shadow) and
   overlay it rather than inventing it: 2 to 4 percent, blacks protected so
   shadows stay clean. Phone photos smear noise; DSLRs keep fine grain. Match the
   camera, not a number.
5. **One final camera pass**: after merging, one small global correction (contrast,
   colour temperature, grain) makes both images come from one camera. This hides
   the seam no local fix can.
   - Grade the flattened frame once. Masks may correct a residual mismatch; they
     must not carry a second LUT or split tone just for the character.
   - Set one black and white point for the frame (overcast: black 10–20, white
     240–248, gentle S). Check that the character is neither darker than the
     plate's shadows nor brighter than its sky.
   - Match the weather. On an overcast plate do not invent a warm sun: warm the
     highlights and skin only, at a fraction of a sunny grade. A directional warm
     gradient strong enough to read as sunlight is a different scene.
   - Vignette and grain go last, over everything. Keep clipping for light sources
     and speculars; well under 1 percent of pixels at 255 is a useful ceiling.

- **Sharpness**: the character should be as sharp as the photo's focal plane. Do
  not sharpen the art; if the figure is meant to be mid-distance, blur it 0.3 to
  0.8 px and drop micro-contrast slightly.
- **Line weight**: lines that read as 2 px at 100% are too heavy in a wide shot.
  Reducing the final scale, not blurring, is the correct fix.

## Pass 7: verify

Run all of them. A composite that passes five and fails one still reads as fake.

- **Squint test**: blur your eyes until detail disappears. The figure's value mass
  must sit in the scene's value structure.
- **Grayscale test**: `Colors > Desaturate`. Check range, not hue.
- **Ceiling test**: `Colors > Threshold` until the light source is black. A white
  pixel left on the character means it out-shines the light that made it.
- **Spill test**: look for the neighbour colours on the character, green on shoes
  near grass, warm on cloth near a wall. None means the figure is isolated; the
  wrong colour means it is tinted.
- **Flip test**: flip the whole image horizontally. Wrong-side lighting and
  unbalanced shadows become obvious.
- **Shadow test**: compare the character's cast shadow with a real shadow in the
  photo. Same direction, plausible length, same softness.
- **Edge test**: zoom 200% along the silhouette, especially hair and feet. No
  fringe, no halo, no hard cut.
- **Stranger test**: show it for one second. If the eye goes to the character's
  outline, returns to pass 2 or 5.

## Failure diagnosis

| Symptom | Cause | Fix |
| --- | --- | --- |
| Looks like a sticker | no contact shadow, no light wrap, hard edge | pass 3 and pass 5 |
| Floats above the ground | horizon or ground line wrong, shadow detached | pass 2, then redo contact shadow |
| Light halo around hair | light fringe from the source background | pass 1: Color to Alpha, or rebuild the edge |
| Dark outline on the cutout | dark fringe, then a uniform erode | pass 1: edge/core split, repaint the boundary |
| Shadow direction right, still fake | shadow blur softer or sharper than the plate | pass 3: match the plate's shadow edges |
| Character glows, highlight clips | no luminance ceiling | pass 4: Threshold, Levels in Luminosity |
| Too saturated, cartoonish | cel art saturation left untouched | pass 4: Hue-Saturation 5 to 15 percent down, scene veil |
| Two different suns | character's painted highlight side contradicts the scene | mirror the character, or change the scene |
| Too sharp against the background | no depth of field, no grain | pass 6 |
| Foreground leaf looks pasted | near field left sharp | pass 6: bidirectional defocus |
| Figure at the frame edge bends wrong | flat cutout carries no lens distortion | pass 6: Lens Distortion |
| Grey veil over everything | atmosphere applied evenly, or grade too strong | keep haze behind the figure, halve the opacity |
| Feet sink into grass or water | silhouette not broken by a foreground element | pass 3: ground interaction |

## Start values

Starting points, not rules. Adjust against the checks, not against taste.

| Setting | Start | Range |
| --- | --- | --- |
| Shadow value | half the local value | V100 to V50, V50 to V25 |
| Contact shadow blur | 3% of figure height | 2 to 4% |
| Cast shadow opacity | 40% | 30 to 50% |
| Light wrap opacity | 15% | 10 to 25% |
| Light wrap blur | 4 px at 1k width | scale with resolution |
| Rim light | 40% | 30 to 60% |
| Scene veil | 5% | 3 to 8% |
| Plate in Color mode over the figure | 20% | 15 to 25% |
| Bounce light | 12% | 10 to 15% |
| Character saturation cut | 10% | 5 to 15% |
| Grain | 3%, sampled from the plate | 2 to 4% |
| Lens distortion | match the plate | under 0.05 |

## Terms

| Term | 中文 | Meaning here |
| --- | --- | --- |
| Alpha / matte | 透明通道 / 遮罩 | Which pixels are the character; the matte is its shape |
| Layer mask | 图层蒙版 | Non-destructive alpha painted in grey |
| Blend mode | 混合模式 | How a layer combines with what is under it |
| Multiply | 正片叠底 | Darkens; physically a shadow or a filter |
| Screen | 滤色 | Lightens; physically light adding to light |
| Soft light / overlay | 柔光 / 叠加 | Gentle contrast and colour push |
| Contact shadow | 接触阴影 | The small dark area where the object touches the ground |
| Cast shadow | 投影 | The shadow the light throws onto the ground or a wall |
| Ambient occlusion | 环境光遮蔽 | Darkening in creases and contact areas |
| Light wrap | 环境光包裹 | Scene light bleeding around the silhouette |
| Rim light | 轮廓光 | A thin bright edge on the lit side |
| Key light | 主光 | The dominant light source |
| Atmospheric perspective | 空气透视 | Distance haze lowering contrast and saturation |
| Bloom | 泛光 | Bright areas spilling light into their surroundings |
| Depth of field | 景深 | Sharpness falling off in front of and behind the focus plane |
| Grain | 颗粒 | Sensor or film noise |
| Chromatic aberration | 色差 | Colour fringing at high-contrast edges |
| Colour temperature | 色温 | Blue (cool) to orange (warm) cast of the light |
| Curves / Levels | 曲线 / 色阶 | Remap tones, per channel for colour |
| Feather | 羽化 | Soften a selection edge |
| Fringe | 边缘杂色 | Leftover background colour on the cutout edge |
| Horizon line | 地平线 | The camera's eye level in the frame |
| Value | 明度 | Lightness of a tone, independent of hue |
| Occlusion | 遮挡 | A foreground object passing over the figure |
| Colour spill | 颜色溢出 | Neighbour colour bouncing onto the figure |
| Lens distortion | 镜头畸变 | Straight lines bending near the frame edge |
| Dodge / burn | 减淡 / 加深 | Lighten or darken locally while keeping texture |

## GIMP 3.x operations

| Action | Menu |
| --- | --- |
| Add alpha to a layer | `Layer > Transparency > Add Alpha Channel` |
| Add a layer mask | `Layer > Mask > Add Layer Masks…` (white = visible) |
| Select the layer's alpha | `Layer > Transparency > Alpha to Selection` |
| Remove a light fringe | `Colors > Color to Alpha` |
| Cut out a character | Paths tool (`B`); `Tools > Selection Tools > Foreground Select` for soft edges |
| Feather, grow, shrink, border | `Select > Feather`, `Select > Grow`, `Select > Shrink`, `Select > Border` |
| Tone curves | `Colors > Curves` |
| Black and white points | `Colors > Levels` |
| Colour balance | `Colors > Color Balance` |
| Saturation | `Colors > Hue-Saturation` |
| Colour temperature | `Colors > Color Temperature` |
| Measure tonal ceiling | `Colors > Threshold…` |
| Desaturate | `Colors > Desaturate…` (choose Luminance) |
| Gaussian blur | `Filters > Blur > Gaussian Blur` |
| Lens blur (depth of field) | `Filters > Blur > Lens Blur` |
| Lens distortion | `Filters > Distorts > Lens Distortion…` |
| Drop shadow | `Filters > Light and Shadow > Drop Shadow` |
| Bloom | `Filters > Light and Shadow > Bloom` |
| Vignette | `Filters > Light and Shadow > Vignette` |
| Noise | `Filters > Noise > RGB Noise` |
| Sharpen (Unsharp Mask) | `Filters > Enhance > Sharpen (Unsharp Mask)…` |
| Dodge / burn | `Tools > Paint Tools > Dodge / Burn` (`Shift+D`) |
| Merge visible to a new layer | `Layer > New from Visible` |
| Flip a layer | `Layer > Transform > Flip Horizontally` |
| Export | `File > Export As` |

## Driving GIMP from an agent (optional)

The GIMP MCP server can do parts of passes 3 to 6. It cannot judge a composite;
you still run pass 7 with `get_image_bitmap` and your own eyes.

Recommended sequence:

1. `open_image` the backplate.
2. `open_image_as_layer` the character. Pre-size the PNG in pass 1 and open it
   with `scale="none"`; the server has no general layer transform, only the import
   scale (`none`, `fit`, `canvas`) and `offset_x` / `offset_y`.
3. Ground the figure. `create_layer` a transparent layer (it becomes active), then
   `select_ellipse` at the feet with `--feather`, `fill_selection` a sampled shadow
   colour, `set_layer_properties` with `blend_mode="MULTIPLY"` and `opacity=50`,
   then `add_filter` `"gegl:gaussian-blur"` with `std-dev-x` and `std-dev-y` about
   3 percent of the figure's height. Verified end to end against GIMP 3.2.8.
4. Match colour with `add_filter` (`"gegl:levels"`, `"gegl:color-temperature"`,
   `"gegl:hue-chroma"`) on the character layer. Live filters stay editable; tune
   with `edit_filter`, then `merge_filters` when the values are settled.
5. Grain last, on a merged copy: `Layer > New from Visible` in the GIMP UI. Overlay
   a flat patch sampled from the plate; when there is none, `add_filter`
   `"gegl:noise-rgb"` at `opacity=3` on that layer.
6. `export_image`, then `get_image_bitmap` for the checks.

MCP limits, stated plainly:

- Layer masks are not exposed as a tool, and neither is a layer transform beyond
  the import scale. Keep the composite as layers and finish mask work in GIMP's UI.
- Merging visible layers has no tool. Use `Layer > New from Visible` in the UI.
- Warping a face to fix perspective is never acceptable. Change the scene instead.

## If AI does part of the work

Three rules decide where a model helps.

- **Let AI make the plate, not the character.** Ask for the empty scene only: key
  light from the character's painted highlight side, colour temperature in range,
  an eye-level camera, ground where the feet land. Never ask a model to blend the
  character in; it redraws geometry and identity.
- **A relight pass on a finished comp can work.** Place, scale, and mask by hand,
  flatten, then ask for one change only: adjust the character's light and shadow to
  the background's logic, do not touch the background, preserve face, hair, clothes,
  expression. One change per pass. Anime references drift, so re-anchor to the
  first reference, not the latest output.
- **Keep native resolution.** Generative patches cap near 1000 px and go soft above
  it. Comp at native size, upscale last.

AI pixels arrive too clean. Match the black point, drop local contrast and
saturation before grain, and graft texture instead of generating another pass.

## Sources

- akarin, blending an anime girl into a realistic photo, the Chinese 2.5D
  workflow: https://akarin.dev/2025/08/04/blend-anime-girl-into-realistic-photo/
- 杰视帮, PS 素材合成, grayscale black-point match before colour:
  https://www.shejidaren.com/ps-su-cai-he-cheng.html
- psdbox, six light types for composites (站酷 translation):
  https://www.zcool.com.cn/article/ZNjc3ODQ=.html
- PHLEARN, matching lighting with Threshold and clipped Levels:
  https://phlearn.com/tutorial/match-lighting-any-composite
- Photoshop Training Channel, light wraps from a straddling band:
  https://photoshoptrainingchannel.com/how-to-create-light-wraps-in-photoshop/
- Fstoppers, bidirectional depth of field:
  https://fstoppers.com/composite/how-create-depth-field-photoshop-530039
- IC-Light, relighting a foreground against a background condition:
  https://github.com/lllyasviel/IC-Light
- 云舒, extracting a real shadow with Darken and a white point:
  https://www.shephe.com/tutorial/photoshop-composite-natural-shadow/
