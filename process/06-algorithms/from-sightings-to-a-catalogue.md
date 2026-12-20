---
system: "Sightings and depth frames placed in the map frame, and the lidar occupancy map, go in; a catalogue of objects comes out, each with its centre, size, promotion, whether it is on a wall, and its hit and miss counts"
touches:
  - dome_semantic/discovery/objects.py
  - dome_semantic/discovery/structure.py
  - dome_semantic/discovery/see_through.py
checked: "e359c21"
---

# From sightings to a catalogue

## Abstract

The geometric proposer reports, frame by frame, anything compact that
stands on the floor. One physical object therefore yields hundreds of
sightings, scattered by depth and pose error, alongside sightings of walls,
furniture and noise. A list of sightings is not a list of objects: it
must be grouped, filtered for persistence, and checked against evidence
that the object is not there.

**Approach.** Sightings are grouped by nearest-neighbour gating [1]: a
sighting joins the nearest object whose centre lies within that object's
*gate*, a radius equal to the object's size, held between 0.20 and
0.40 m. An object is promoted once it has been seen from two distinct
viewpoints. Each promoted object is
compared with the lidar occupancy grid [2] to flag those that lie on a long
occupied segment, a wall. Finally, every depth frame votes on each object
in view: a *hit* when the camera sees something at the object's place, a
*miss* when it sees past it. This is the free-space evidence used in
occupancy mapping [2] and in change detection between visits [3]. An
object with more misses than hits is dropped.

**Inputs and outputs.** The inputs are placed sightings and placed depth
frames, both produced by the placement stage, and the occupancy grid
maintained by the SLAM system. The output is a catalogue of objects, each
with a centre, size, height, viewpoint count, promotion, wall flag, and
hit and miss counts. The catalogue is intended for the mission layer,
which does not yet consume it.

## The chain

```mermaid
flowchart LR
    S[placed sightings] --> A[1 · association and promotion]
    A --> C[(catalogue)]
    G[occupancy grid] --> W[2 · wall check]
    C --> W
    V[placed depth frames] --> H[3 · hit and miss votes]
    C --> H
    W --> C
    H --> C
```

Stages 2 and 3 read the catalogue that stage 1 builds and add to its
objects; neither reads the other's result.

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| 1. Association and promotion | placed sightings, in time order | the catalogue: tracked objects, each with a centre, size, viewpoint count and promotion the sightings of one object scatter by less than its gate, 0.20 to 0.40 m; two objects stand further apart than the smaller one's gate |
| 2. Wall check | each promoted object's centre; the occupancy grid | whether the object lies on a wall | walls appear in the grid as occupied pieces at least 0.40 m long; no free-standing object does |
| 3. Hit and miss votes | placed depth frames; every object, as it stands when the frame is placed | hit and miss counts per object; dropped when misses outnumber hits | the object's centre and size from stage 1 cover where it stands, to within 0.05 m; the object did not move |

The assumption of stage 3 on stage 1 is the tightest: a centre placed
wrongly, or a size inflated by merged sightings, turns hits into misses.

## Stage 1: association and promotion

### The idea

Each sighting joins the existing object it is closest to, provided it lies
within that object's *gate*: a radius around the object's centre. A
sighting that falls in no gate starts a new object. A fixed small gate
splits a large object, whose sides are seen from different directions at
different places; a fixed large gate merges neighbours. The gate is
therefore the object's own size, held between 0.20 and 0.40 m. After each
batch of sightings, objects that have drifted to overlap are joined.

Noise tends to repeat from one place: a strip of floor at the bottom of
the image, seen while the robot turns. A real object is seen again after
the robot has moved. An object is therefore *promoted*, counted as real,
only after five sightings from two distinct viewpoints.

### The data structures

A **placed sighting** (`Sighting`) comes from the placement stage:
`stamp_s` (s), `map_xy_m` (the candidate's centre in the map frame, m),
`robot_xy_m` (the robot's position in the map frame at that moment, m),
`size_m` (the candidate's largest dimension, m) and `height_m` (its
highest point above the floor, m). A real example from `sun01`, the first
sighting of the Fresca can: centre (−1.11, 0.38), robot at (0.00, 0.00),
size 0.13 m, height 0.13 m.

A **tracked object** (`TrackedObject`):

| Field | Holds | Unit |
|---|---|---|
| `sightings` | its sightings, in time order | list |
| `xy_m` | its centre: the mean of its sightings' centres | (m, m) |
| `size_m`, `height_m` | the median of its sightings' sizes and heights | m |
| `viewpoint_count` | how many distinct viewpoints it was seen from, at least 1 | count |
| `is_promoted` | whether it counts as real | bool |
| `hit_frames`, `miss_frames` | stage 3's votes, 0 until a frame votes | count |

The centre is a mean so that it moves smoothly as sightings arrive; size
and height are medians so that a few sightings merged with a wall behind
the object do not inflate them.

The **catalogue** (`ObjectCatalogue`) is the list of tracked objects. An
object is never deleted from it, only joined to another.

Real values from `sun01`, at the end of the run:

| Object | Sightings | Viewpoints | Size | Gate | Promoted |
|---|---|---|---|---|---|
| little box | 110 | 5 | 0.15 m | 0.20 m | yes |
| big box | 35 | 5 | 0.31 m | 0.31 m | yes |
| tape measure | 49 | 5 | 0.07 m | 0.20 m | yes |
| a false object at (0.05, 0.23) | 7 | 3 | 0.11 m | 0.20 m | yes |

### The algorithms

```python
def gate_for(obj):
    """
    The object's gate radius: its size, held within fixed limits.

    Inputs:
        obj      a tracked object
    Outputs:
        gate     radius around obj.xy_m, m
    """
    return min(0.40, max(0.20, obj.size_m))

def add(catalogue, s):
    """
    Join one sighting to the nearest object in gates, or start one.

    Inputs:
        catalogue  the tracked objects so far
        s          one placed sighting, later than any already added
    Outputs:
        none       s is in exactly one object
    """
    nearest, best = None, 1.0              # 1.0 = exactly at the gate
    for obj in catalogue:
        gates = distance(obj.xy_m, s.map_xy_m) / gate_for(obj)
        if gates <= best:
            nearest, best = obj, gates
    if nearest is None:
        nearest = catalogue.new_object()
    nearest.add(s)

def settle(catalogue):
    """
    Join overlapping objects, then decide promotion.

    Inputs:
        catalogue  the tracked objects after a batch of add() calls
    Outputs:
        none       no two objects closer than the smaller one's gate;
                   viewpoint_count and is_promoted current
    """
    while (pair := first_pair_closer_than_smaller_gate(catalogue)):
        keep, drop = pair
        keep.take_sightings_and_votes_of(drop)
        catalogue.remove(drop)             # sizes changed: search again
    for obj in catalogue:
        obj.viewpoint_count = count_viewpoints(obj)
        obj.is_promoted = (len(obj.sightings) >= 5
                           and obj.viewpoint_count >= 2)

def count_viewpoints(obj):
    """
    Count the distinct places and directions obj was seen from.

    Inputs:
        obj      a tracked object
    Outputs:
        n        viewpoints, at least 1
    """
    kept = []                              # (robot position, bearing)
    for s in obj.sightings:
        bearing = direction(obj.xy_m, s.robot_xy_m)
        if all(distance(s.robot_xy_m, p) >= 0.5
               or angle_between(bearing, b) >= 30°
               for p, b in kept):
            kept.append((s.robot_xy_m, bearing))
    return len(kept)
```

Distance is measured in gates, not metres, so that a small object beside
a large one is not outbid by the large one's wider reach. The joining test
uses the smaller gate of the pair: with the larger one, a can joined the
end of a wall 0.3 m behind it (measured on `disc1`, results file).

In the replay that feeds a recording in time order, the sightings placed
after each key scan are added in time order and the catalogue is then
settled once. The live caller is not yet built.

### What it depends on

| Threshold | Value | How it was chosen |
|---|---|---|
| Gate equal to the object's size | | fitted to `disc1`: with half or three quarters of the size as the gate, the 0.3 m box stays split into 4 or 3 objects |
| Smallest gate | 0.20 m | the fixed gate of the first attempt, kept as the floor; not tuned |
| Largest gate | 0.40 m | fitted to `disc1`: without it, the middle box absorbs a neighbour and moves from 0.05 to 0.13 m off |
| Joining on the smaller gate | | fitted to `disc1`: on the larger, the Fresca can joins a wall end and the middle box a neighbour, 0.15 to 0.19 m off |
| Sightings to promote | 5 | from the design, not tuned |
| Viewpoints to promote | 2 | from the design, not tuned |
| A new viewpoint | 0.5 m apart or 30° apart | from the design, not tuned |

All three gate choices were then held unchanged on `disc3` and `sun01`
(results files).

### What it gets wrong on its own

- **One wall or one chair becomes several objects.** Its pieces lie
  further apart than the 0.40 m gate. On `disc1`, 19 real unlisted
  objects were 12 things (results file).
- **A sighting's centre is the near face, not the middle.** The proposer
  sees only the side facing the camera. Viewpoints on opposite sides pull
  the mean back towards the middle; one viewpoint leaves it short by up to
  half the object's depth (from the proposer's design; not measured
  here).
- **A sighting never changes object.** Once joined, it stays, even if the
  object's centre later moves away from it; only whole objects are
  joined.
- **An object seen from one place is never promoted**, however often: the
  6 cm ball on `disc1`, 24 sightings from one viewpoint (results file).
  Conversely, three junk sightings once gave it a false second viewpoint.
- **Promotion can be lost.** It is recomputed on every settle, and the
  viewpoint count depends on bearings from the current centre (read from
  the code; not observed).

## Stage 2: the wall check

### The idea

The proposer reports walls as readily as objects, and the lidar map
already holds the walls. "Is this spot occupied" is not the test: the
lidar sees a box too. What distinguishes a wall is length. Occupied cells
that touch form a *piece*; an object that lies near a long piece is on a
wall. The result is a flag on the object, not a removal.

### The data structures

The **occupancy grid** comes from the SLAM system: a 2-D grid of square
cells of side `cell_m` (0.05 m on these recordings), each occupied or not,
with the map position of cell (0, 0). From it the stage builds, once per
grid:

| Field | Holds | Unit |
|---|---|---|
| `centre_xy_m` | the centre of every occupied cell | (N, 2) m |
| `piece_length_m` | for each occupied cell, the longer side of the bounding box of its piece | (N,) m |

Pieces are 8-connected: cells that touch at a corner belong together.

### The algorithms

```python
def build(grid):
    """
    Group the occupied cells into pieces and measure each piece.

    Inputs:
        grid            occupancy grid: occupied flags, cell_m, origin
    Outputs:
        centre_xy_m     centre of each occupied cell, m
        piece_length_m  longer bounding-box side of each cell's piece, m
    """
    pieces = connected_components(grid.occupied, neighbours=8)
    for cell in occupied cells:
        centre_xy_m[cell] = grid.origin + (cell.index + 0.5) * grid.cell_m
        box = bounding_box(pieces[cell])
        piece_length_m[cell] = grid.cell_m * max(box.rows, box.cols)

def is_on_wall(xy_m):
    """
    Whether a position lies on a long occupied piece.

    Inputs:
        xy_m     an object's centre in the map frame
    Outputs:
        on_wall  True when the nearest occupied cell is within reach and
                 its piece is long enough to be a wall
    """
    nearest = argmin(distance(centre_xy_m, xy_m))
    return (distance(centre_xy_m[nearest], xy_m) <= 0.15
            and piece_length_m[nearest] >= 0.40)
```

### What it depends on

| Threshold | Value | How it was chosen |
|---|---|---|
| Reach | 0.15 m | fitted to `disc1` |
| Shortest wall piece | 0.40 m | fitted to `disc1`, where the box's piece was 0.25 m and the shortest wall piece marked 0.45 m: a thin margin (results file) |

### What it gets wrong on its own

- **A row of objects, or one long object, is a wall.** Two record sleeves
  side by side on `disc1` made a piece 0.65 m long and were marked
  (results file).
- **A sheet object can be marked.** On `sun01` the 0.31 m big box is
  marked as on a wall (run of the package chain for this doc; see the
  figure). Why its piece reaches 0.40 m has not been traced.
- **A wall broken into short pieces passes as an object.** The grid
  breaks walls; one wall on `disc1` lay on a piece of a single cell.
- **Only the nearest cell counts.** An object nearer a short fragment than
  a long wall is not marked, even if the wall is within reach (read from
  the code).

## Stage 3: hit and miss votes

### The idea

Sightings are evidence for an object; nothing so far is evidence against.
A depth frame whose view passes through an object's place and shows the
floor or wall beyond it says that nothing stands there. Each object is
modelled as an upright cylinder on the floor, projected into each depth
frame as a window of pixels. Each reading in the window is placed back in
the room and classified, and the frame casts one vote: *hit* or *miss*.
An object with more misses than hits is dropped. A dropped object keeps
its sightings and votes: further hits bring it back, and its later
sightings join it rather than start a new object.

### The data structures

A **placed depth frame** (`DepthView`) comes from the placement stage:
`depth_mm` (rows × columns, distance along the lens axis in mm, 0 where
there is no reading), `intrinsics` (focal lengths and principal point,
pixels; focal length 457.7 px across for the 640 × 360 image) and
`camera_in_map` (the camera's 4×4 pose in the map frame).

The **cylinder** (`Cylinder`) stands for one object: `centre_xy_m` (its
centre), `radius_m` (half its size plus 0.05 m of slack for position
error) and `height_m`.

The **window** is the block of pixels the cylinder covers: rows from its
top down to the floor cut (4 cm), columns its width either side of its
centre. Each reading in the window is one of:

| Class | Meaning |
|---|---|
| *present* | above the floor cut and inside the cylinder, with tolerance |
| *through* | not present, and further from the camera than the cylinder's far side |
| *in front* | nearer than the cylinder's near side |

The **verdict** (`Verdict`) of one frame on one object: *hit*, *miss*,
*blocked* (something in front hides the place), or *unknown*. A frame in
which the object's place is out of the picture or outside the range band
gives no verdict.

Real counts from `sun01`, at the end of the run:

| Object | Hits | Misses | Dropped |
|---|---|---|---|
| Diet Coke can | 44 | 0 | no |
| little box | 121 | 1 | no |
| tape measure | 47 | 5 | no |
| false object at (0.05, 0.23) | 2 | 37 | yes |

### The algorithms

```python
def verdict(cyl, view):
    """
    What one depth frame says about one object.

    Inputs:
        cyl      the object's cylinder in the map frame
        view     one placed depth frame
    Outputs:
        v        hit, miss, blocked or unknown; None when the object's
                 place is not in view
    """
    window, z = project(cyl, view)         # z: depth of the centre, m
    if window is None:                     # out of picture, or z outside
        return None                        # 0.3–2.0 m, or in left band
    depth, points = readings_in_map(window, view)
    if len(depth) < 5:
        return UNKNOWN
    tol = 2 * z**2 / (view.fx * 0.075)     # two stereo depth steps
    present = (points.z >= 0.04) & (horizontal_distance(points, cyl.centre)
                                    <= cyl.radius + tol)
    through = ~present & (depth > z + cyl.radius + tol)
    in_front = depth < z - cyl.radius - tol
    if mean(present) >= 0.10:  return HIT
    if mean(through) >= 0.50:  return MISS
    if mean(in_front) >= 0.50: return BLOCKED
    return UNKNOWN

def add_votes(catalogue, view):
    """
    Let one depth frame vote on every object in the catalogue.

    Inputs:
        catalogue  every tracked object, promoted or not, as it stands
        view       one placed depth frame
    Outputs:
        none       each object in view gains a hit or a miss, or nothing
    """
    for obj in catalogue:
        cyl = Cylinder(obj.xy_m, obj.size_m / 2 + 0.05, obj.height_m)
        v = verdict(cyl, view)
        if v is HIT:    obj.hit_frames += 1
        elif v is MISS: obj.miss_frames += 1

def is_dropped(obj):
    """
    Whether an object is dropped.

    Inputs:
        obj      a tracked object
    Outputs:
        dropped  True when its misses outnumber its hits
    """
    return obj.miss_frames > obj.hit_frames
```

The depth tolerance grows with the square of range, as stereo depth error
does: one step of disparity is z²/(f·b), with f the focal length and b the
0.075 m baseline. At 1 m the tolerance is 0.06 m; at 2 m, 0.23 m
(computed from the formula). A hit needs only a tenth of the window
present because a thin object fills little of its window.

In the same replay, after the catalogue is settled, every frame placed at
that key scan votes on every object. Offline, every frame of a recording is
counted against each object's final place; on `sun01` both remove the same
five objects (run of the package chain for this doc).

### What it depends on

None of the numbers was fitted to a recording (from the code):

| Threshold | Value | How it was chosen |
|---|---|---|
| Floor cut, range band, left band | 0.04 m; 0.3–2.0 m; 60 columns | the proposer's, so the check looks where the proposer looks |
| Position slack | 0.05 m | the position error of the sheet objects on `disc3`, 0.04 to 0.09 m |
| Depth tolerance | 2 stereo steps | from the camera's geometry |
| Share present for a hit | 0.10 | set before the experiment |
| Share through for a miss, or in front for blocked | 0.50 | set before the experiment |
| Fewest readings | 5 | set before the experiment |

### What it gets wrong on its own

- **A moved object is dropped where it was, and nothing says where it
  went.** The can knocked over on `disc1` was dropped: 16 hits, 68
  misses (results file).
- **A thin object in an oversized cylinder is seen through.** A single
  chair caster on `disc3` was dropped; either the chair moved, or a
  0.14 m cylinder plus slack is much wider than a caster. Not resolved
  (results file).
- **An object hidden behind another survives.** Its frames are blocked,
  which vote neither way: object 17 on `disc1`, 0.3 m behind the box,
  19 hits, 1 miss, 11 blocked (results file).
- **A misplaced real object is dropped**, since its recorded place is
  empty: the dehumidifier glimpse on `disc1` (results file).
- **Early votes are cast against a moving centre.** Live, a frame votes on
  the object as it stands when the frame is placed, before later
  sightings have settled its centre and size (read from the code).

## Results

All from the offline prototype, which gives the same objects and votes as
the package on `disc3` (port check, re-run for the placement doc), unless
marked.

| Recording | Association and promotion | Wall check | Hit and miss votes |
|---|---|---|---|
| `disc1` | 4 of 5 sheet objects promoted, one object each; the fifth, the ball, seen from one viewpoint | 10 of 11 wall objects marked; 2 record sleeves marked wrongly; no sheet object marked | 4 of 4 promoted sheet objects kept; 3 of 4 "nothing there" dropped; the knocked-over can dropped |
| `disc3` | 6 of 6 sheet objects, one object each, all promoted, 0.04 to 0.09 m from their place once the start offset is removed | 24 of the 49 unlisted promoted objects marked | 6 of 6 sheet objects kept; 14 dropped: 12 rightly, 1 a person walking through, 1 a real chair caster |
| `sun01`, held out | 6 of 6 sheet objects found; 43 objects promoted | 17 of 43 marked, the big box among them (package, this doc) | 6 of 6 kept; 5 dropped, all rightly; the live votes drop the same 5 (package, this doc) |

On `disc3`, the port check drops 13 objects, not 14: it associates only
the 2,781 sightings before the last key scan, against 4,288 for the result
above.

![The catalogue on sun01](img/catalogue-sun01.png)

*The catalogue at the end of `sun01`, as the package builds it, with
sightings and frames fed in time order. Dark squares: occupied cells of the
lidar map. Blue crosses: the six objects on the sheet, turned 162° to the
map by the robot's heading at the start of the recording. Green circles:
promoted objects kept, drawn at their measured size. Orange squares:
promoted objects marked as on a wall, among them the big box. Red crosses:
promoted objects dropped by the votes; none is a sheet object, and all
five were judged rightly dropped from the camera's pictures (results
file). Grey dots: objects never promoted.*

## References

[1] Y. Bar-Shalom and T. E. Fortmann, *Tracking and Data Association*,
Academic Press, 1988.

[2] A. Elfes, "Using occupancy grids for mobile robot perception and
navigation," *Computer* 22(6), 46–57, 1989.

[3] R. Ambruş, N. Bore, J. Folkesson and P. Jensfelt, "Meta-rooms:
Building and maintaining long term spatial models in a dynamic world,"
*IEEE/RSJ International Conference on Intelligent Robots and Systems*,
2014.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| 1. Association and promotion | `dome_semantic/discovery/objects.py` | `Sighting`, `TrackedObject`, `gate_for`, `ObjectCatalogue.add`, `ObjectCatalogue.settle`, `count_viewpoints` |
| 2. Wall check | `dome_semantic/discovery/structure.py` | `StructureMap`, `StructureMap.is_structure` |
| 3. Hit and miss votes | `dome_semantic/discovery/see_through.py` | `Cylinder`, `DepthView`, `window_px`, `frame_verdict`, `add_votes`, `is_dropped` |
