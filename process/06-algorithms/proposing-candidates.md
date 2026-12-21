---
system: "One Depth Image and the camera's fixed pose on the robot go in; Candidates standing on the floor, relative to the robot, come out"
touches:
  - dome_semantic/discovery/proposer.py
checked: "0ad70bb"
---

# Proposing Candidates from a Depth Image

## Abstract

The discovery chain needs, from each *Depth Image* (one image from the
depth camera, a distance at every pixel), a list of what stands on the
floor, without a fixed list of classes. A trained detector reports only
the classes it was trained on. The *Proposer* uses geometry alone:
anything compact that rises from the floor is a *Candidate*.

**Approach.** Each depth pixel is turned into a point relative to the
robot. Points above a floor cut and within a trusted range are counted
onto a *Top-Down Grid* of 3 cm cells, and touching occupied cells are
grouped into *Clusters* by connected-component labeling [1]. Clustering
from above, rather than in the image, keeps apart two physical objects
that stand apart on the floor even when one hides part of the other in the
picture. A Cluster is a Candidate when it reaches the floor, lies within a
size band, and is not cut off by the edge of the image.

**Inputs and outputs.** The input is one Depth Image from the depth
camera, with the camera's lens parameters and its fixed pose on the robot.
The output is a list of Candidates, each with a center on the floor
relative to the robot, a size and a height, which the Placement stage puts
on the map.

## The chain

The Proposer is a single stage.

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Proposer | one Depth Image; its lens parameters; the camera's pose on the robot | Candidates relative to the robot at the moment of the Depth Image | the floor is flat and level, so it lies at height 0 in the robot's frame; the camera's pose includes its true height and pitch; depth is distance along the lens axis |

The floor assumption carries the most weight. A floor cut of 4 cm is what
separates physical objects from floor: a camera pitch error or a sloping
floor that raises the floor above the cut makes false Candidates of it,
and one that lowers it hides low objects (inferred from the method, not
measured).

## Stage: the Proposer

### The idea

Turn every depth pixel into a point relative to the robot, keep the points
that stand above the floor and are near enough to trust, and cluster them
as seen from above. A Cluster that reaches the floor, is of a plausible
size and lies wholly inside the picture becomes a Candidate.

Two filters protect the clustering. Along the outline of a near physical
object, stereo depth reports distances between the object and what is
behind it; seen from above, those points bridge the gap. Pixels on such
depth borders are therefore dropped first. And a Cluster that runs out of
the picture is only partly seen, so its size is unknown; it is dropped.

### The data structures

The inputs:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `depth_mm` | array (360, 640) of unsigned 16-bit integers | mm | the Depth Image: at each pixel, the distance along the lens axis to the surface seen through it. 0 means no reading: the surface was too dark, shiny or plain, or only one of the camera's two lenses saw it |
| `intrinsics` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px` | pixels | the focal lengths (457.7 for this image size) and the principal point, the pixel where the lens axis meets the image. With a depth they turn a pixel into a point |
| `camera_in_base` | array (4, 4) | m and rotation | the camera's fixed pose in the robot's frame, whose origin is on the floor under the robot's center, x ahead, y left, z up. It carries the lens height and the camera's pitch |

The intermediates, for the N pixels that have a reading:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `points` | array (N, 3) | m | one point (x, y, z) per pixel, in the robot's frame |
| `rows`, `cols` | two arrays (N,) | pixels | the pixel each point came from |
| `counts` | array (cells ahead, cells left) | count | the Top-Down Grid: the floor around the robot cut into 3 cm cells, each holding the number of points above it at any height. A cell with 3 or more is occupied |
| `labels` | array (N,) | none | the number of each point's Cluster, 0 for none. A Cluster is the points of a group of occupied cells that touch, corners included |

A **Candidate** (`Candidate`) is the output, one per Cluster that passes:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `x_m`, `y_m` | two scalars | m | the center of the Cluster's bounding box on the floor: ahead, left |
| `range_m` | scalar | m | the distance from the robot's center to that point, along the floor |
| `width_m`, `depth_m` | two scalars | m | the extent across the view (y) and along it (x) |
| `height_m` | scalar | m | the height of the highest point above the floor |
| `point_count` | scalar | count | the number of depth pixels in the Cluster |
| `size_m` | scalar | m | the largest of `width_m`, `depth_m` and `height_m` |

Only the face toward the camera is seen, so `depth_m` is usually too
small, and the center lies nearer the robot than the physical object's
true center, by up to half its depth.

A real example, the Fresca can in the figure below (computed on `disc3`
for an earlier version of this explainer). Along one row of the Depth
Image, the depth goes from no reading to the can:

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

The Cluster holds 5,040 points. Its Candidate: `x_m` 0.62, `y_m` 0.07,
`width_m` 0.09, `depth_m` 0.12, `height_m` 0.14, `size_m` 0.14.

### The algorithms

```python
def drop_depth_steps(depth_mm):
    """
    Remove the pixels that lie on a border between near and far.

    Inputs:
        depth_mm  the Depth Image, mm, 0 = no reading
    Outputs:
        depth_mm  a copy, with border pixels set to 0
    """
    nearest  = min_filter_3x3(depth_mm, missing_counts_as=+inf)
    farthest = max_filter_3x3(depth_mm)
    return where(farthest - nearest > 50, 0, depth_mm)    # 5 cm

def depth_to_points(depth_mm, intrinsics, camera_in_base):
    """
    Turn every pixel with a reading into a point in the robot's frame.

    Inputs:
        depth_mm        the Depth Image, mm
        intrinsics      fx_px, fy_px, cx_px, cy_px of that image
        camera_in_base  the camera's 4×4 pose on the robot
    Outputs:
        points          (N, 3) m, x ahead, y left, z up from the floor
        rows, cols      (N,) the pixel each point came from
    """
    rows, cols = nonzero(depth_mm)
    z = depth_mm[rows, cols] / 1000
    in_camera = ((cols - cx_px) * z / fx_px, (rows - cy_px) * z / fy_px, z)
    return camera_in_base @ in_camera, rows, cols

def propose(depth_mm, intrinsics, camera_in_base):
    """
    The Candidates standing on the floor in one Depth Image.

    Inputs:
        depth_mm, intrinsics, camera_in_base  as above
    Outputs:
        candidates  a list of Candidate, possibly empty, in no order
    """
    depth_mm = drop_depth_steps(depth_mm)
    points, rows, cols = depth_to_points(depth_mm, intrinsics, camera_in_base)
    keep = (0.04 <= points.z <= 1.0) & (0.3 <= hypot(points.x, points.y) <= 2.0)
    points, rows, cols = points[keep], rows[keep], cols[keep]
    on_edge = (cols < 60) | (cols >= width - 3) | (rows < 3)
    labels = cluster_labels(points, cell=0.03, min_cell_points=3)
    for cluster in groups_of(labels):                     # 0 = no Cluster
        if (cluster.size() >= 40
                and not on_edge[cluster].any()
                and points[cluster].z.min() <= 0.10):
            c = describe(points[cluster])
            if 0.05 <= c.size_m <= 1.5:
                yield c

def cluster_labels(points, cell, min_cell_points):
    """
    Number the points by the touching occupied cells of the Top-Down Grid.

    Inputs:
        points           (N, 3) m; only x and y are used
        cell             grid cell side, m
        min_cell_points  points a cell needs to count as occupied
    Outputs:
        labels           (N,) the Cluster number of each point, 0 for a
                         point whose cell is not occupied
    """
    counts = histogram2d(points.x, points.y, cell)
    grid_labels = connected_components(counts >= min_cell_points, neighbors=8)
    return grid_labels[cell_of(points)]

def describe(points):
    """
    Measure one Cluster.

    Inputs:
        points     (N, 3) m, the Cluster's points, N ≥ 1
    Outputs:
        candidate  its bounding box: center on the floor, width, depth,
                   height above the floor, point count
    """
    lo, hi = points.min(axis=0), points.max(axis=0)
    x_m, y_m = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    return Candidate(x_m, y_m, range_m=hypot(x_m, y_m),
                     width_m=hi.y - lo.y, depth_m=hi.x - lo.x,
                     height_m=hi.z, point_count=len(points))
```

`range_m` is measured along the floor from the robot's center, not from
the lens, so that it means the same as a distance on the map. The center
is that of the bounding box, not the mean of the points, because the mean
is pulled toward wherever the surface is sampled most densely: in the
`counts` table above, two cells of the can hold 3,733 of its 5,040 points.
`height_m` is measured from the floor, not from the Cluster's lowest
point, because the lowest 4 cm are cut away as floor.

The edge test leaves out the bottom of the image: a physical object near
the robot is cut off there and is still worth proposing. It covers a wide
band down the left, 60 of 640 columns, because there the two lenses barely
overlap and depth is missing or wrong.

![The Proposer on one color picture from disc3](img/proposing-candidates-disc3.png)

*One frame of `disc3`, as the color camera saw it, with each Cluster's
depth pixels shaded where they fall in the picture; the two images line
up within about 20 pixels. Green: Candidates, labeled with their
`size_m`: the Fresca can (0.14 m), the red block (0.31 m), and the monitor
and desk (0.74 m), which are real things on the floor too. Orange:
Clusters of 40 points or more that were dropped, each reason labeled
once. The white tape on the floor is under the 4 cm floor cut and is not
proposed. Drawn with the offline prototype, which gives the same
Candidates as the package on every frame of `disc3`.*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `min_height_m`, the floor cut | 0.04 m | a guess with margin: the floor reads within 6 mm of zero out to 1 m; carpet and far depth are rougher |
| `max_height_m`, the tallest point kept | 1.0 m | from the code: nothing on the floor that the low camera sees whole is taller |
| `min_range_m`, `max_range_m`: the range band | 0.3 to 2.0 m | seen on `disc1`: nearer, a physical object is mostly below the image; beyond 2 m, furniture breaks into fragments |
| `max_depth_step_m`, the depth-border spread | 0.05 m | fitted to `disc1`, best of 0.03, 0.05 and 0.10 m: unmatched Candidates fell from 5.1 to 3.9 a frame (results file) |
| `cell_m`, the grid cell | 0.03 m | about the depth error at 2 m |
| `min_cell_points`, points for an occupied cell | 3 | a guess: fewer lets stray points join a physical object to what is behind it |
| `min_points`, points for a Cluster | 40 | a guess |
| `max_base_height_m`, the highest a Cluster's lowest point may be | 0.10 m | a guess |
| `min_size_m`, `max_size_m`: the size band | 0.05 to 1.5 m | from the design |
| `edge_margin_px`, the edge band at the top and right | 3 pixels | from the code; not tuned |
| `left_margin_px`, the left band | 60 of 640 columns | measured on `disc1`: the first 20 columns have a reading in a quarter of their pixels, the first 60 in under two thirds, against over four fifths in the middle (results file) |

### What it gets wrong on its own

- **A physical object close in front of a wall merges with it.** The gap
  is one or two cells, about the depth error at 1.5 m. On `disc1` the
  Fresca can, 10 cm in front of a wall end, came out at its own size in 21
  of 68 frames. In a still recording at 1.5 m from a wall, two cans 0 and
  10 cm from it merged with the wall into one Cluster that ran off the
  image, so neither was proposed; at 1.0 m the 10 cm can was proposed
  alone (results file).
- **Anything under 4 cm is floor**: a pen, a 2 cm piece of trash.
- **Strips of floor make false Candidates.** Rows at the bottom of the
  image, 0.31 m away, and the line where the floor meets what is behind
  it, 1.4 to 1.9 m away, read 5 to 6 cm high (results file).
- **It reports walls, furniture and clutter as readily as free-standing
  objects.** It has no notion of class; telling them apart is left to
  later stages.
- **Thin vertical features can pass.** A seam between two wall panels,
  4 mm wide, was proposed as a Candidate 0.30 m tall (results file).

## Results

A *sheet object* is a physical object laid out and measured for the
recording.

| Check | Recording | Outcome | Source |
|---|---|---|---|
| Sheet objects found, frames in view between 0.5 and 2 m | `disc1` | 46 to 96 % per sheet object; misses include objects hidden by others, which are not modeled. Measured before the depth-border filter and the left band | results file |
| False Candidates per frame | `disc1` | 5.1 before the depth-border filter, 3.9 after; most were real things not on the sheet | results file |
| The package against the prototype | `disc3` | the same 4,288 Candidates over 1,009 frames | port check, re-run |
| Cost on the robot's computer | `sun01` | 51 ms a frame, about 2 Candidates a frame | results file |

## References

[1] A. Rosenfeld and J. L. Pfaltz, "Sequential operations in digital
picture processing," *Journal of the ACM* 13(4), 471–494, 1966.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| Proposer | `dome_semantic/discovery/proposer.py` | `ProposerTuning`, `Intrinsics`, `Candidate`, `drop_depth_steps`, `depth_to_points`, `propose`, `cluster_labels`, `describe` |
