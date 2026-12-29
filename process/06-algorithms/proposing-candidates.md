---
system: "Inputs: one Depth Image and the camera's fixed pose on the robot. Outputs: Candidates standing on the floor, relative to the robot, each with its depth pixels."
version: 10
last_update: 2026-12-29
---

# Proposing Candidates from a Depth Image

*Version 10. Last updated 2026-12-29.*

## Abstract

Label-free discovery needs, from each [Depth Image](#depth-image) (one image from the
depth camera, a distance at every pixel), a list of what stands on the
floor, without a fixed list of classes. A trained detector reports only
the classes it was trained on. The *Proposer* uses geometry alone:
anything compact that rises from the floor is a [Candidate](#candidate).

**Approach.** Each depth pixel is turned into a point relative to the
robot. Points above a floor cut and within a trusted range are counted
onto a *Top-Down Grid* of 3 cm cells, and the points of touching occupied
cells are grouped by connected-component labeling. Grouping
from above, rather than in the image, keeps apart two physical objects
that stand apart on the floor even when one hides part of the other in the
image. A group is a [Candidate](#candidate) when it has enough points, reaches the
floor, lies within a
size band, and is not cut off by the edge of the image.

**Inputs and outputs.** The input is one [Depth Image](#depth-image) from the depth
camera, with the camera's lens parameters and its fixed pose on the robot.
The output is a list of [Clusters](#cluster): each a [Candidate](#candidate), with a center on the
floor relative to the robot, a size and a height, and the depth pixels it
was made from. *Judging Candidates* uses those pixels to cut a masked tile
of the [ColourFrame](#colourframe) for each [Candidate](#candidate), has a trained classifier score it,
and passes on only the accepted [Candidates](#candidate), or every [Candidate](#candidate) when its
filter is off. *Placing Sightings on the Map* puts the [Candidates](#candidate) passed on
onto the map through the robot's pose at the moment of the [Depth Image](#depth-image).

This Mechanism is one of the Mechanisms of label-free discovery. *Label-Free Discovery: Overview*, the
overview, shows how they connect.

## The stages

The Proposer is a single stage.

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Proposer | one [Depth Image](#depth-image); its lens parameters; the camera's pose on the robot | [Clusters](#cluster), each a [Candidate](#candidate) relative to the robot at the moment of the [Depth Image](#depth-image) and its depth pixels | the floor is flat and level, so it lies at height 0 in the robot's frame; the camera's pose includes its true height and pitch; depth is distance along the lens axis |

The floor assumption carries the most weight. A floor cut of 4 cm is what
separates physical objects from floor: a camera pitch error or a sloping
floor that raises the floor above the cut makes false [Candidates](#candidate) of it,
and one that lowers it hides low objects (inferred from the method, not
measured).

## Stage: the Proposer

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

[Intrinsics](#intrinsics) (`Intrinsics`) is the lens numbers of one image, an input. Its focal length is 457.7 pixels for this image size.

| Field | Kind | Holds |
|---|---|---|
| `fx_px`, `fy_px` | two scalars, pixels | the focal lengths |
| `cx_px`, `cy_px` | two scalars, pixels | the principal point, the pixel where the lens axis meets the image |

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
and the depth pixels it was made from, which *Judging Candidates* needs to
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

**Data structure: <a id="colourframe" class="def">ColourFrame</a>**

A [ColourFrame](#colourframe) (`ColourFrame`) is the image the color camera takes at
the same moment as a [Depth Image](#depth-image). *Judging Candidates* cuts from it the
tile its classifier scores, and *Naming Objects* cuts each [Candidate](#candidate) out of
it and asks a vision-language model what it shows.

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
7. *labels* ← CLUSTER-LABELS(*points*), with *cell_m* = 0.03 m and
   *min_cell_points* = 3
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
- **Inputs:** *cell_m*, the grid cell side, m
- **Inputs:** *min_cell_points*, the points a cell needs to count as occupied
- **Outputs:** (N,) the group number of each point, 0 for a point whose cell
  is not occupied

1. *cells* ← for each point, the grid cell of side *cell_m* that its *x*
   and *y* fall in
2. *counts* ← for each cell of the grid, the number of points in *cells*
   that name it
3. *grid_labels* ← the cells with *counts* ≥ *min_cell_points*, numbered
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
  objects.** It has no notion of class; telling them apart is left to
  *Judging Candidates* and to *Checking Objects against the Map and the
  Camera*, which tests each entry of the object list against the lidar map
  and the [Depth Images](#depth-image).
- **Thin vertical features can pass.** A seam between two wall panels,
  4 mm wide, was proposed as a [Candidate](#candidate) 0.30 m tall (results file).

## References

[1] A. Rosenfeld and J. L. Pfaltz, "Sequential operations in digital
picture processing," *Journal of the ACM* 13(4), 471–494, 1966.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| Proposer | `dome_semantic/discovery/proposer.py` | `ProposerTuning`, `Intrinsics`, `Candidate`, `Cluster`, `drop_depth_steps`, `depth_to_points`, `propose`, `propose_clusters`, `cluster_labels`, `describe` |

Checked against commit `4ab224a`.
