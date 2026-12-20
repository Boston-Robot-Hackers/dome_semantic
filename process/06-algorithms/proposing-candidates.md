---
system: "One depth image and the camera's fixed pose on the robot go in; candidate objects standing on the floor, relative to the robot, come out"
touches:
  - dome_semantic/discovery/proposer.py
checked: "9528cba"
---

# Proposing candidates from a depth image

## Abstract

The discovery chain needs, from each depth image, a list of the things
standing on the floor, without a fixed list of classes. A trained detector
reports only the classes it was trained on. The proposer uses geometry
alone: anything compact that rises from the floor is a candidate.

**Approach.** Each depth pixel is turned into a point relative to the
robot. Points above a floor cut and within a trusted range are counted
onto a top-down grid of 3 cm cells, and touching occupied cells are
grouped by connected-component labelling [1]. Clustering from above,
rather than in the image, keeps apart two things that stand apart on the
floor even when one hides part of the other in the picture. A cluster is a
candidate when it reaches the floor, lies within a size band, and is not
cut off by the edge of the image.

**Inputs and outputs.** The input is one image from the depth camera,
with the camera's lens parameters and its fixed pose on the robot. The
output is a list of candidates, each with a centre on the floor relative
to the robot, a size and a height, which the placement stage puts on the
map.

## The chain

The proposer is a single stage.

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Proposer | one depth image; its lens parameters; the camera's pose on the robot | candidates relative to the robot at the moment of the image | the floor is flat and level, so it lies at height 0 in the robot's frame; the camera's pose includes its true height and pitch; depth is distance along the lens axis |

The floor assumption carries the most weight. A floor cut of 4 cm is what
separates objects from floor: a camera pitch error or a sloping floor that
raises the floor above the cut makes false candidates of it, and one that
lowers it hides low objects (inferred from the method, not measured).

## Stage: the proposer

### The idea

Turn every depth pixel into a point relative to the robot, keep the points
that stand above the floor and are near enough to trust, and cluster them
as seen from above. A cluster that reaches the floor, is of a plausible
size and lies wholly inside the picture becomes a candidate.

Two filters protect the clustering. Along the outline of a near thing,
stereo depth reports distances between the thing and what is behind it;
seen from above, those points bridge the gap. Pixels on such depth borders
are therefore dropped first. And a cluster that runs out of the picture is
only partly seen, so its size is unknown; it is dropped.

### The data structures

**`depth_mm`**, the depth image: 360 rows by 640 columns of unsigned
16-bit integers, each the distance along the lens axis to the surface seen
through that pixel, in mm. 0 means no reading: the surface was too dark,
shiny or plain, or only one of the camera's two lenses saw it.

**`intrinsics`**: the focal lengths `fx_px`, `fy_px` (457.7 px for this
image size) and the principal point `cx_px`, `cy_px` (the pixel where the
lens axis meets the image). Together with a depth they turn a pixel into a
point.

**`camera_in_base`**: the camera's fixed 4×4 pose in the robot's frame,
whose origin is on the floor under the robot's centre, x ahead, y left,
z up. It carries the lens height and the camera's pitch.

**`points`**: one point (x, y, z) per pixel with a reading, in metres in
the robot's frame, each keeping its pixel's row and column.

**`grid`**: the floor around the robot cut into 3 cm cells, each holding
the number of points above it, at any height. A cell with 3 or more points
is occupied.

**`cluster`**: a group of occupied cells that touch, corners included,
with all their points.

**`Candidate`**, the output:

| Field | Holds | Unit |
|---|---|---|
| `x_m`, `y_m` | centre of the cluster's bounding box on the floor: ahead, left | m |
| `range_m` | distance from the robot's centre to that point, along the floor | m |
| `width_m`, `depth_m` | extent across the view (y) and along it (x) | m |
| `height_m` | height of the highest point above the floor | m |
| `point_count` | number of depth pixels in the cluster | count |
| `size_m` | the largest of width, depth and height | m |

Only the face towards the camera is seen, so `depth_m` is usually too
small, and the centre lies nearer the robot than the object's true centre,
by up to half its depth.

A real example, the Fresca can in the figure below (computed on `disc3`
for an earlier version of this explainer). Along one row of the image, the
depth goes from no reading to the can:

| Column | 226 | 227 | 228 | 229 | 230 | 231 | 232 | 233 |
|---|---|---|---|---|---|---|---|---|
| `depth_mm`, row 206 | 0 | 0 | 0 | 0 | 503 | 503 | 503 | 503 |

Points per 3 cm cell around the can, ahead upwards and left to the left,
the robot below; a cell under 3 counts as empty:

| | | | | | |
|---|---|---|---|---|---|
| 0 | 1 | 0 | 0 | 0 | 0 |
| 0 | 6 | 3 | 0 | 0 | 0 |
| 0 | 331 | 100 | 385 | 4 | 0 |
| 0 | 241 | 2163 | 1570 | 14 | 0 |
| 0 | 0 | 48 | 133 | 0 | 0 |
| 0 | 0 | 0 | 42 | 0 | 0 |

The cluster holds 5,040 points. Its candidate: centre 0.62 m ahead and
0.07 m left, width 0.09 m, depth 0.12 m, height 0.14 m, size 0.14 m.

### The algorithms

```python
def drop_depth_steps(depth_mm):
    """
    Remove the pixels that lie on a border between near and far.

    Inputs:
        depth_mm  the depth image, mm, 0 = no reading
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
        depth_mm        the depth image, mm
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
    The candidates standing on the floor in one depth image.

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
    for cluster in clusters_from_above(points, cell=0.03, min_points=3):
        if (cluster.size() >= 40
                and not on_edge[cluster].any()
                and points[cluster].z.min() <= 0.10):
            c = describe(points[cluster])
            if 0.05 <= c.size_m <= 1.5:
                yield c

def clusters_from_above(points, cell, min_points):
    """
    Group points by the touching occupied cells of a top-down grid.

    Inputs:
        points      (N, 3) m; only x and y are used
        cell        grid cell side, m
        min_points  points a cell needs to count as occupied
    Outputs:
        clusters    lists of point indices, one per group of occupied
                    cells that touch, corners included
    """
    counts = histogram2d(points.x, points.y, cell)
    labels = connected_components(counts >= min_points, neighbours=8)
    return group_points_by(labels[cell_of(points)])       # 0 = no cluster

def describe(points):
    """
    Measure one cluster.

    Inputs:
        points     (N, 3) m, the cluster's points, N ≥ 1
    Outputs:
        candidate  its bounding box: centre on the floor, width, depth,
                   height above the floor, point count
    """
    lo, hi = points.min(axis=0), points.max(axis=0)
    centre = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2)
    return Candidate(centre, width=hi.y - lo.y, depth=hi.x - lo.x,
                     height=hi.z, point_count=len(points))
```

Range is measured along the floor from the robot's centre, not from the
lens, so that it means the same as a distance on the map. The centre is
that of the bounding box, not the mean of the points, because the mean is
pulled towards wherever the surface is sampled most densely. Height is
measured from the floor, not from the cluster's lowest point, because the
lowest 4 cm are cut away as floor.

The edge test leaves out the bottom of the image: an object near the robot
is cut off there and is still worth proposing. It covers a wide band down
the left, 60 of 640 columns, because there the two lenses barely overlap
and depth is missing or wrong.

![The proposer on one colour picture from disc3](img/proposing-candidates-disc3.png)

*One frame of `disc3`, as the colour camera saw it, with each cluster's
depth pixels shaded where they fall in the picture; the two images line
up within about 20 pixels. Green: candidates, labelled with their size:
the Fresca can (0.14 m), the red block (0.31 m), and the monitor and desk
(0.74 m), which are real things on the floor too. Orange: clusters of 40
points or more that were dropped, each reason labelled once. The white tape
on the floor is under the 4 cm floor cut and is not proposed. Drawn with
the offline prototype, which gives the same candidates as the package on
every frame of `disc3`.*

### What it depends on

| Threshold | Value | How it was chosen |
|---|---|---|
| Floor cut | 0.04 m | a guess with margin: the floor reads within 6 mm of zero out to 1 m; carpet and far depth are rougher |
| Range band | 0.3 to 2.0 m | seen on `disc1`: nearer, an object is mostly below the image; beyond 2 m, furniture breaks into fragments |
| Depth-border spread | 0.05 m | fitted to `disc1`, best of 0.03, 0.05 and 0.10 m: unmatched candidates fell from 5.1 to 3.9 a frame (results file) |
| Grid cell | 0.03 m | about the depth error at 2 m |
| Points for an occupied cell | 3 | a guess: fewer lets stray points join an object to what is behind it |
| Points for a cluster | 40 | a guess |
| Lowest point | 0.10 m | a guess |
| Size band | 0.05 to 1.5 m | from the design |
| Left band | 60 of 640 columns | measured on `disc1`: the first 20 columns have a reading in a quarter of their pixels, the first 60 in under two thirds, against over four fifths in the middle (results file) |

### What it gets wrong on its own

- **A thing close in front of a wall merges with it.** The gap is one or
  two cells, about the depth error at 1.5 m. On `disc1` the Fresca can,
  10 cm in front of a wall end, came out at its own size in 21 of 68
  frames. In a still recording at 1.5 m from a wall, two cans 0 and 10 cm
  from it merged with the wall into one cluster that ran off the image,
  so neither was proposed; at 1.0 m the 10 cm can was proposed alone
  (results file).
- **Anything under 4 cm is floor**: a pen, a 2 cm piece of trash.
- **Strips of floor make false candidates.** Rows at the bottom of the
  image, 0.31 m away, and the line where the floor meets what is behind
  it, 1.4 to 1.9 m away, read 5 to 6 cm high (results file).
- **It reports walls, furniture and clutter as readily as objects.** It
  has no notion of class; telling them apart is left to later stages.
- **Thin vertical features can pass.** A seam between two wall panels,
  4 mm wide, was proposed as a candidate 0.30 m tall (results file).

## Results

| Check | Recording | Outcome | Source |
|---|---|---|---|
| Sheet objects found, frames in view between 0.5 and 2 m | `disc1` | 46 to 96 % per object; misses include objects hidden by others, which are not modelled. Measured before the depth-border filter and the left band | results file |
| False candidates per frame | `disc1` | 5.1 before the depth-border filter, 3.9 after; most were real things not on the sheet | results file |
| The package against the prototype | `disc3` | the same 4,288 candidates over 1,009 frames | port check, re-run |
| Cost on the robot's computer | `sun01` | 51 ms a frame, about 2 candidates a frame | results file |

## References

[1] A. Rosenfeld and J. L. Pfaltz, "Sequential operations in digital
picture processing," *Journal of the ACM* 13(4), 471–494, 1966.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| Proposer | `dome_semantic/discovery/proposer.py` | `ProposerTuning`, `Intrinsics`, `Candidate`, `drop_depth_steps`, `depth_to_points`, `propose`, `cluster_labels`, `describe` |
