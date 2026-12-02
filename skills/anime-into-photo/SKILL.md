---
name: anime-into-photo
description: "Composite a 2D anime character into a photographed real-world scene so it reads as standing there: read the scene's light and camera, place to the horizon, ground with contact and cast shadows, grade scene and character toward each other, bridge the silhouette with light wrap and atmosphere, then unify with grain and depth of field. Includes the physics behind each step, a bilingual glossary, exact GIMP 3.x operations, and optional GIMP MCP calls. Use for 溶图, 二次元人物合成, blending a character PNG into a photo, or when a cutout looks pasted on."
license: MIT
compatibility: "GIMP 3.x for the named operations; the optional GIMP MCP server drives the same edits from an agent. Any raster editor with layer masks, blend modes, curves, and Gaussian blur can follow the pipeline."
metadata:
  version: 0.1.0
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
| 3 Ground | what does the character do to the ground | shadow direction matches a real shadow in the photo |
| 4 Match colour | which way does the light travel through the images | grayscale: figure sits inside the scene's value range |
| 5 Bridge the edge | what light lands on the silhouette | zoom 200%: no fringe, no dark outline |
| 6 Unify texture | what camera took this | at 100%: grain and sharpness indistinguishable |
| 7 Verify | can a stranger find the fake in one second | run the checklist at the end |

## Pass 0: read the scene before touching the character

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
- Check the alpha at 200%. Anime PNGs commonly carry a **light fringe** from a white
  or coloured background. On a dark scene that fringe becomes a halo.
- Remove the fringe before compositing: `Colors > Color to Alpha` against the fringe
  colour, or shrink the mask 1 to 2 px and feather 0.5 to 1 px. Keep the line art;
  do not erode it away.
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
- Do not warp the face to force perspective. Anime art is drawn near eye level. If
  the scene is a strong low or high angle, pick a different scene.
- **Mirror the character** (`Layer > Transform > Flip Horizontally`) when the
  painted highlight side disagrees with the scene's key light. A mirrored character
  is unrecognizable as mirrored; a wrongly lit one is instantly wrong. Check
  one-sided props and hair first; when they carry identity, change the scene
  instead.

## Pass 3: ground the character

This is the single largest "pasted" tell.

- **Contact shadow**: a small, dark, soft ellipse under the feet. Width about a
  third of the figure's height, height about a tenth, blur 2 to 4 percent of the
  figure's height. Multiply, 40 to 70 percent opacity, colour sampled from the
  scene's own shadows (not pure black).
- **Cast shadow**: length = figure height × cot(key elevation). Direction from
  pass 0. Blur grows with distance from the feet because the shadow softens. Opacity
  falls off away from the contact, 30 to 50 percent near the feet.
- **Ambient occlusion**: darken where the body meets itself or the ground (under
  shoes, behind legs). Multiply, small radius.
- **Ground interaction**: put one real element in front of the feet. A blade of
  grass, a stone, a step edge, a splash. Clone it from the photo or paint it. This
  breaks the silhouette at the ground line and does more than any shadow.
- On water, snow, or wet ground, add a faint vertical reflection: duplicate the
  character, flip vertically, squash, blur, 10 to 25 percent opacity.

## Pass 4: match colour

One anchor only: **grade the scene to the character's painted light, then apply one
gentle global grade to the character**. Grading both toward each other muddies both.

1. Sample the character's lit skin and lit cloth. Note hue and value.
2. On the background: `Colors > Curves` per channel, or `Colors > Color Balance`,
   until the scene's lit surfaces move toward the character's light colour. Small
   moves; the photo must stay plausible.
3. On the character: one `Colors > Levels` per channel to fit the character's black
   point and white point inside the scene's range, plus `Colors > Hue-Saturation`
   to pull saturation down 5 to 15 percent. Photos are less saturated than cel art.
4. Add a **scene-light veil**: a solid layer of the scene's average light colour,
   blend mode `Soft Light` or `Overlay`, 3 to 8 percent opacity, over the character.
   This puts the scene's light colour into every pixel without painting.
5. Keep the character's own shadow shapes. If the grade flattens the painted
   shading, back off.

Check: desaturate the composite (`Colors > Desaturate…`, Luminance). The figure's
value range must sit inside the scene's, not brighter or darker as a whole.

## Pass 5: bridge the silhouette

Edges are where the eye checks whether two images are one.

- **Light wrap**: duplicate the background, Gaussian blur 10 to 20 px, clip it to
  the character's alpha, blend `Screen` or `Soft Light`, 10 to 25 percent. This is
  physically what happens: a bright scene bleeds around a silhouette.
- **Rim light**: on the key side, a 2 to 4 px bright edge in the scene's key colour,
  blurred 1 px, `Screen` 30 to 60 percent. Build it from the alpha
  (`Layer > Transparency > Alpha to Selection`, then `Select > Border`), so it
  follows the real silhouette.
- **Atmosphere**: a gradient of the scene's haze or sky colour, 5 to 15 percent,
  stronger near the background and near bright sources. Do not veil the character
  evenly; distance haze belongs behind it.
- **Bloom**: when a bright source is behind the character, duplicate that source,
  blur it wide, `Screen`, and let it spill over the silhouette. A few percent is
  enough to fuse the edges.

Check at 200%: no light halo, no black sticker outline, and the edge colour comes
from the scene, not from the character's old background.

## Pass 6: unify texture

The last pass makes both images come from one camera.

- **Grain**: merge to a new layer (`Layer > New from Visible`), add
  `Filters > Noise > RGB Noise`, 2 to 4 percent, or overlay a real grain texture at
  low opacity. Match the photo's grain size, not its strength alone.
- **Sharpness**: the character should be as sharp as the photo's focal plane. If
  the background is blurred, leave the character sharp; do not sharpen the art.
  If the character is meant to be mid-distance, blur it 0.3 to 0.8 px and drop
  micro-contrast slightly.
- **Depth of field**: blur only what is behind the character. Ground immediately
  behind the feet may need a small blur to sit behind the figure.
- **Line weight at distance**: lines that read as 2 px at 100% are too heavy in a
  wide shot. Reducing the final scale, not blurring, is the correct fix.
- Chromatic aberration and lens vignette are optional. Apply them after the
  composite, on the merged image, at 1 px or 2 to 4 percent. Skip both if unsure.

## Pass 7: verify

Run all six. A composite that passes five and fails one still reads as fake.

- **Squint test**: blur your eyes until detail disappears. The figure's value mass
  must sit in the scene's value structure.
- **Grayscale test**: `Colors > Desaturate`. Check range, not hue.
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
| Light halo around hair | light fringe from the source background | pass 1: Color to Alpha, shrink and feather the mask |
| Too saturated, cartoonish | cel art saturation left untouched | pass 4: Hue-Saturation 5 to 15 percent down, scene veil |
| Two different suns | character's painted highlight side contradicts the scene | mirror the character, or change the scene |
| Too sharp against the background | no depth of field, no grain | pass 6 |
| Grey veil over everything | atmosphere applied evenly, or grade too strong | keep haze behind the figure, halve the opacity |
| Feet sink into grass or water | silhouette not broken by a foreground element | pass 3: ground interaction |

## Start values

Starting points, not rules. Adjust against the checks, not against taste.

| Setting | Start | Range |
| --- | --- | --- |
| Contact shadow opacity | 50% | 40 to 70% |
| Contact shadow blur | 3% of figure height | 2 to 4% |
| Cast shadow opacity | 40% | 30 to 50% |
| Light wrap | 15% | 10 to 25% |
| Rim light | 40% | 30 to 60% |
| Scene veil | 5% | 3 to 8% |
| Character saturation cut | 10% | 5 to 15% |
| Atmosphere | 8% | 5 to 15% |
| Grain | 3% | 2 to 4% |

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
| Desaturate | `Colors > Desaturate…` (choose Luminance) |
| Gaussian blur | `Filters > Blur > Gaussian Blur` |
| Lens blur (depth of field) | `Filters > Blur > Lens Blur` |
| Drop shadow | `Filters > Light and Shadow > Drop Shadow` |
| Bloom | `Filters > Light and Shadow > Bloom` |
| Vignette | `Filters > Light and Shadow > Vignette` |
| Noise | `Filters > Noise > RGB Noise` |
| Sharpen (Unsharp Mask) | `Filters > Enhance > Sharpen (Unsharp Mask)…` |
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
5. Grain last, on a merged copy: `Layer > New from Visible` in the GIMP UI, then
   `add_filter` `"gegl:noise-rgb"` with `opacity=3` on that layer.
6. `export_image`, then `get_image_bitmap` for the checks.

MCP limits, stated plainly:

- Layer masks are not exposed as a tool, and neither is a layer transform beyond
  the import scale. Keep the composite as layers and finish mask work in GIMP's UI.
- Merging visible layers has no tool. Use `Layer > New from Visible` in the UI.
- Warping a face to fix perspective is never acceptable. Change the scene instead.

## If the scene is the thing that must change

Choosing or generating the backplate is often cheaper than compositing into a
mismatched one. Requirements for a backplate: key light from the character's
painted highlight side, colour temperature within the character's range, an
eye-level camera, and a ground plane where the feet will land. Ask an image
model for the **empty scene only** with those properties. Never ask a model to blend
the character in: it redraws the character, and identity and line art drift.
