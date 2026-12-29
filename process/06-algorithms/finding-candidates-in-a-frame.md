---
system: "Inputs: one Depth Image, the color image taken with it, the camera's fixed pose on the robot and a trained classifier. Outputs: the accepted Candidates relative to the robot, each with its ObjectCrop and score, and a Verdict per Candidate."
version: 3
last_update: 2026-12-29
---

# Finding Candidates in a Frame

*Version 3. Last updated 2026-12-29.*

## Abstract

Label-Free Discovery needs, from each frame of the camera, a list of what
stands on the floor, without a fixed list of classes: a trained detector
reports only the classes it was trained on. Geometry alone finds every
compact shape that rises from the floor, a [Candidate](#candidate), but
reports chair legs, rug edges and pieces of furniture as readily as
free-standing objects, which are told apart by what they look like. This
Subsystem proposes [Candidates](#candidate) from depth, shows each one with a
narrow ring of its surroundings, cut from the color image, to a small trained
classifier, and cuts the accepted ones out of the color image for naming.

**Inputs and outputs.** The inputs are one [Depth Image](#depth-image) (a
distance at every pixel) from the depth camera, with its lens parameters; the
image the color camera takes at the same moment, with its own; the camera's
fixed pose on the robot; and the classifier's file. The outputs are the
accepted [Candidates](#candidate), each with a position relative to the robot, a
size, a score and an [ObjectCrop](#objectcrop) (a square cut from the color
image), and a [Verdict](#verdict) per judged [Candidate](#candidate), kept with
the record of the run. *Building the Catalog* places the accepted
[Candidates](#candidate) on the map and groups them into the
[ObjectCatalogue](#objectcatalogue). *Naming Objects* chooses among the
[ObjectCrops](#objectcrop) and asks a vision-language model for a name.
*Label-Free Discovery: Overview*, the overview, shows how the Subsystems
connect.

## The stages

```mermaid
%%{init: {'themeVariables': {'fontSize': '24px'}, 'flowchart': {'rankSpacing': 28, 'nodeSpacing': 24, 'padding': 10, 'wrappingWidth': 420}}}%%
flowchart TD
    D[Depth Image] --> P[1 · Proposer]
    P -->|Clusters| O[2 · Outline]
    D --> O
    O --> T[3 · Tile]
    I[Color image] --> T
    T --> J[4 · Judge]
    M[(Classifier)] --> J
    J -->|Verdicts| R[(Run record)]
    J -->|accepted Candidates<br>and scores| K[5 · Crop]
    I --> K
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| 1. Proposer | one [Depth Image](#depth-image); the camera's pose on the robot | [Clusters](#cluster), each a [Candidate](#candidate) and its depth pixels | the floor is flat and level, at height 0 in the robot's frame; the camera's pose holds its true height and pitch; depth is distance along the lens axis |
| 2. Outline | one [Cluster](#cluster); the [Depth Image](#depth-image) | an [Outline](#outline): Mask and Ring | the [Cluster](#cluster)'s pixels index this [Depth Image](#depth-image); the focal length is that of this image size |
| 3. Tile | [Outlines](#outline); the color image; both [Intrinsics](#intrinsics) | a [Tile](#tile) per [Candidate](#candidate) that is shown | both images are of the same moment, from one viewpoint, and agree within about 20 pixels |
| 4. Judge | [Tiles](#tile); the classifier | a [Verdict](#verdict) and score per [Candidate](#candidate); the accepted [Candidates](#candidate) | [Tiles](#tile) are prepared as the training [Tiles](#tile) were; the kinds of object resemble those labeled |
| 5. Crop | the accepted [Candidates](#candidate) with their scores; the [ColourFrame](#colourframe); the camera's pose | one [ObjectCrop](#objectcrop) per [Candidate](#candidate), or none | both images were taken at the same moment, from the same point |

The floor assumption carries the most weight. A floor cut of 4 cm is what
separates physical objects from floor: a camera pitch error or a sloping
floor that raises the floor above the cut makes false [Candidates](#candidate) of it,
and one that lowers it hides low objects (inferred from the method, not
measured).

## Stage 1: the Proposer

### The idea

Turn every depth pixel into a point relative to the robot, keep the points
that stand above the floor and are near enough to trust, and group them
as seen from above, by connected-component labeling [1]. A group that has
enough points, reaches the floor, is of a plausible size and lies wholly
inside the image becomes a [Candidate](#candidate).

Two filters protect the grouping. Along the outline of a near physical
object, stereo depth reports distances between the object and what is
behind it; seen from above, those points bridge the gap. Pixels on such
depth borders are therefore dropped first. And a group that runs out of
the image is only partly seen, so its size is unknown; it is dropped.

### The data structures

**Data structure: <a id="depth-image" class="def">Depth Image</a>**

A [Depth Image](#depth-image) is the input: one image from the depth camera. The code has
no class for it; its two fields travel together:

| Field | Kind | Holds |
|---|---|---|
| `depth_mm` | array (360, 640) of unsigned 16-bit integers, mm | at each pixel, the distance along the lens axis to the surface seen through it. 0 means no reading: the surface was too dark, shiny or plain, or only one of the camera's two lenses saw it |
| `intrinsics` | an [Intrinsics](#intrinsics) | the lens numbers of this image. With a depth they turn a pixel into a point |

**Data structure: <a id="intrinsics" class="def">Intrinsics</a>**

[Intrinsics](#intrinsics) (`Intrinsics`) is the pinhole numbers of one image, an
input for each of the two images. The values are those of `room2`.

| Field | Kind | Holds |
|---|---|---|
| `fx_px`, `fy_px` | two scalars, pixels | the focal lengths: 457.7 for the depth image, 651.0 for the color image |
| `cx_px`, `cy_px` | two scalars, pixels | the principal point, the pixel (column, row) where the lens axis meets the image: (321.0, 179.7) and (257.5, 255.6) |

The other input:

| Field | Kind | Holds |
|---|---|---|
| `camera_in_base` | array (4, 4), m and rotation | the camera's fixed pose in the robot's frame, whose origin is on the floor under the robot's center, x ahead, y left, z up. It carries the lens height and the camera's pitch |

The intermediates, for the N pixels that have a reading:

| Field | Kind | Holds |
|---|---|---|
| `points` | array (N, 3), m | one point (x, y, z) per pixel, in the robot's frame |
| `rows`, `cols` | two arrays (N,), pixels | the pixel each point came from |
| `counts` | array (cells ahead, cells left), count | the Top-Down Grid: the floor around the robot cut into 3 cm cells, each holding the number of points above it at any height. A cell with 3 or more is occupied |
| `labels` | array (N,) | the number of each point's group, 0 for none. A group is the points of occupied cells that touch, corners included |

**Data structure: <a id="candidate" class="def">Candidate</a>**

A [Candidate](#candidate) (`Candidate`) is what one group that passes measures to:

| Field | Kind | Holds |
|---|---|---|
| `x_m`, `y_m` | two scalars, m | the center of the group's bounding box on the floor: ahead, left |
| `range_m` | scalar, m | the distance from the robot's center to that point, along the floor |
| `width_m`, `depth_m` | two scalars, m | the extent across the view (y) and along it (x) |
| `height_m` | scalar, m | the height of the highest point above the floor |
| `point_count` | scalar, count | the number of depth pixels in the group |
| `size_m` | scalar, m | the largest of `width_m`, `depth_m` and `height_m` |

Only the face toward the camera is seen, so `depth_m` is usually too
small, and the center lies nearer the robot than the physical object's
true center, by up to half its depth.

**Data structure: <a id="cluster" class="def">Cluster</a>**

A [Cluster](#cluster) (`Cluster`) is the output, one per group that passes: a [Candidate](#candidate)
and the depth pixels it was made from, which the Outline stage needs to
mask the [Candidate](#candidate) in the [ColourFrame](#colourframe).

| Field | Kind | Holds |
|---|---|---|
| `candidate` | a [Candidate](#candidate) | the measurements of the group |
| `rows`, `cols` | two arrays (`point_count`,), pixels | the row and column of each depth pixel of the group |

A real example, the Fresca can in the figure below (computed on `disc3`
for an earlier version of this explainer). Along one row of the [Depth
Image](#depth-image), the depth goes from no reading to the can:

| Column | 226 | 227 | 228 | 229 | 230 | 231 | 232 | 233 |
|---|---|---|---|---|---|---|---|---|
| `depth_mm`, row 206 | 0 | 0 | 0 | 0 | 503 | 503 | 503 | 503 |

`counts` around the can, ahead upward and left to the left, the robot
below; a cell under 3 counts as empty:

| | | | | | |
|---|---|---|---|---|---|
| 0 | 1 | 0 | 0 | 0 | 0 |
| 0 | 6 | 3 | 0 | 0 | 0 |
| 0 | 331 | 100 | 385 | 4 | 0 |
| 0 | 241 | 2163 | 1570 | 14 | 0 |
| 0 | 0 | 48 | 133 | 0 | 0 |
| 0 | 0 | 0 | 42 | 0 | 0 |

The group holds 5,040 points. Its [Candidate](#candidate): `x_m` 0.62, `y_m` 0.07,
`width_m` 0.09, `depth_m` 0.12, `height_m` 0.14, `size_m` 0.14.

### The algorithms

**Algorithm 1. DROP-DEPTH-STEPS.** Remove the pixels that lie on a border between near
and far (`proposer.py:131`).

- **Inputs:** *depth_mm*, the [Depth Image](#depth-image), mm, 0 = no reading
- **Outputs:** a copy of *depth_mm*, with border pixels set to 0

1. **for each** pixel of *depth_mm* **do**
   1. *nearest_mm* ← the smallest reading in the 3×3 window around the
      pixel, pixels with no reading ignored
   2. *farthest_mm* ← the largest reading in that window
   3. *spread_mm* ← *farthest_mm* − *nearest_mm*
   4. **if** *spread_mm* > 50 mm **then** set the pixel to 0

---

**Algorithm 2. DEPTH-TO-POINTS.** Turn every pixel with a reading into a point in the
robot's frame (`proposer.py:160`).

- **Inputs:** *depth_mm*, the [Depth Image](#depth-image), mm
- **Inputs:** *intrinsics*: *fx_px*, *fy_px*, *cx_px*, *cy_px* of that image
- **Inputs:** *camera_in_base*, the camera's 4×4 pose on the robot
- **Outputs:** *points*, (N, 3) m, *x* ahead, *y* left, *z* up from the floor
- **Outputs:** *rows*, *cols*, (N,) the pixel each point came from

1. **for each** pixel with a reading, at row *row* and column *col*, **do**
   1. *z_m* ← the reading / 1000
   2. *x_m* ← (*col* − *cx_px*) · *z_m* / *fx_px*
   3. *y_m* ← (*row* − *cy_px*) · *z_m* / *fy_px*
   4. *in_camera* ← (*x_m*, *y_m*, *z_m*), the point in the camera's frame
   5. append *camera_in_base* · *in_camera* to *points*
   6. append *row* to *rows* and *col* to *cols*

---

**Algorithm 3. PROPOSE-CLUSTERS.** The [Candidates](#candidate) standing on the floor in
one [Depth Image](#depth-image), each with its depth pixels (`proposer.py:208`).

- **Inputs:** *depth_mm*, *intrinsics*, *camera_in_base*, as above
- **Outputs:** *clusters*, a list of [Cluster](#cluster), possibly empty, in no order

1. *depth_mm* ← DROP-DEPTH-STEPS(*depth_mm*)
2. *points*, *rows*, *cols* ← DEPTH-TO-POINTS(*depth_mm*, *intrinsics*,
   *camera_in_base*)
3. *range_m* ← √(*x*² + *y*²) of each point
4. *kept* ← the points with
   - 0.04 m ≤ *z* ≤ 1.0 m, above the floor cut, and
   - 0.3 m ≤ *range_m* ≤ 2.0 m, within the range band
5. **keep only** the *kept* entries of *points*, *rows* and *cols*
6. **if** no point is left **then return** an empty list
7. *labels* ← CLUSTER-LABELS(*points*, *tuning*), with *tuning.cell_m* =
   0.03 m and *tuning.min_cell_points* = 3
8. *on_edge* ← the points that came from an edge pixel: *col* < 60,
   *col* ≥ image width − 3, or *row* < 3
9. **for each** *label* from 1 to the largest in *labels* **do**
   1. *members* ← the points with that *label*
   2. **drop** the group **if** *members* has fewer than 40 points
   3. **drop** the group **if** any of *members* is *on_edge*
   4. **drop** the group **if** the lowest *z* of *members* > 0.10 m
   5. *candidate* ← DESCRIBE(the points of *members*)
   6. **drop** the group **unless** 0.05 m ≤ *candidate.size_m* ≤ 1.5 m
   7. append to *clusters* a [Cluster](#cluster) with *candidate* and the *rows* and
      *cols* of *members*

The function `propose` returns the [Candidates](#candidate) of these [Clusters](#cluster) alone.

---

**Algorithm 4. CLUSTER-LABELS.** Number the points by the touching occupied cells of the
Top-Down Grid (`proposer.py:267`).

- **Inputs:** *points*, (N, 3) m; only *x* and *y* are used
- **Inputs:** *tuning*, of which two fields are read: *cell_m*, the grid cell
  side, m, and *min_cell_points*, the points a cell needs to count as
  occupied
- **Outputs:** (N,) the group number of each point, 0 for a point whose cell
  is not occupied

1. *cells* ← for each point, the grid cell of side *tuning.cell_m* that its *x*
   and *y* fall in
2. *counts* ← for each cell of the grid, the number of points in *cells*
   that name it
3. *grid_labels* ← the cells with *counts* ≥ *tuning.min_cell_points*, numbered
   from 1 by groups that touch, corners included; 0 for every other cell
   (connected-component labeling, 8 neighbors)
4. **return**, for each point, the *grid_labels* value of its cell

---

**Algorithm 5. DESCRIBE.** Measure one group of points (`proposer.py:295`).

- **Inputs:** *points*, (N, 3) m, the group's points, N ≥ 1
- **Outputs:** a [Candidate](#candidate), the bounding box of *points*: center on the
  floor, width, depth, height above the floor, point count

1. *low*, *high* ← the smallest and largest *x*, *y* and *z* over *points*
2. *centre_x_m* ← (*low.x* + *high.x*) / 2
3. *centre_y_m* ← (*low.y* + *high.y*) / 2
4. **return** a [Candidate](#candidate) with
   - *x_m* ← *centre_x_m*, &nbsp; *y_m* ← *centre_y_m*
   - *range_m* ← √(*centre_x_m*² + *centre_y_m*²)
   - *width_m* ← *high.y* − *low.y*, &nbsp; *depth_m* ← *high.x* − *low.x*
   - *height_m* ← *high.z*
   - *point_count* ← N

`range_m` is measured along the floor from the robot's center, not from
the lens, so that it means the same as a distance on the map. The center
is that of the bounding box, not the mean of the points, because the mean
is pulled toward wherever the surface is sampled most densely: in the
`counts` table above, two cells of the can hold 3,733 of its 5,040 points.
`height_m` is measured from the floor, not from the [Cluster's](#cluster) lowest
point, because the lowest 4 cm are cut away as floor.

The edge test leaves out the bottom of the image: a physical object near
the robot is cut off there and is still worth proposing. It covers a wide
band down the left, 60 of 640 columns, because there the two lenses barely
overlap and depth is missing or wrong.

![The Proposer on one color image from disc3](img/proposing-candidates-disc3.png)

*One frame of `disc3`, as the color camera saw it, with each group's
depth pixels shaded where they fall in the image; the two images line
up within about 20 pixels. Green: [Candidates](#candidate), labeled with their
`size_m`: the Fresca can (0.14 m), the red block (0.31 m), and the monitor
and desk (0.74 m), which are real things on the floor too. Orange:
groups of 40 points or more that were dropped, each reason labeled
once. The white tape on the floor is under the 4 cm floor cut and is not
proposed. Drawn with the offline prototype, which gives the same
[Candidates](#candidate) as the package on every frame of `disc3`.*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `min_height_m`, the floor cut | 0.04 m | a guess with margin: the floor reads within 6 mm of zero out to 1 m; carpet and far depth are rougher |
| `max_height_m`, the tallest point kept | 1.0 m | from the code: nothing on the floor that the low camera sees whole is taller |
| `min_range_m`, `max_range_m`: the range band | 0.3 to 2.0 m | seen on `disc1`: nearer, a physical object is mostly below the image; beyond 2 m, furniture breaks into fragments |
| `max_depth_step_m`, the depth-border spread | 0.05 m | fitted to `disc1`, best of 0.03, 0.05 and 0.10 m: unmatched [Candidates](#candidate) fell from 5.1 to 3.9 a frame (results file) |
| `cell_m`, the grid cell | 0.03 m | about the depth error at 2 m |
| `min_cell_points`, points for an occupied cell | 3 | a guess: fewer lets stray points join a physical object to what is behind it |
| `min_points`, points for a [Cluster](#cluster) | 40 | a guess |
| `max_base_height_m`, the highest a [Cluster's](#cluster) lowest point may be | 0.10 m | a guess |
| `min_size_m`, `max_size_m`: the size band | 0.05 to 1.5 m | from the design |
| `edge_margin_px`, the edge band at the top and right | 3 pixels | from the code; not tuned |
| `left_margin_px`, the left band | 60 of 640 columns | measured on `disc1`: the first 20 columns have a reading in a quarter of their pixels, the first 60 in under two thirds, against over four fifths in the middle (results file) |

### What it gets wrong on its own

- **A physical object close in front of a wall merges with it.** The gap
  is one or two cells, about the depth error at 1.5 m. On `disc1` the
  Fresca can, 10 cm in front of a wall end, came out at its own size in 21
  of 68 frames. In a still recording at 1.5 m from a wall, two cans 0 and
  10 cm from it merged with the wall into one [Cluster](#cluster) that ran off the
  image, so neither was proposed; at 1.0 m the 10 cm can was proposed
  alone (results file).
- **Anything under 4 cm is floor**: a pen, a 2 cm piece of trash.
- **Strips of floor make false [Candidates](#candidate).** Rows at the bottom of the
  image, 0.31 m away, and the line where the floor meets what is behind
  it, 1.4 to 1.9 m away, read 5 to 6 cm high (results file).
- **It reports walls, furniture and clutter as readily as free-standing
  objects.** It has no notion of class; telling them apart is left to the
  Judge stage and to *Building the Catalog*, which groups the [Candidates](#candidate)
  into objects and tests each against the lidar map and the
  [Depth Images](#depth-image).
- **Thin vertical features can pass.** A seam between two wall panels,
  4 mm wide, was proposed as a [Candidate](#candidate) 0.30 m tall (results file).

## Stage 2: the Outline

### The idea

A classifier shown only an object's own pixels cannot tell a whole object
from a piece cut out of something larger; shown the whole box around it,
it sees neighbors and background. The [Candidate](#candidate) is therefore shown with a
narrow band of its surroundings and nothing else. On 83 [Tiles](#tile) of `room2`
and `hard01`, a classifier on a pretrained network let through 2 of 65
non-objects from such masked [Tiles](#tile) and 6 from the plain box, finding 14
and 12 of the 18 objects.

The band, the *Ring*, has a fixed width in the room, not in the image, so
a near and a far [Candidate](#candidate) are shown with the same amount of floor around
them: 46 pixels at 0.5 m, 11 at 2 m. The *Mask* is the [Candidate](#candidate)'s own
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

**Algorithm 6. OUTLINE-OF.** Grow one [Cluster](#cluster)'s pixels into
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
| `RING_WIDTH_M`, the Ring's width | 0.05 m | set with the design of the [Tile](#tile), before the classifier was tried; not tuned |
| `GAP_PX`, the gap between Mask and Ring | 2 pixels | about what the depth-border filter removes; not tuned |

### What it gets wrong on its own

- **A [Candidate](#candidate) made of pieces is shown as pieces.** The Mask is whatever
  the [Cluster](#cluster) holds; the table in the figure below comes out as three
  separate patches.
- **The Ring is a band in the image, not on the floor.** Whatever is
  behind the [Candidate](#candidate) within 5 cm of its outline in the image is shown
  too, however far behind it stands.

## Stage 3: the Tile

### The idea

Depth and color share the camera's frame, so no distance is needed to
carry a pixel from one image to the other: a color pixel's row decides its
depth row, and its column its depth column, through the two sets of
[Intrinsics](#intrinsics).

The color image is narrower than the depth image, 43 degrees against 70:
it covers depth columns 140 to 499 of 640, and all 360 rows. A [Candidate](#candidate)
is *shown* when at least 0.8 of its Ring falls where the color image can
see it. A [Candidate](#candidate) that is not shown gets no [Tile](#tile).

The [Tile](#tile) holds the color pixels that fall inside `within`, flat gray
elsewhere. It is cut to the box of those pixels, centered on a gray square
of 300 pixels and then reduced to 224. The two steps repeat how the
training [Tiles](#tile) were made.

### The data structures

**Data structure: <a id="colourframe" class="def">ColourFrame</a>**

The image the color camera takes at the same moment as a
[Depth Image](#depth-image) (`ColourFrame`), an input. The two are paired by
their identical time stamp. When none arrives for a
[Depth Image](#depth-image), there is no [ColourFrame](#colourframe).

| Field | Kind | Holds |
|---|---|---|
| `jpeg` | bytes | the image as the camera sent it |
| `intrinsics` | [Intrinsics](#intrinsics), pixels | the lens numbers of the color image |
| `image` | array (512, 512, 3), RGB | `jpeg` decoded, once, for the classifier and the Crop stage; called *pixels* in the Tile stage and *picture* in the Crop stage |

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
`within` for two shown [Candidates](#candidate) and for those not shown; other
[Candidates](#candidate) are not drawn. Green: a small doll, 0.62 m away. Magenta:
pieces of a low table and the bags on it, one [Candidate](#candidate) 0.68 m wide.
Orange: [Candidates](#candidate) that are not shown, at the right, where the color image
ends. Right: the [Tiles](#tile) of the green and the magenta [Candidate](#candidate), as the
classifier receives them.*

In this frame the doll's Ring is 46 pixels wide and lies wholly in view.
Of the [Candidates](#candidate) not shown, the shares of their Rings in view run from 0
to 0.62.

### The algorithms

**Algorithm 7. AXIS-MAPPING.** Map the pixels of one image axis, rows or
columns, from the color image to the depth image (`tiles.py:75`).

- **Inputs:** *colour_px*, *colour_centre*, *colour_focal*, the color
  image's length, center and focal length along the axis, pixels
- **Inputs:** *depth_px*, *depth_centre*, *depth_focal*, the same for the
  depth image
- **Outputs:** *depth_of*, *is_inside*, one entry per color index
- **Outputs:** *is_seen*, one entry per depth index

1. *offset* ← for each index from 0 to *colour_px* − 1, (index −
   *colour_centre*) / *colour_focal*
2. *depth_of* ← *depth_centre* + *depth_focal* · *offset*, rounded
3. *is_inside* ← 0 ≤ *depth_of* < *depth_px*
4. *is_seen* ← the depth indices that occur in *depth_of*
5. **return** *depth_of*, *is_inside*, *is_seen*

---

**Algorithm 8. COLOUR-MAPPING.** Build the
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

**Algorithm 9. IS-SHOWN.** Whether the color image holds enough of a
[Candidate](#candidate) to judge it (`tiles.py:133`).

- **Inputs:** *outline*, an [Outline](#outline); *mapping*, a
  [ColourMapping](#colourmapping)
- **Outputs:** true or false

1. *seen* ← the pixels of the window whose row is in *is_row_seen* and
   whose column is in *is_col_seen*
2. **return** (pixels in both *seen* and *ring*) ≥ 0.8 · (pixels in *ring*)

---

**Algorithm 10. TILE-OF.** Cut one shown [Candidate](#candidate)'s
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

**Algorithm 11. SQUARED.** Bring a cut of any shape to the classifier's size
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
| `GREY`, `TILE_PX`, `INPUT_PX` | 128, 300, 224 pixels | those of the training [Tiles](#tile); a change calls for training again |

### What it gets wrong on its own

- **Much of what the depth camera proposes cannot be judged.** In a replay
  of `room2`, 751 of 1,850 [Candidates](#candidate) were not shown. An object to either
  side is judged only once the robot turns toward it.
- **A shown [Candidate](#candidate) can be cut off.** The test counts the Ring, not the
  Mask, so a wide [Candidate](#candidate) at the edge of the color image can pass with
  part of itself missing (read from the code).
- **A misalignment of the two images moves the Mask.** They agree within
  about 20 pixels (checked on `disc1`), which the Ring usually absorbs for
  a near object; a far one has a Ring of only 11 depth pixels (inferred).

## Stage 4: the Judge

### The idea

The classifier is MobileNetV3-small [2], a convolutional network for small
processors, started from weights trained on ImageNet [3], with its output
layer replaced by one value: how much the [Tile](#tile) is like an object.
It was trained further, all layers, on 650 [Tiles](#tile) from the
recordings `disc3`, `sun01`, `hard01` and `room2`, labeled by eye: 87 an
object, 563 not. An object is one whole, compact thing standing on open
floor, sharp enough to recognize; a post or column is not one. Training ran
12 epochs in batches of 32 with AdamW (learning rate 10⁻⁴ for the network,
10⁻³ for the output), batch-normalization statistics frozen, the loss
weighted by class size, and random crops of 80 to 100%, mirroring, and 20%
changes of brightness and contrast. The file in use is trained on all four
recordings. It runs on the robot's processor with ONNX Runtime [4], one
thread, all [Tiles](#tile) of an image in one batch.

Three choices rest on measurements. MobileNetV3-small, not further
trained, separated the 83 [Tiles](#tile) of `room2` and `hard01` better than
ResNet-18 and ResNet-50, and than any rule on measured sizes and contrasts,
which let through 9 non-objects where it let through 2, at 14 of 18
objects found. Training the whole network, rather than a linear classifier
on its features, raised the objects found in `room2`, held out from
training, from 2 to 8 of 12 (first-pass labels). And the filter is strict because keeping the
[Candidates](#candidate) that are not shown, unjudged, brings the fragments back: in
replays of `room2` and `hard01`, kept things that are on neither scoring
sheet numbered 15 and 9 with no filter, 13 and 10 keeping the unshown,
and 0 and 2 with the strict filter.

Only accepted [Candidates](#candidate) go on to placement. The
[Depth Image](#depth-image) itself is kept whatever the
[Verdicts](#verdict), so the later checks of an object against the camera
and the lidar map are unaffected.

Two switches control the use of the classifier, both on by default.
`object_filter` discards the rejected, as above. `classifier_views` lets
*Naming Objects* send an object's highest-scoring [ObjectCrops](#objectcrop) to be
named, and has no effect with naming off. With only the second, and naming
on, every [Candidate](#candidate) is judged and all are placed. When the classifier's file or ONNX Runtime is missing, both are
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

### The algorithms

**Algorithm 12. SCORES.** Run the classifier on a batch of
[Tiles](#tile) (`onnx_judge.py:35`).

- **Inputs:** *tiles*, (count, 224, 224, 3) RGB bytes, count ≥ 1
- **Outputs:** *scores*, (count,), in [0, 1]

1. *channel_first* ← *tiles* / 255, ordered (count, 3, 224, 224)
2. *scores* ← the network's output for *channel_first*; the ImageNet
   scaling and the final sigmoid are part of the network
3. **return** *scores*

---

**Algorithm 13. JUDGE-FRAME.** Judge the [Candidates](#candidate) of one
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

**Algorithm 14. JUDGE-CANDIDATES.** Record the [Verdicts](#verdict) and
choose the [Candidates](#candidate) to place
(`pipeline.py:143`).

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
  its 12 object [Tiles](#tile) found.
- **It is confident when wrong.** Most misses score under 0.05, and many
  false alarms over 0.9. Those include a wall base, bare carpet, a shelf of
  boxes and a heater.
- **Far [Candidates](#candidate) are blurred.** Held out, it found 29 of 30 objects
  nearer than 0.75 m and 11 of 20 beyond 1.5 m (first-pass labels).
- **Posts and columns are discarded,** by the definition used for the
  labels.
- **With no color image nothing is placed** while `object_filter` is on:
  every [Verdict](#verdict) is "no_colour".
- **The labels are one judge's, of one house,** about 25 distinct things in
  two rooms.

## Stage 5: the Crop

### The idea

A [Candidate](#candidate) has a measured position, width, depth and height relative to the
robot. These define an upright box standing on the floor. Projecting the box
into the [ColourFrame](#colourframe)'s image shows where the [Candidate](#candidate) appears there, and a
square around that area, with a margin, is the [ObjectCrop](#objectcrop). When [Candidates](#candidate)
are filtered, only the accepted ones are cut out. *Naming Objects* later
sends one or two of an object's [ObjectCrops](#objectcrop) to be named.

The [Candidate](#candidate)'s position in its own [Depth Image](#depth-image) is used, never the
[TrackedObject](#trackedobject)'s position on the map. In an early trial that placed
[ObjectCrops](#objectcrop) from the map, half
of them missed the physical object (results file).

### The data structures

The inputs are the [Candidates](#candidate) passed on by the Judge stage, each
with its score (empty when it was not judged), of which this stage reads
`x_m`, `y_m`, `width_m`, `depth_m` and `height_m`; the
[ColourFrame](#colourframe), whose `intrinsics` this stage calls `lens` and whose
decoded `image` it calls `picture`; and `camera_in_base`.

The intermediate is `box`, a list of four scalars in pixels: the left, top,
right and bottom of the [Candidate](#candidate) in `image`. It is missing when part of the
[Candidate](#candidate) is too near the lens to project.

**Data structure: <a id="objectcrop" class="def">ObjectCrop</a>**

An [ObjectCrop](#objectcrop) (`ObjectCrop`) is the output, kept with the [Candidate](#candidate)'s
[Sighting](#sighting):

| Field | Kind | Holds |
|---|---|---|
| `jpeg` | a compressed image | the square cut from the [ColourFrame](#colourframe)'s image |
| `width_px`, `height_px` | two scalars, pixels | its size; always equal |
| `sharpness` | scalar | how much fine detail lies inside `box`; higher is sharper |
| `width_m` | scalar, m | the [Candidate](#candidate)'s `width_m` |
| `object_px` | scalar, pixels | the longer side of `box`: how large the [Candidate](#candidate) appears |
| `score` | scalar, 0 to 1 | the [Candidate](#candidate)'s `score`, added when the [Sighting](#sighting) is held; empty when not judged |

The records below belong to *Building the Catalog*.

**Data structure: <a id="sighting" class="def">Sighting</a>**

A [Sighting](#sighting) (`Sighting`) is one [Candidate](#candidate) placed on the map,
made by *Building the Catalog*, which keeps its [ObjectCrop](#objectcrop) with it.

**Data structure: <a id="trackedobject" class="def">TrackedObject</a>**

A [TrackedObject](#trackedobject) (`TrackedObject`) is a group of [Sightings](#sighting)
taken to be one physical thing, made by *Building the Catalog*.

**Data structure: <a id="objectcatalogue" class="def">ObjectCatalogue</a>**

The [ObjectCatalogue](#objectcatalogue) (`ObjectCatalogue`) is the list of
[TrackedObjects](#trackedobject), made by *Building the Catalog*.

A [Sighting](#sighting) with no [ObjectCrop](#objectcrop) still counts as a [Sighting](#sighting), but its score is
not kept. A [Depth Image](#depth-image) whose [ColourFrame](#colourframe) did not arrive gives no
[ObjectCrops](#objectcrop), and with the filter on none of its [Candidates](#candidate) is placed. A real
example, the can in the figure below:

| Name | Value |
|---|---|
| *candidate* | `x_m` 1.11, `y_m` 0.01, `width_m` 0.08, `depth_m` 0.06, `height_m` 0.12 |
| *box* | 219.5, 224.3, 275.1, 309.4: 56 pixels wide, 85 high |
| [ObjectCrop](#objectcrop) | 133 × 133 pixels, `sharpness` 1308, `object_px` 85 |

![A can's measured box, the square around it, and the cut-out](img/naming-objects-crop-disc3.png)

*Left: a color image from `disc3`. Orange: the can's `box`, projected from
its measured size. Green: the square that is cut out. Right: the resulting
[ObjectCrop](#objectcrop), enlarged.*

### The algorithms

**Algorithm 15. CANDIDATE-BOX-PX.** Find where a [Candidate](#candidate) appears in the color image
(`crops.py:80`).

- **Inputs:** *candidate*, *camera_in_base*, *lens*, as above
- **Outputs:** *box*, in pixels, possibly reaching outside the image; or none

1. *corners* ← the 8 corners of the upright box centered on
   (*candidate.x_m*, *candidate.y_m*), *candidate.depth_m* long,
   *candidate.width_m* wide, from the floor to *candidate.height_m*
2. *in_camera* ← *corners* in the camera's frame, by the inverse of
   *camera_in_base*: *x* right, *y* down, *z* along the lens axis
3. **if** any corner has *z* ≤ 0.05 m **then return** none
4. *cols* ← *cx_px* + *fx_px* · *x* / *z*, for each corner
5. *rows* ← *cy_px* + *fy_px* · *y* / *z*, for each corner
6. **return** the smallest *cols*, smallest *rows*, largest *cols* and
   largest *rows*

---

**Algorithm 16. CROP-SQUARE.** Cut out the square around the box, and measure its
sharpness (`crops.py:104`).

- **Inputs:** *picture*, *box*, as above
- **Inputs:** *width_m*, the [Candidate](#candidate)'s width, m
- **Outputs:** an [ObjectCrop](#objectcrop) without a score, or none

1. **if** *box* reaches outside *picture* **then return** none
2. *side* ← the longer side of *box*
3. *side* ← *side* + 2 · max(24 pixels, 0.15 · *side*), the margin
4. *side* ← *side* held between 96 pixels and the size of *picture*
5. *x0*, *y0* ← the top left corner of a square of *side* centered on
   *box*, moved as little as needed to lie inside *picture*
6. *grey* ← the part of *picture* inside *box*, in shades of gray
7. **return** an [ObjectCrop](#objectcrop) with
   - *jpeg* ← the square of *picture* at *x0*, *y0*
   - *width_px*, *height_px* ← *side*
   - *sharpness* ← the variance of the Laplacian of *grey* [5]
   - *width_m* ← *width_m*
   - *object_px* ← the longer side of *box*

The margin is deliberately small, since a loose [ObjectCrop](#objectcrop) lets the
vision-language model name what is behind the object. Its minimum of 24 pixels allows for the
disagreement between the color and depth images, up to about 20 pixels. For the can,
15% of 85 pixels is only 13, so the minimum applies: 85 + 2 · 24 = 133.

Sharpness is measured inside `box` only. Over the whole square, a detailed
background would make a blurred object score well.

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `PAD_SHARE`, the margin on each side | 0.15 of the longer side | a guess, after 0.40 with a looser box left a can filling a fifth of its [ObjectCrop](#objectcrop) |
| `MIN_PAD_PX`, the smallest margin | 24 pixels | just over the 20 pixels by which the two images disagree (checked on `disc1`) |
| `MIN_CROP_PX`, the smallest [ObjectCrop](#objectcrop) | 96 pixels | a guess |
| `MIN_LENS_DEPTH_M`, the nearest corner that is projected | 0.05 m | a guess |

### What it gets wrong on its own

- **Half of all [Candidates](#candidate) get no [ObjectCrop](#objectcrop).** The color image covers 43°
  across and the [Depth Image](#depth-image) 70°, so a [Candidate](#candidate) toward either side is
  measured but not wholly shown. On `disc3`, 2,144 of 4,288 [Candidates](#candidate) had
  none (measured for this explainer, on one frame in five, without the
  filter).
- **A small, distant object fills little of its [ObjectCrop](#objectcrop).** At 2 m, a
  10 cm object is about 33 pixels across, about a third of the 96-pixel
  minimum.
- **The box is only as good as the measurement.** When the Proposer sees one
  edge of a large object, the [ObjectCrop](#objectcrop) is centered on that edge.

## References

[1] A. Rosenfeld and J. L. Pfaltz, "Sequential operations in digital
picture processing," *Journal of the ACM* 13(4), 471–494, 1966.

[2] A. Howard et al., "Searching for MobileNetV3," *IEEE/CVF International
Conference on Computer Vision*, 2019.

[3] J. Deng, W. Dong, R. Socher, L.-J. Li, K. Li and L. Fei-Fei,
"ImageNet: A large-scale hierarchical image database," *IEEE Conference on
Computer Vision and Pattern Recognition*, 2009.

[4] ONNX Runtime, https://onnxruntime.ai.

[5] J. L. Pech-Pacheco, G. Cristóbal, J. Chamorro-Martínez and J.
Fernández-Valdivia, "Diatom autofocusing in brightfield microscopy: a
comparative study," *Proc. 15th International Conference on Pattern
Recognition*, vol. 3, 314–317, 2000.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| 1. Proposer | `dome_semantic/discovery/frame/proposer.py` | `ProposerTuning`, `Intrinsics`, `Candidate`, `Cluster`, `drop_depth_steps`, `depth_to_points`, `propose`, `propose_clusters`, `cluster_labels`, `describe` |
| 2. Outline | `dome_semantic/discovery/frame/tiles.py` | `Outline`, `outline_of` |
| 3. Tile | `dome_semantic/discovery/frame/tiles.py` | `ColourMapping`, `axis_mapping`, `colour_mapping`, `is_shown`, `tile_of`, `squared` |
| 4. Judge | `dome_semantic/discovery/frame/object_filter.py` | `Judge`, `load_judge`, `Verdict`, `ObjectFilter.judge_frame`, `ACCEPT_SCORE` |
| 4. Judge, the network | `dome_semantic/discovery/frame/onnx_judge.py` | `OnnxJudge.scores` |
| 4. Judge, the network's file | `dome_semantic/discovery/frame/models/object_or_not.onnx` | |
| 4. Judge, the switches | `dome_semantic/ros/discovery_node.py` | `start_judging` |
| 5. Crop | `dome_semantic/discovery/frame/crops.py` | [ColourFrame](#colourframe), [ObjectCrop](#objectcrop), `candidate_box_px`, `crop_square`, `crop_candidates` |
| Inputs, pairing the two images | `dome_semantic/ros/discovery_node.py` | `colour_frame` |
| The stages in order | `dome_semantic/discovery/pipeline.py` | `LabelFreeDiscoveryPipeline.add_frame`, `LabelFreeDiscoveryPipeline.judge_candidates` |

Checked against commit `11a16f9`.
