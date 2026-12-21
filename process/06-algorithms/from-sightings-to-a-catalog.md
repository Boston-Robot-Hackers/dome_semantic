---
system: "Sightings and Depth Frames placed in the map frame, and the lidar Occupancy Grid, go in; a Catalog of Objects comes out, each with its center, size, promotion, its Map Ruling (on a wall, in unknown space, or neither), and its Hit and Miss counts"
touches:
  - dome_semantic/discovery/objects.py
  - dome_semantic/discovery/structure.py
  - dome_semantic/discovery/see_through.py
  - dome_semantic/discovery/live_chain.py
checked: "e7ce993"
---

# From Sightings to a Catalog

## Abstract

The *Proposer*, the stage that finds compact shapes standing on the floor
in one Depth Image, reports each shape as a *Candidate*. A Candidate placed
on the map is a *Sighting*. One physical object yields hundreds of
Sightings, scattered by depth and pose error, alongside Sightings of
walls, furniture and noise. A list of Sightings is not a list of objects:
it must be grouped, filtered for persistence, and checked against evidence
that the object is not there.

**Approach.** Sightings are grouped into *Objects* by nearest-neighbor
gating [1]: a Sighting joins the nearest Object whose center lies within
that Object's *Gate*, a radius equal to the Object's size, held between
0.20 and 0.40 m. An Object is promoted once it has been seen from two
distinct *Viewpoints*. Each Object is compared with the lidar *Occupancy
Grid* [2] and ruled out when it lies on a long occupied segment, a wall,
or in a cell the lidar has never seen. Finally, every *Depth Frame* votes
on each Object in view: a *Hit* when the camera sees something at the
Object's place, a *Miss* when it sees past it. This is the free-space
evidence used in occupancy mapping [2] and in change detection between
visits [3]. An Object with more Misses than Hits is dropped.

**Inputs and outputs.** The inputs are Sightings and Depth Frames, both
produced by the Placement stage, and the Occupancy Grid maintained by the
SLAM system. The output is the *Catalog*: the list of Objects, each with
a center, size, height, Viewpoint count, promotion, Map Ruling, and Hit
and Miss counts. The Catalog is intended for the mission layer, which does
not yet consume it.

## The chain

```mermaid
flowchart LR
    S[Sightings] --> A[1 · Association and Promotion]
    A --> C[(Catalog)]
    G[Occupancy Grid] --> W[2 · Map Check]
    C --> W
    V[Depth Frames] --> H[3 · Hit and Miss Votes]
    C --> H
    W --> C
    H --> C
```

Stages 2 and 3 read the Catalog that stage 1 builds and add to its
Objects; neither reads the other's result.

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| 1. Association and Promotion | Sightings, in time order | the Catalog: Objects, each with a center, size, Viewpoint count and promotion | the Sightings of one physical object scatter by less than its Gate, 0.20 to 0.40 m; two physical objects stand further apart than the smaller one's Gate |
| 2. Map Check | every Object's center; the Occupancy Grid | each Object's Map Ruling: on a wall, in unknown space, or neither | walls appear in the Occupancy Grid as occupied Pieces at least 0.40 m long; no free-standing object does; the lidar has seen the cell every physical object stands in |
| 3. Hit and Miss Votes | Depth Frames; every Object, as it stands when the Depth Frame is placed | Hit and Miss counts per Object; dropped when Misses outnumber Hits | the Object's center and size from stage 1 cover where the physical object stands, to within 0.05 m; the physical object did not move |

The assumption of stage 3 on stage 1 is the tightest: a center placed
wrongly, or a size inflated by merged Sightings, turns Hits into Misses.

## Stage 1: Association and Promotion

### The idea

Each Sighting joins the existing Object it is closest to, provided it lies
within that Object's *Gate*: a radius around the Object's center. A
Sighting that falls in no Gate starts a new Object. A fixed small Gate
splits a large physical object, whose sides are seen from different
directions at different places; a fixed large Gate merges neighbors. The
Gate is therefore the Object's own size, held between 0.20 and 0.40 m.
After each batch of Sightings, Objects that have drifted to overlap are
joined.

Noise tends to repeat from one place: a strip of floor at the bottom of
the image, seen while the robot turns. A real object is seen again after
the robot has moved. A *Viewpoint* is a place or direction the robot saw
the Object from, distinct from every earlier one. An Object is *promoted*,
counted as real, only after five Sightings from two Viewpoints.

### The data structures

A **Sighting** (`Sighting`) is the input, one per Candidate, from the
Placement stage:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `stamp_s` | scalar | s | when the Depth Image was taken |
| `map_xy_m` | pair (x, y) | m | the Candidate's center in the map frame |
| `robot_xy_m` | pair (x, y) | m | the robot's position in the map frame at that moment |
| `size_m` | scalar | m | the Candidate's largest dimension |
| `height_m` | scalar | m | its highest point above the floor |

A real Sighting from `sun01`, the first of the Fresca can: `map_xy_m`
(−1.11, 0.38), `robot_xy_m` (0.00, 0.00), `size_m` 0.13, `height_m` 0.13.

An **Object** (`TrackedObject`) is a group of Sightings taken to be one
physical object:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `object_id` | scalar | none | a number given when the Object is made and kept for good |
| `sightings` | list of Sighting | none | its Sightings, in time order |
| `xy_m` | pair (x, y) | m | its center: the mean of its Sightings' `map_xy_m` |
| `size_m` | scalar | m | the median of its Sightings' `size_m` |
| `height_m` | scalar | m | the median of its Sightings' `height_m` |
| `viewpoint_count` | scalar | count | how many Viewpoints it was seen from, at least 1 |
| `is_promoted` | boolean | none | whether it counts as real |
| `structure` | scalar | none | stage 2's Map Ruling: "wall", "unknown", or missing when the Occupancy Grid does not rule the Object out, or none has arrived |
| `hit_frames` | scalar | count | stage 3's Hits, 0 until a Depth Frame votes |
| `miss_frames` | scalar | count | stage 3's Misses, 0 until a Depth Frame votes |

`xy_m` is a mean so that it moves smoothly as Sightings arrive; `size_m`
and `height_m` are medians so that a few Sightings merged with a wall
behind the physical object do not inflate them.

The **Catalog** (`ObjectCatalogue`) is the output:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `objects` | list of Object | none | every Object so far; one is never deleted, only joined to another |

Promotion, the Map Ruling and dropping are three independent marks. An
Object is *kept* when it is promoted, has no Map Ruling and is not
dropped.

Real values from `sun01`, at the end of the run:

| Object | Sightings | Viewpoints | `size_m` | Gate | Promoted |
|---|---|---|---|---|---|
| little box | 110 | 5 | 0.15 m | 0.20 m | yes |
| big box | 35 | 5 | 0.31 m | 0.31 m | yes |
| tape measure | 49 | 5 | 0.07 m | 0.20 m | yes |
| a false Object at (0.05, 0.23) | 7 | 3 | 0.11 m | 0.20 m | yes |

### The algorithms

```python
def gate_for(obj):
    """
    The Object's Gate radius: its size, held within fixed limits.

    Inputs:
        obj      an Object
    Outputs:
        gate     radius around obj.xy_m, m
    """
    return min(0.40, max(0.20, obj.size_m))

def add(catalog, s):
    """
    Join one Sighting to the nearest Object in Gates, or start one.

    Inputs:
        catalog  the Catalog so far
        s        one Sighting, later than any already added
    Outputs:
        none     s is in exactly one Object
    """
    nearest, best = None, 1.0              # 1.0 = exactly at the Gate
    for obj in catalog.objects:
        gates = distance(obj.xy_m, s.map_xy_m) / gate_for(obj)
        if gates <= best:
            nearest, best = obj, gates
    if nearest is None:
        nearest = catalog.new_object()     # with the next object_id
    nearest.add(s)

def settle(catalog):
    """
    Join overlapping Objects, then decide promotion.

    Inputs:
        catalog  the Catalog after a batch of add() calls
    Outputs:
        none     no two Objects closer than the smaller one's Gate;
                 viewpoint_count and is_promoted current
    """
    while (pair := first_pair_closer_than_smaller_gate(catalog)):
        keep, drop = pair                  # keep: the older Object
        keep.take_sightings_and_votes_of(drop)
        catalog.objects.remove(drop)       # sizes changed: search again
    for obj in objects_with_sightings_gained_since_last_settle(catalog):
        obj.viewpoint_count = count_viewpoints(obj)
        obj.is_promoted = (len(obj.sightings) >= 5
                           and obj.viewpoint_count >= 2)

def count_viewpoints(obj):
    """
    Count the distinct places and directions obj was seen from.

    Inputs:
        obj      an Object
    Outputs:
        n        Viewpoints, at least 1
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

Distance is measured in Gates, not meters: the distance to each Object is
divided by that Object's Gate, so closeness is judged relative to the
Object's size. The Sightings of a large physical object lie on its faces,
far from its center; those of a small one lie close to it (inferred; the
effect of this choice was not measured on its own). With the two Gates
from `sun01`, a Sighting 0.15 m from the big box (Gate 0.31 m) and 0.12 m
from the tape measure (Gate 0.20 m) is 0.48 Gates from the first and 0.60
from the second, and joins the big box. In meters it would join the tape
measure (computed; the two distances are chosen for illustration).

The joining test in `settle` uses the smaller Gate of the pair: with the
larger one, a can joined the end of a wall 0.3 m behind it (measured on
`disc1`, results file).

An Object that gained no Sightings, by `add` or by a join, keeps its
`viewpoint_count` and `is_promoted`: both depend only on its Sightings
(read from the code).

The Placement stage releases Sightings in batches. The Sightings of a
batch are added in time order and the Catalog is then settled once. The
same order holds when a recording is replayed and when the robot drives
(read from the code).

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| The Gate equals the Object's `size_m` (a rule, not a number) | | fitted to `disc1`: with half or three quarters of the size as the Gate, the 0.3 m box stays split into 4 or 3 Objects |
| `gate_m`, the smallest Gate | 0.20 m | the fixed Gate of the first attempt, kept as the floor; not tuned |
| `max_gate_m`, the largest Gate | 0.40 m | fitted to `disc1`: without it, the middle box absorbs a neighbor and moves from 0.05 to 0.13 m off |
| Joining on the smaller Gate (a rule, not a number) | | fitted to `disc1`: on the larger, the Fresca can joins a wall end and the middle box a neighbor, 0.15 to 0.19 m off |
| `min_sightings`, Sightings to promote | 5 | from the design, not tuned |
| `min_viewpoints`, Viewpoints to promote | 2 | from the design, not tuned |
| `viewpoint_distance_m`, `viewpoint_angle_deg`: a new Viewpoint | 0.5 m apart or 30° apart | from the design, not tuned |

The three Gate choices were then held unchanged on `disc3` and `sun01`
(results files).

### What it gets wrong on its own

- **One wall or one chair becomes several Objects.** Its parts lie
  further apart than the 0.40 m Gate. On `disc1`, 19 real unlisted
  Objects were 12 physical things (results file).
- **A Sighting's center is the near face, not the middle.** The Proposer
  sees only the side facing the camera. Viewpoints on opposite sides pull
  the mean back toward the middle; one Viewpoint leaves it short by up to
  half the physical object's depth (from the Proposer's design; not
  measured here).
- **A Sighting never changes Object.** Once joined, it stays, even if the
  Object's center later moves away from it; only whole Objects are
  joined.
- **An Object seen from one place is never promoted**, however often: the
  6 cm ball on `disc1`, 24 Sightings from one Viewpoint (results file).
  Conversely, three junk Sightings once gave it a false second Viewpoint.
- **Promotion can be lost.** `is_promoted` is recomputed whenever the
  Object gains Sightings, and `viewpoint_count` depends on bearings from
  the current `xy_m`, which those Sightings move (read from the code; not
  observed).

## Stage 2: the Map Check

### The idea

The Proposer reports walls as readily as free-standing objects, and the
lidar map already holds the walls. "Is this spot occupied" is not the
test: the lidar can see a box too. What distinguishes a wall is length.
Occupied cells that touch form a *Piece*; an Object that lies near a long
Piece is on a wall.

The map gives a second test. The lidar sweeps the floor the camera looks
at, so the cell a physical object stands in has been seen: it is free or
occupied (inferred; measured for nine Objects below). An Object whose
center lies in a cell the lidar has never seen, or off the grid, has been
placed behind a wall or past the map's edge.

The result is the Object's *Map Ruling*: "wall", "unknown", or none. It is
a mark, not a removal, and it is not final. An Object's center moves as
Sightings join it and the map grows, so every Object is judged again after
each batch and whenever a new Occupancy Grid arrives, and a Map Ruling
that no longer holds is cleared.

### The data structures

The **Occupancy Grid** is the input, from the SLAM system:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `values` | array (rows, cols) | none | for each square cell, −1 when the lidar has never seen it, otherwise 0 to 100; a cell is occupied at 65 or more |
| `cell_m` | scalar | m | the side of one cell; 0.05 on these recordings |
| `origin_xy_m` | pair (x, y) | m | the map position of the corner of cell (0, 0); rows run along y, columns along x |

Until the first Occupancy Grid arrives, no Object has a Map Ruling.

Real values from `live1221c`, at the end of the run: 145 × 252 cells, of
which 1,007 are occupied, 11,141 free and 24,392 never seen (counted on
the run's saved map for this doc).

From it the stage builds, once per Occupancy Grid, the **Piece table**
(`StructureMap`). The last two fields have one entry per occupied cell,
N in all:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `is_unknown` | array (rows, cols) of boolean | none | whether the lidar has never seen each cell |
| `centre_xy_m` | array (N, 2) | m | the center of each occupied cell in the map frame |
| `piece_length_m` | array (N,) | m | for each occupied cell, the longer side of the bounding box of its Piece |

Pieces are 8-connected: cells that touch at a corner belong together.

### The algorithms

```python
def build(grid):
    """
    Mark the unseen cells; group the occupied cells into Pieces.

    Inputs:
        grid            the Occupancy Grid
    Outputs:
        is_unknown      whether each cell was never seen
        centre_xy_m     center of each occupied cell, m
        piece_length_m  longer bounding-box side of each cell's Piece, m
    """
    is_unknown = grid.values < 0
    is_occupied = grid.values >= 65
    pieces = connected_components(is_occupied, neighbors=8)
    for cell in occupied cells:
        centre_xy_m[cell] = grid.origin_xy_m + (cell.index + 0.5) * grid.cell_m
        box = bounding_box(pieces[cell])
        piece_length_m[cell] = grid.cell_m * max(box.rows, box.cols)

def is_unmapped(xy_m):
    """
    Whether a position lies in a cell the lidar has never seen.

    Inputs:
        xy_m      a position in the map frame
    Outputs:
        unmapped  True when the cell holding xy_m is unknown, or xy_m is
                  off the grid
    """
    col, row = floor((xy_m - grid.origin_xy_m) / grid.cell_m)
    return off_grid(row, col) or is_unknown[row, col]

def is_on_wall(xy_m):
    """
    Whether a position lies on a long occupied Piece.

    Inputs:
        xy_m     a position in the map frame
    Outputs:
        on_wall  True when the nearest occupied cell is within reach and
                 its Piece is long enough to be a wall; False when no
                 cell is occupied
    """
    nearest = argmin(distance(centre_xy_m, xy_m))
    return (distance(centre_xy_m[nearest], xy_m) <= 0.15
            and piece_length_m[nearest] >= 0.40)

def judge(catalog):
    """
    Give every Object its Map Ruling from the newest Occupancy Grid.

    Inputs:
        catalog  the Catalog: every Object, promoted or not
    Outputs:
        none     each obj.structure is "unknown", "wall" or None
    """
    for obj in catalog.objects:
        if is_unmapped(obj.xy_m):   obj.structure = "unknown"
        elif is_on_wall(obj.xy_m):  obj.structure = "wall"
        else:                       obj.structure = None
```

The unknown test comes first, so the two Map Rulings never overlap: an
Object in a never-seen cell within reach of a wall is "unknown".

On `live1221c` the centers of all nine kept Objects lie in free cells
(measured on the run's saved map for this doc). The four the user named
as placed objects (two cans and two boxes, 0.09 to 0.18 m in size) have
their nearest occupied cell 0.19 to 0.71 m away: the lidar did not record
them at all. The likely reason is that its scan plane passes above them
(inferred, not measured).

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `reach_m`, how near the nearest occupied cell must be | 0.15 m | fitted to `disc1` |
| `min_structure_m`, the shortest Piece that counts as a wall | 0.40 m | fitted to `disc1`, where the box's Piece was 0.25 m and the shortest wall Piece marked 0.45 m: a thin margin (results file) |
| `OCCUPIED_AT`, the grid value from which a cell is occupied | 65 | the default of the tool that saves the SLAM system's maps; not tuned |

### What it gets wrong on its own

- **A row of physical objects, or one long one, is a wall.** Two record
  sleeves side by side on `disc1` made a Piece 0.65 m long and were marked
  (results file).
- **A sheet object can be marked.** On `sun01` the 0.31 m big box is
  marked as on a wall (run of the package chain for an earlier version of
  this doc; see the second figure). Why its Piece reaches 0.40 m has not
  been traced.
- **Short structure passes as a free-standing object.** The Occupancy
  Grid breaks walls; one wall on `disc1` lay on a Piece of a single cell.
  On `live1221c` Object 52 is kept 0.10 m from a Piece 0.25 m long, and
  the user names one of Objects 52 and 69 as sitting on a pillar (results
  file; distances measured for this doc).
- **The margin is one cell.** Object 68 on `live1221c` is within reach,
  0.14 m from a Piece 0.35 m long: one more 0.05 m cell in that Piece
  would rule it "wall" (measured for this doc).
- **Only the nearest cell counts.** An Object nearer a short fragment than
  a long wall is not marked, even if the wall is within reach (read from
  the code).
- **An Object ahead of the map is "unknown" for a while.** If the camera
  places an Object before the lidar map covers its cell, the Map Ruling
  stands until a later Occupancy Grid clears it (read from the code; not
  observed).
- **A Map Ruling stops nothing.** A ruled-out Object still takes
  Sightings, is promoted and is voted on (read from the code).

## Stage 3: Hit and Miss Votes

### The idea

Sightings are evidence for an Object; nothing so far is evidence against.
A Depth Frame whose view passes through an Object's place and shows the
floor or wall beyond it says that nothing stands there. Each Object is
modeled as an upright *Cylinder* on the floor, projected into each Depth
Frame as a *Window* of pixels. Each reading in the Window is placed back
in the room and classified, and the Depth Frame gives one *Verdict*. A
Hit or a Miss is counted as a vote. An Object with more Misses than Hits
is dropped. A dropped Object keeps its Sightings and votes: further Hits
bring it back, and its later Sightings join it rather than start a new
Object.

### The data structures

A **Depth Frame** (`DepthView`) is the input, from the Placement stage:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `depth_mm` | array (rows, cols); 360 × 640 here | mm | distance along the lens axis at each pixel; 0 where there is no reading |
| `intrinsics` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px` | pixels | focal lengths and principal point; `fx_px` is 457.7 for this image |
| `camera_in_map` | array (4, 4) | m and rotation | the camera's pose in the map frame |

The **Cylinder** (`Cylinder`) stands for one Object:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `centre_xy_m` | pair (x, y) | m | the Object's `xy_m` |
| `radius_m` | scalar | m | half the Object's `size_m`, plus 0.05 m of slack for position error |
| `height_m` | scalar | m | the Object's `height_m` |

The **Window** is the block of pixels the Cylinder covers in one Depth
Frame. It is missing when the Cylinder's center is out of the picture or
outside the range band:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `row_lo`, `row_hi` | two scalars | pixels | rows from the Cylinder's top down to the floor cut, 0.04 m above the floor |
| `col_lo`, `col_hi` | two scalars | pixels | columns one `radius_m` either side of the Cylinder's center |
| `centre_depth_m` | scalar | m | distance along the lens axis to the Cylinder's center |

The **readings** are the Window's pixels that have a reading, M in all:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `depth_m` | array (M,) | m | each reading's distance along the lens axis |
| `points` | array (M, 3) | m | each reading as a point (x, y, z) in the map frame; z is height above the floor |

The **Verdict** (`Verdict`) is the output for one Depth Frame and one
Object. It is one of four values, and missing when the Window is missing:

| Value | Meaning |
|---|---|
| *Hit* | at least a tenth of the readings are *present*: above the floor cut and inside the Cylinder, with tolerance |
| *Miss* | at least half are *through*: not present, and further from the camera than the Cylinder's far side |
| *blocked* | at least half are *in front*: nearer than the Cylinder's near side, so something hides the place |
| *unknown* | none of the above, or fewer than five readings |

Real counts from `sun01`, at the end of the run:

| Object | `hit_frames` | `miss_frames` | Dropped |
|---|---|---|---|
| Diet Coke can | 44 | 0 | no |
| little box | 121 | 1 | no |
| tape measure | 47 | 5 | no |
| false Object at (0.05, 0.23) | 2 | 37 | yes |

### The algorithms

```python
def verdict(cyl, view):
    """
    What one Depth Frame says about one Object.

    Inputs:
        cyl      the Object's Cylinder in the map frame
        view     one Depth Frame
    Outputs:
        v        Hit, Miss, blocked or unknown; None when the Window is
                 missing
    """
    window = project(cyl, view)
    if window is None:                     # out of picture, outside
        return None                        # 0.3–2.0 m, or in left band
    depth_m, points = readings(window, view)
    if len(depth_m) < 5:
        return UNKNOWN
    z = window.centre_depth_m
    tolerance_m = 2 * z**2 / (view.intrinsics.fx_px * 0.075)
    is_present = ((points.z >= 0.04)
                  & (horizontal_distance(points, cyl.centre_xy_m)
                     <= cyl.radius_m + tolerance_m))
    is_through = ~is_present & (depth_m > z + cyl.radius_m + tolerance_m)
    is_in_front = depth_m < z - cyl.radius_m - tolerance_m
    if mean(is_present) >= 0.10:  return HIT
    if mean(is_through) >= 0.50:  return MISS
    if mean(is_in_front) >= 0.50: return BLOCKED
    return UNKNOWN

def add_votes(catalog, view):
    """
    Let one Depth Frame vote on every Object in the Catalog.

    Inputs:
        catalog  the Catalog: every Object, promoted or not, as it stands
        view     one Depth Frame
    Outputs:
        none     each Object in view gains a Hit or a Miss, or nothing
    """
    for obj in catalog.objects:
        cyl = Cylinder(obj.xy_m, obj.size_m / 2 + 0.05, obj.height_m)
        v = verdict(cyl, view)
        if v is HIT:    obj.hit_frames += 1
        elif v is MISS: obj.miss_frames += 1

def is_dropped(obj):
    """
    Whether an Object is dropped.

    Inputs:
        obj      an Object
    Outputs:
        dropped  True when its Misses outnumber its Hits
    """
    return obj.miss_frames > obj.hit_frames
```

`tolerance_m` is two steps of stereo depth. It grows with the square of
range, as stereo depth error does: one step of disparity is z²/(f·b), with
f the focal length `fx_px` and b the 0.075 m baseline. At 1 m
`tolerance_m` is 0.06 m; at 2 m, 0.23 m (computed from the formula). A Hit
needs only a tenth of the Window present because a thin physical object
fills little of its Window.

The Placement stage releases Depth Frames in the same batches as
Sightings. Within a batch the order is fixed: the Sightings are added, the
Catalog is settled, every Depth Frame of the batch votes on every Object,
and stage 2 then judges every Object (read from the code). Offline, every
Depth Frame of a recording is instead counted against each Object's final
place; on `sun01` both remove the same five Objects (run of the package
chain for an earlier version of this doc).

### Tunable constants

None of the numbers was fitted to a recording (from the code):

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `floor_cut_m`; `min_range_m`, `max_range_m`; `left_margin_px` | 0.04 m; 0.3 m, 2.0 m; 60 columns | the Proposer's, so the check looks where the Proposer looks |
| `position_slack_m`, added to the Cylinder's radius | 0.05 m | the position error of the sheet objects on `disc3`, 0.04 to 0.09 m |
| `tolerance_steps`, the depth tolerance | 2 stereo steps | from the camera's geometry |
| `min_present_share`, the share present for a Hit | 0.10 | set before the experiment |
| `min_verdict_share`, the share through for a Miss, or in front for blocked | 0.50 | set before the experiment |
| `min_readings`, the fewest readings | 5 | set before the experiment |

### What it gets wrong on its own

- **A moved physical object is dropped where it was, and nothing says
  where it went.** The can knocked over on `disc1` was dropped: 16 Hits,
  68 Misses (results file).
- **A thin physical object in an oversized Cylinder is seen through.** A
  single chair caster on `disc3` was dropped; either the chair moved, or a
  0.14 m Cylinder plus slack is much wider than a caster. Not resolved
  (results file).
- **An Object hidden behind another survives.** Its Verdicts are blocked,
  which vote neither way: Object 17 on `disc1`, 0.3 m behind the box,
  19 Hits, 1 Miss, 11 blocked (results file).
- **A misplaced real Object is dropped**, since its recorded place is
  empty: the dehumidifier glimpse on `disc1` (results file).
- **Early votes are cast against a moving center.** While the robot
  drives, a Depth Frame votes on the Object as it stands when the Depth
  Frame is placed, before later Sightings have settled its `xy_m` and
  `size_m` (read from the code).
- **A false Object can collect only Hits.** Object 30 on `live1221c` has
  19 Sightings from 3 Viewpoints, 27 Hits and no Misses, and the user
  found nothing there. Not explained (results file).

## Results

The three recordings in the table are from the offline prototype, which
gives the same Objects and votes as the package on `disc3` (port check,
re-run for the Placement doc), unless marked. A *sheet object* is a
physical object laid out and measured for the recording. On these
recordings stage 2 applied the wall rule alone, once, to the promoted
Objects at the end of the run; the unknown rule has not been run on them.

| Recording | Association and Promotion | Wall rule | Hit and Miss Votes |
|---|---|---|---|
| `disc1` | 4 of 5 sheet objects promoted, one Object each; the fifth, the ball, seen from one Viewpoint | 10 of 11 Objects on walls marked; 2 record sleeves marked wrongly; no sheet object marked | 4 of 4 promoted sheet objects kept; 3 of 4 "nothing there" dropped; the knocked-over can dropped |
| `disc3` | 6 of 6 sheet objects, one Object each, all promoted, 0.04 to 0.09 m from their place once the start offset is removed | 24 of the 49 unlisted promoted Objects marked | 6 of 6 sheet objects kept; 14 Objects dropped: 12 rightly, 1 a person walking through, 1 a real chair caster |
| `sun01`, held out | 6 of 6 sheet objects found; 43 Objects promoted | 17 of 43 marked, the big box among them (package, earlier version of this doc) | 6 of 6 kept; 5 dropped, all rightly; the votes cast batch by batch drop the same 5 (package, earlier version of this doc) |

On `disc3`, the port check drops 13 Objects, not 14: it associates only
the 2,781 Sightings before the last Key Scan, against 4,288 for the result
above.

`live1221c` is the one run of the whole chain as the robot drives, with
both Map Rulings: about four minutes, driven by hand, no sheet (results
file). At the end the Catalog holds 84 Objects, 32 of them promoted at
some time; 19 are ruled "wall", 15 "unknown", and 27 are dropped. Nine
are kept. Every physical object the user placed is among the nine: two
soda cans, a wood box, a photo box and a red block. Of the other four,
one sits on a pillar, two may be a heater, and one (Object 30) is
nothing.

![The Catalog on live1221c](img/catalog-live1221c.png)

*The Catalog at the end of `live1221c`, on the Occupancy Grid of that
moment. Black cells are occupied, white free, gray never seen; grid lines
are 1 m apart and the green triangle is the robot's start. Each circle is
an Object, drawn at its `size_m`, with its `object_id` beside it. Green:
kept. Orange: ruled "wall". Purple: ruled "unknown"; most lie in the gray
beyond the right-hand wall. Red: dropped by the votes. Gray circles:
Objects with at least three Sightings that were never promoted.*

![The Catalog on sun01](img/catalog-sun01.png)

*The Catalog at the end of `sun01`, as the package built it with the wall
rule alone, with Sightings and Depth Frames fed in time order. Dark
squares: occupied cells of the Occupancy Grid. Blue crosses: the six sheet
objects, turned 162° to the map by the robot's heading at the start of the
recording. Green circles: promoted Objects kept, drawn at their measured
size. Orange squares: promoted Objects marked as on a wall, among them the
big box. Red crosses: promoted Objects dropped by the votes; none is a
sheet object, and all five were judged rightly dropped from the camera's
pictures (results file). Gray dots: Objects never promoted.*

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
| 1. Association and Promotion | `dome_semantic/discovery/objects.py` | `Sighting`, `TrackedObject`, `gate_for`, `ObjectCatalogue.add`, `ObjectCatalogue.settle`, `count_viewpoints` |
| 2. Map Check | `dome_semantic/discovery/structure.py` | `StructureMap`, `StructureMap.from_grid`, `StructureMap.is_unmapped`, `StructureMap.is_structure`, `StructureMap.verdict` |
| 2. Map Check, when it runs | `dome_semantic/discovery/live_chain.py` | `LiveChain.set_map`, `LiveChain.judge_structure` |
| 3. Hit and Miss Votes | `dome_semantic/discovery/see_through.py` | `Cylinder`, `DepthView`, `window_px`, `frame_verdict`, `add_votes`, `is_dropped` |
| The order within a batch, all stages | `dome_semantic/discovery/live_chain.py` | `LiveChain.place_held` |
