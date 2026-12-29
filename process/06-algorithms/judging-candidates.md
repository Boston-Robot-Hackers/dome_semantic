---
system: "Inputs: the Candidates of one Depth Image with their depth pixels, that Depth Image, the color image taken with it, and a trained classifier. Outputs: a Verdict and score per Candidate, and the accepted Candidates."
version: 1
last_update: 2026-12-29
---

# Judging Candidates

*Version 1. Last updated 2026-12-29.*

## Abstract

The *Proposer* of *Proposing Candidates from a Depth Image* reports every
compact shape that rises from the floor as a *Candidate*, so chair legs,
rug edges and pieces of furniture are reported as readily as
free-standing objects. Size and shape in depth do not separate them well:
what marks an object is what it looks like. This Mechanism judges each
Candidate *object* or not from one color image, before the Candidate is
placed on the map.

**Approach.** The Candidate's depth pixels, grown by a 5 cm *Ring* of
their surroundings, are carried onto the color image of the same moment.
The pixels inside are cut out as a small image, the *Tile*, with
everything else gray. A small neural network trained on labeled Tiles
scores it, and a Candidate is accepted at 0.5 or more. The filter is
strict: a Candidate that the color camera does not show is not placed
either.

**Inputs and outputs.** The inputs are the
[Candidates](#candidate) of one [Depth Image](#depth-image) with their
pixels, from the Proposer; that [Depth Image](#depth-image) and its
[Intrinsics](#intrinsics); the color image taken at the same moment, with
its own, from the camera; and the classifier's file. The outputs are a
[Verdict](#verdict) and score per [Candidate](#candidate), kept with the
record of the run, and the accepted [Candidates](#candidate), which the
Placement stage of *Placing Sightings on the Map* puts on the map. The
scores are also used by *Naming Objects* to choose which views of an
object to name. *Label-Free Discovery: Overview*, the overview, shows how
the Mechanisms connect.

## The stages

```mermaid
flowchart LR
    C[Clusters] --> O[1 · Outline]
    D[Depth Image] --> O
    O --> T[2 · Tile]
    I[Color image] --> T
    T --> J[3 · Judge]
    M[(Classifier)] --> J
    J -->|accepted| P[Placement]
    J -->|Verdicts| R[(Run record)]
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| 1. Outline | one Cluster; the Depth Image | an Outline: Mask and Ring in depth pixels | the Cluster's pixels index this Depth Image; the focal length is that of this image size |
| 2. Tile | Outlines; the color image; both Intrinsics | a Tile per Candidate that is shown | the two images are of the same moment, from one viewpoint, and agree within about 20 pixels |
| 3. Judge | Tiles; the classifier | a Verdict and score per Candidate; the accepted Candidates | Tiles are prepared as the training Tiles were; the kinds of object resemble those labeled |

**Data structure: <a id="depth-image" class="def">Depth Image</a>**

One image from the depth camera, an input. The code has no class for it;
its two values travel together.

| Field | Kind | Holds |
|---|---|---|
| `depth_mm` | array (360, 640), mm | distance along the lens axis at each pixel, as the camera sent it; 0 where there is no reading |
| `intrinsics` | [Intrinsics](#intrinsics), pixels | the lens numbers of this image |

**Data structure: <a id="intrinsics" class="def">Intrinsics</a>**

The pinhole numbers of one image (`Intrinsics`), an input for each of the
two images. The values are those of `room2`.

| Field | Kind | Holds |
|---|---|---|
| `fx_px`, `fy_px` | two scalars, pixels | focal lengths: 457.7 for the depth image, 651.0 for the color image |
| `cx_px`, `cy_px` | two scalars, pixels | where the lens axis meets the image (column, row): (321.0, 179.7) and (257.5, 255.6) |

**Data structure: <a id="cluster" class="def">Cluster</a>**

One [Candidate](#candidate) and the depth pixels it was made from
(`Cluster`), an input from the Proposer.

| Field | Kind | Holds |
|---|---|---|
| `candidate` | [Candidate](#candidate) | the shape measured from the pixels |
| `rows`, `cols` | two arrays (N,), pixels | the row and column of each of its N depth pixels |

**Data structure: <a id="candidate" class="def">Candidate</a>**

One compact shape standing on the floor (`Candidate`), relative to the
robot. This Mechanism reads three fields; the rest pass on unchanged.

| Field | Kind | Holds |
|---|---|---|
| `x_m`, `y_m` | two scalars, m | center on the floor: ahead of the robot, and left |
| `range_m` | scalar, m | distance from the robot's center, along the floor |

## Stage 1: the Outline

### The idea

A classifier shown only an object's own pixels cannot tell a whole object
from a piece cut out of something larger; shown the whole box around it,
it sees neighbors and background. The Candidate is therefore shown with a
narrow band of its surroundings and nothing else. On 83 Tiles of `room2`
and `hard01`, a classifier on a pretrained network let through 2 of 65
non-objects from such masked Tiles and 6 from the plain box, finding 14
and 12 of the 18 objects.

The band, the *Ring*, has a fixed width in the room, not in the image, so
a near and a far Candidate are shown with the same amount of floor around
them: 46 pixels at 0.5 m, 11 at 2 m. The *Mask* is the Candidate's own
pixels with small gaps and holes filled. The Ring starts two pixels out
from the Mask, past the rim that the Proposer's depth-border filter
removes from an object seen against a farther background.

### The data structures

**Data structure: <a id="outline" class="def">Outline</a>**

The Mask and Ring of one [Cluster](#cluster) (`Outline`), in a window of
the [Depth Image](#depth-image) around it.

| Field | Kind | Holds |
|---|---|---|
| `top`, `left` | two scalars, pixels | the window's first row and column in the [Depth Image](#depth-image) |
| `ring` | array (window) of boolean | the Ring |
| `within` | array (window) of boolean | everything out to the Ring's outer edge: Mask, gap and Ring |

### The algorithms

**Algorithm 1. OUTLINE-OF.** Grow one [Cluster](#cluster)'s pixels into
its Ring (`tiles.py:111`).

- **Inputs:** *cluster*, a [Cluster](#cluster)
- **Inputs:** *depth_mm*, the [Depth Image](#depth-image), mm
- **Inputs:** *lens*, the [Intrinsics](#intrinsics) of the [Depth Image](#depth-image)
- **Outputs:** an [Outline](#outline)

1. *object_z_m* ← the median of *depth_mm* over the [Cluster](#cluster)'s
   pixels, / 1000
2. *ring_px* ← 0.05 m · *fx_px* / *object_z_m*, rounded, and at least 3
3. *top*, *left*, *bottom*, *right* ← the box of the pixels, widened by
   *ring_px* + 5 pixels on each side and held inside the image
4. *mask* ← the [Cluster](#cluster)'s pixels, in that window
5. *filled* ← *mask* with gaps closed (morphological closing, 3×3) and
   enclosed holes filled
6. *away_px* ← for each pixel of the window, its distance to the nearest
   pixel of *filled*
7. *within* ← the pixels with *away_px* ≤ 2 + *ring_px*
8. *ring* ← the pixels of *within* with *away_px* > 2
9. **return** *top*, *left*, *ring*, *within*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `RING_WIDTH_M`, the Ring's width | 0.05 m | set with the design of the Tile, before the classifier was tried; not tuned |
| `GAP_PX`, the gap between Mask and Ring | 2 pixels | about what the depth-border filter removes; not tuned |

### What it gets wrong on its own

- **A Candidate made of pieces is shown as pieces.** The Mask is whatever
  the Cluster holds; the table in the figure below comes out as three
  separate patches.
- **The Ring is a band in the image, not on the floor.** Whatever is
  behind the Candidate within 5 cm of its outline in the image is shown
  too, however far behind it stands.

## Stage 2: the Tile

### The idea

Depth and color share the camera's frame, so no distance is needed to
carry a pixel from one image to the other: a color pixel's row decides its
depth row, and its column its depth column, through the two sets of
[Intrinsics](#intrinsics).

The color image is narrower than the depth image, 43 degrees against 70:
it covers depth columns 140 to 499 of 640, and all 360 rows. A Candidate
is *shown* when at least 0.8 of its Ring falls where the color image can
see it. A Candidate that is not shown gets no Tile.

The Tile holds the color pixels that fall inside `within`, flat gray
elsewhere. It is cut to the box of those pixels, centered on a gray square
of 300 pixels and then reduced to 224. The two steps repeat how the
training Tiles were made.

### The data structures

**Data structure: <a id="colourframe" class="def">ColourFrame</a>**

The color image taken at the same moment as the
[Depth Image](#depth-image) (`ColourFrame`), an input. When none arrives
for a [Depth Image](#depth-image), there is no [ColourFrame](#colourframe).

| Field | Kind | Holds |
|---|---|---|
| `jpeg` | bytes | the image as the camera sent it |
| `intrinsics` | [Intrinsics](#intrinsics), pixels | the lens numbers of the color image |
| `image` | array (512, 512, 3), RGB | the decoded image, called *pixels* below |

**Data structure: <a id="colourmapping" class="def">ColourMapping</a>**

Which depth row and column lie on the same ray as each color row and
column (`ColourMapping`); made once per [Depth Image](#depth-image).

| Field | Kind | Holds |
|---|---|---|
| `depth_row_of`, `depth_col_of` | two arrays (512,), pixels | the depth row of each color row, and depth column of each color column |
| `is_row_inside`, `is_col_inside` | two arrays (512,) of boolean | whether that depth row or column exists |
| `is_row_seen`, `is_col_seen` | arrays (360,) and (640,) of boolean | whether any color pixel maps to each depth row or column |

**Data structure: <a id="tile" class="def">Tile</a>**

The image the classifier judges for one [Candidate](#candidate): an array
(224, 224, 3) of RGB bytes. The code has no class for it.

![A color image of room2 with two Candidates outlined, and their Tiles](img/judging-candidates-tiles-room2.png)

*One frame of `room2`. Left: the color image, with the outer edge of
`within` for two shown Candidates and for those not shown; other
Candidates are not drawn. Green: a small doll, 0.62 m away. Magenta:
pieces of a low table and the bags on it, one Candidate 0.68 m wide.
Orange: Candidates that are not shown, at the right, where the color image
ends. Right: the Tiles of the green and the magenta Candidate, as the
classifier receives them.*

In this frame the doll's Ring is 46 pixels wide and lies wholly in view.
Of the Candidates not shown, the shares of their Rings in view run from 0
to 0.62.

### The algorithms

**Algorithm 2. AXIS-MAPPING.** Map the pixels of one image axis, rows or
columns, from the color image to the depth image (`tiles.py:75`).

- **Inputs:** *colour_px*, *colour_centre*, *colour_focal*, the color
  image's length, center and focal length along the axis, pixels
- **Inputs:** *depth_px*, *depth_centre*, *depth_focal*, the same for the
  depth image
- **Outputs:** *depth_of*, *is_inside*, one entry per color index
- **Outputs:** *is_seen*, one entry per depth index

1. *offset* ← (each index from 0 to *colour_px* − 1, −
   *colour_centre*) / *colour_focal*
2. *depth_of* ← *depth_centre* + *depth_focal* · *offset*, rounded
3. *is_inside* ← 0 ≤ *depth_of* < *depth_px*
4. *is_seen* ← the depth indices that occur in *depth_of*
5. **return** *depth_of*, *is_inside*, *is_seen*

---

**Algorithm 3. COLOUR-MAPPING.** Build the
[ColourMapping](#colourmapping) of one pair of images (`tiles.py:89`).

- **Inputs:** *colour_shape*, *depth_shape*, the two images' rows and columns
- **Inputs:** *colour_lens*, *depth_lens*, their [Intrinsics](#intrinsics)
- **Outputs:** a [ColourMapping](#colourmapping)

1. *row_of*, *row_inside*, *row_seen* ← AXIS-MAPPING along the rows, with
   *cy_px* and *fy_px*
2. *col_of*, *col_inside*, *col_seen* ← AXIS-MAPPING along the columns,
   with *cx_px* and *fx_px*
3. **return** the six arrays

---

**Algorithm 4. IS-SHOWN.** Whether the color image holds enough of a
[Candidate](#candidate) to judge it (`tiles.py:133`).

- **Inputs:** *outline*, an [Outline](#outline); *mapping*, a
  [ColourMapping](#colourmapping)
- **Outputs:** true or false

1. *seen* ← the pixels of the window whose row is in *is_row_seen* and
   whose column is in *is_col_seen*
2. **return** (pixels in both *seen* and *ring*) ≥ 0.8 · (pixels in *ring*)

---

**Algorithm 5. TILE-OF.** Cut one shown [Candidate](#candidate)'s
[Tile](#tile) from the color image (`tiles.py:143`).

- **Inputs:** *pixels*, the color image, (512, 512, 3) RGB
- **Inputs:** *outline*, its [Outline](#outline); *mapping*, the
  [ColourMapping](#colourmapping)
- **Outputs:** a [Tile](#tile)

1. *rows*, *cols* ← the color rows and columns whose depth row and column
   are inside the window
2. *shown* ← for each pair of *rows* and *cols*, the value of *within* at
   its depth pixel
3. *part* ← *pixels* cut to the box of the true entries of *shown*
4. set the pixels of *part* outside *shown* to gray (128)
5. **return** SQUARED(*part*)

---

**Algorithm 6. SQUARED.** Bring a cut of any shape to the classifier's size
(`tiles.py:178`).

- **Inputs:** *cut*, an RGB image
- **Outputs:** a [Tile](#tile)

1. *scale* ← 300 / the longer side of *cut*
2. *size* ← *cut*'s width and height times *scale*, rounded, at least 1
3. *tile* ← a gray square of 300 pixels
4. paste *cut*, resized to *size*, at the center of *tile*
5. **return** *tile* resized to 224 × 224

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `MIN_RING_IN_IMAGE`, the share of the Ring that must be in view | 0.8 | set before the replay that tried the filter; not tuned |
| `GREY`, `TILE_PX`, `INPUT_PX` | 128, 300, 224 pixels | those of the training Tiles; a change calls for training again |

### What it gets wrong on its own

- **Much of what the depth camera proposes cannot be judged.** In a replay
  of `room2`, 751 of 1,850 Candidates were not shown. An object to either
  side is judged only once the robot turns toward it.
- **A shown Candidate can be cut off.** The test counts the Ring, not the
  Mask, so a wide Candidate at the edge of the color image can pass with
  part of itself missing (read from the code).
- **A misalignment of the two images moves the Mask.** They agree within
  about 20 pixels (checked on `disc1`), which the Ring usually absorbs for
  a near object; a far one has a Ring of only 11 depth pixels (inferred).

## Stage 3: the Judge

### The idea

The classifier is MobileNetV3-small [1], a convolutional network for small
processors, started from weights trained on ImageNet [2], with its output
layer replaced by one value: how much the [Tile](#tile) is like an object.
It was trained further, all layers, on 650 [Tiles](#tile) from the
recordings `disc3`, `sun01`, `hard01` and `room2`, labeled by eye: 87 an
object, 563 not. An object is one whole, compact thing standing on open
floor, sharp enough to recognize; a post or column is not one. Training ran
12 epochs in batches of 32 with AdamW (learning rate 10⁻⁴ for the network,
10⁻³ for the output), batch-normalization statistics frozen, the loss
weighted by class size, and random crops of 80 to 100%, mirroring, and 20%
changes of brightness and contrast. The file in use is trained on all four
recordings. It runs on the robot's processor with ONNX Runtime [3], one
thread, all [Tiles](#tile) of an image in one batch.

Three choices rest on measurements. MobileNetV3-small, not further
trained, separated the 83 Tiles of `room2` and `hard01` better than
ResNet-18 and ResNet-50, and than any rule on measured sizes and contrasts,
which let through 9 non-objects where it let through 2, at 14 of 18
objects found. Training the whole network, rather than a linear classifier
on its features, raised the objects found in `room2`, held out from
training, from 2 to 8 of 12 (first-pass labels). And the filter is strict because keeping the
Candidates that are not shown, unjudged, brings the fragments back: in
replays of `room2` and `hard01`, kept things that are on neither scoring
sheet numbered 15 and 9 with no filter, 13 and 10 keeping the unshown,
and 0 and 2 with the strict filter.

Only accepted [Candidates](#candidate) go on to placement. The
[Depth Image](#depth-image) itself is kept whatever the
[Verdicts](#verdict), so the later checks of an object against the camera
and the lidar map are unaffected.

Two switches control the use of the classifier, both on by default.
`object_filter` discards the rejected, as above. `classifier_views` lets
*Naming Objects* send an object's highest-scoring views to be named. With
only the second, every [Candidate](#candidate) is judged and all are
placed. When the classifier's file or ONNX Runtime is missing, both are
off and nothing is judged.

### The data structures

**Data structure: <a id="judge" class="def">Judge</a>**

The trained classifier (`Judge`), an input: anything that turns a batch of
[Tiles](#tile) into one score in [0, 1] each. `OnnxJudge` is the one in
use, loaded from `models/object_or_not.onnx` (3.7 MB) unless the
`classifier_path` setting names another file.

**Data structure: <a id="objectfilter" class="def">ObjectFilter</a>**

The classifier with its switch (`ObjectFilter`).

| Field | Kind | Holds |
|---|---|---|
| `judge` | [Judge](#judge) | the classifier |
| `is_filtering` | boolean | whether rejected [Candidates](#candidate) are discarded; `object_filter` |

**Data structure: <a id="judgement" class="def">Judgement</a>**

What the classifier says of one [Candidate](#candidate): a pair. The code
has no class for it; a list of them is `judgements`.

| Field | Kind | Holds |
|---|---|---|
| `kind` | scalar, one of four names | "accepted": score 0.5 or more. "rejected": less. "not_shown": no [Tile](#tile). "no_colour": no [ColourFrame](#colourframe) |
| `score` | scalar in [0, 1] | the classifier's score; missing for "not_shown" and "no_colour" |

**Data structure: <a id="verdict" class="def">Verdict</a>**

A [Judgement](#judgement) with the time and place of its
[Candidate](#candidate) (`Verdict`), an output, written to the run record
(`candidates.jsonl`) and counted in the log.

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s | time of the [Depth Image](#depth-image) |
| `x_m`, `y_m`, `range_m` | three scalars, m | as in the [Candidate](#candidate) |
| `kind`, `score` | as in the [Judgement](#judgement) | the [Judgement](#judgement) |

**Data structure: <a id="objectcrop" class="def">ObjectCrop</a>**

The square color image of one [Candidate](#candidate) that
*Naming Objects* may send to be named (`ObjectCrop`); its `score` field
receives the classifier's score. A [Candidate](#candidate) whose box is
not whole in the color image has no [ObjectCrop](#objectcrop).

### The algorithms

**Algorithm 7. SCORES.** Run the classifier on a batch of
[Tiles](#tile) (`onnx_judge.py:35`).

- **Inputs:** *tiles*, (count, 224, 224, 3) RGB bytes, count ≥ 1
- **Outputs:** *scores*, (count,), in [0, 1]

1. *channel_first* ← *tiles* / 255, ordered (count, 3, 224, 224)
2. *scores* ← the network's output for *channel_first*; the ImageNet
   scaling and the final sigmoid are part of the network
3. **return** *scores*

---

**Algorithm 8. JUDGE-FRAME.** Judge the [Candidates](#candidate) of one
[Depth Image](#depth-image) (`object_filter.py:100`).

- **Inputs:** *clusters*, a list of [Cluster](#cluster)
- **Inputs:** *depth_mm*, *intrinsics*, the [Depth Image](#depth-image)
- **Inputs:** *colour*, its [ColourFrame](#colourframe), or none
- **Inputs:** *judge*, the [Judge](#judge)
- **Outputs:** *judgements*, one [Judgement](#judgement) per
  [Cluster](#cluster), in order

1. **if** *colour* is none **then return** "no_colour" for every
   [Cluster](#cluster)
2. *judgements* ← "not_shown" for every [Cluster](#cluster)
3. **if** *clusters* is empty **then return** *judgements*
4. *mapping* ← COLOUR-MAPPING of the two images
5. *outlines* ← OUTLINE-OF each [Cluster](#cluster)
6. *shown* ← the [Clusters](#cluster) whose *outline* passes IS-SHOWN
7. *tiles* ← TILE-OF each of *shown*
8. **if** *shown* is empty **then return** *judgements*
9. *scores* ← SCORES(*tiles*)
10. **for each** of *shown*, with its *score*, **do**
    1. its [Judgement](#judgement) ← "accepted" **if** *score* ≥ 0.5, else
       "rejected"; with *score*
11. **return** *judgements*

---

**Algorithm 9. JUDGE-CANDIDATES.** Record the [Verdicts](#verdict) and
choose the [Candidates](#candidate) to place
(`label_free_discovery_pipeline.py:143`).

- **Inputs:** *stamp_s*, *clusters*, *depth_mm*, *intrinsics*, *colour*,
  as above
- **Inputs:** *object_filter*, the [ObjectFilter](#objectfilter), or none
- **Outputs:** *held*, the [Clusters](#cluster) to place, each with its
  score or none

1. **if** *object_filter* is none **then return** every
   [Cluster](#cluster), with no score
2. *judgements* ← JUDGE-FRAME(*clusters*, *depth_mm*, *intrinsics*,
   *colour*)
3. **for each** [Cluster](#cluster) with its *kind* and *score* **do**
   1. append its [Verdict](#verdict) to the run's list
   2. **if** *kind* is "accepted", or *is_filtering* is false, **then**
      append it, with *score*, to *held*
4. **return** *held*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `ACCEPT_SCORE`, the least score accepted | 0.5 | set before any result was read; moving it gains little, since wrong scores are mostly near 0 or 1 |

### What it gets wrong on its own

- **It has learned the kinds of object it was shown,** not what an object
  is. With one recording held out from training, the misses are mostly of
  kinds seen once: stacked bins, a blue book, a tape dispenser. The
  dispenser, a placed object of `hard01`, had no accepted view in a replay
  with a classifier not trained on that recording, and was never tracked.
- **A room it has not seen is judged worse.** Held out, `room2` had 6 of
  its 12 object Tiles found.
- **It is confident when wrong.** Most misses score under 0.05, and many
  false alarms over 0.9. Those include a wall base, bare carpet, a shelf of
  boxes and a heater.
- **Far Candidates are blurred.** Held out, it found 29 of 30 objects
  nearer than 0.75 m and 11 of 20 beyond 1.5 m (first-pass labels).
- **Posts and columns are discarded,** by the definition used for the
  labels.
- **With no color image nothing is placed** while `object_filter` is on:
  every [Verdict](#verdict) is "no_colour".
- **The labels are one judge's, of one house,** about 25 distinct things in
  two rooms.

## References

[1] A. Howard et al., "Searching for MobileNetV3," *IEEE/CVF International
Conference on Computer Vision*, 2019.

[2] J. Deng, W. Dong, R. Socher, L.-J. Li, K. Li and L. Fei-Fei,
"ImageNet: A large-scale hierarchical image database," *IEEE Conference on
Computer Vision and Pattern Recognition*, 2009.

[3] ONNX Runtime, https://onnxruntime.ai.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| 1. Outline | `dome_semantic/discovery/tiles.py` | `Outline`, `outline_of` |
| 2. Tile | `dome_semantic/discovery/tiles.py` | `ColourMapping`, `axis_mapping`, `colour_mapping`, `is_shown`, `tile_of`, `squared` |
| 2. Tile, the color image | `dome_semantic/discovery/crops.py` | `ColourFrame` |
| 3. Judge | `dome_semantic/discovery/object_filter.py` | `Judge`, `load_judge`, `Verdict`, `ObjectFilter.judge_frame` |
| 3. Judge, the network | `dome_semantic/discovery/onnx_judge.py` | `OnnxJudge.scores` |
| 3. Judge, the network's file | `dome_semantic/discovery/models/object_or_not.onnx` | |
| 3. Judge, what is placed | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `LabelFreeDiscoveryPipeline.judge_candidates`, `LabelFreeDiscoveryPipeline.add_frame` |
| 3. Judge, the switches | `dome_semantic/discovery_node.py` | `start_judging` |
| Inputs, the Clusters | `dome_semantic/discovery/proposer.py` | `Intrinsics`, `Candidate`, `Cluster`, `propose_clusters` |

Checked against commit `4ab224a`.
