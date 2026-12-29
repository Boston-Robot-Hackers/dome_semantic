---
system: "The Catalog of Objects, the lidar Occupancy Grid and Depth Frames placed in the map frame go in; each Object's Map Ruling (on a wall, in unknown space, or neither) and its Hit and Miss counts come out"
version: 4
last_update: 2026-12-25
---

# Checking Objects against the Map and the Camera

*Version 4. Last updated 2026-12-25.*

## Abstract

The *Catalog* is the list of *Objects* that the Association and Promotion
stage of *From Sightings to a Catalog* builds by grouping *Sightings*, the
shapes the depth camera found standing on the floor, placed on the map. An
Object is promoted once it has been seen often enough from two places.
Promotion alone is not enough: a stretch of wall is seen as often as a
box, and a patch of depth noise seen from two places is promoted too.
Sightings are only evidence for an Object; nothing in the Catalog is
evidence against one.

**Approach.** Two independent checks add that evidence. The *Map Check*
compares each Object with the lidar *Occupancy Grid* and rules it out when
it lies on a long run of occupied cells, a wall, or in a region the lidar
has never seen that is too large to be the inside of a post. The *Hit and
Miss Votes* let every *Depth Frame*, a Depth
Image with the camera's pose on the map, vote on each Object in view: a
*Hit* when the camera sees something at the Object's place, a *Miss* when
it sees past it. An Object with more Misses than Hits is dropped. Neither
check deletes an Object, and both are repeated as the run goes on, so
either result can be reversed.

**Inputs and outputs.** The Catalog comes from Association and Promotion,
the Occupancy Grid from the SLAM system, and the Depth Frames from the
Placement stage of *Placing Sightings on the Map*, which puts each Depth
Image on the map through the robot's corrected pose. The outputs are two
marks on each Object: its *Map Ruling* and its Hit and Miss counts. An
Object is *kept* when it is promoted, has no Map Ruling and is not
dropped. Kept Objects are intended for the mission layer, which does not
yet consume them, and are the ones *Naming Objects* names, by showing
their pictures to a vision-language model.

This Mechanism is one of five in the label-free discovery chain. *The
Label-Free Discovery Chain*, the overview, shows how they connect.

## The stages

```mermaid
flowchart LR
    C[(Catalog)] --> W[1 · Map Check]
    G[Occupancy Grid] --> W
    C --> H[2 · Hit and Miss Votes]
    V[Depth Frames] --> H
    W -->|Map Ruling| C
    H -->|Hit and Miss counts| C
```

Both stages read the Catalog and add to its Objects; neither reads the
other's result.

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| 1. Map Check | every Object's Sightings; the Occupancy Grid | each Object's Map Ruling: on a wall, in unknown space, or neither | walls appear in the Occupancy Grid as occupied Pieces at least 0.40 m long; no free-standing object does, or touches one; the lidar has seen the cell every physical object stands in, unless it sees the object all round and the object is under 0.40 m across |
| 2. Hit and Miss Votes | Depth Frames; every Object, as it stands when the Depth Frame is placed | Hit and Miss counts per Object; dropped when Misses outnumber Hits | the Object's center and size cover where the physical object stands, to within 0.05 m; the physical object did not move |

The assumption of stage 2 is the tightest: a center placed wrongly, or a
size inflated by merged Sightings, turns Hits into Misses.

**Data structure: Object**

Both stages read these fields of an Object (`TrackedObject`), which
Association and Promotion maintains:

| Field | Kind | Holds |
|---|---|---|
| `sightings` | list of Sighting | its Sightings, in time order |
| `xy_m` | pair (x, y), m | its center: the mean of its Sightings' `map_xy_m` |
| `size_m` | scalar, m | the median of its Sightings' largest dimensions |
| `height_m` | scalar, m | the median of its Sightings' `height_m` |

and write these:

| Field | Kind | Holds |
|---|---|---|
| `structure` | scalar | stage 1's Map Ruling: "wall", "unknown", or missing when the Occupancy Grid does not rule the Object out, or none has arrived |
| `hit_frames` | scalar, count | stage 2's Hits, 0 until a Depth Frame votes |
| `miss_frames` | scalar, count | stage 2's Misses, 0 until a Depth Frame votes |

**Data structure: Sighting**

A Sighting (`Sighting`) is one shape the depth camera found standing on
the floor, placed on the map by the Placement stage, and kept in an
Object's `sightings`. Stage 1 reads two of its fields:

| Field | Kind | Holds |
|---|---|---|
| `map_xy_m` | pair (x, y), m | its center in the map frame |
| `height_m` | scalar, m | its highest point above the floor |

**Data structure: Depth Image**

A Depth Image is one image from the depth camera: a distance at every
pixel, `depth_mm`, with the lens parameters `intrinsics` (`Intrinsics`).
The code has no class for it; the two values travel together.

**Data structure: Catalog**

The Catalog (`ObjectCatalogue`) is the list of every Object so far, which
Association and Promotion builds; both stages go through it Object by
Object.

## Stage 1: the Map Check

### The idea

The Proposer, the stage of *Proposing Candidates from a Depth Image* that
finds compact shapes rising from the floor, reports walls as readily as
free-standing objects, and the lidar map, an Occupancy Grid [1], already
holds the walls. "Is this spot occupied" is not the test: the lidar can
see a box too. What distinguishes a wall is length. Occupied cells that
touch form a *Piece*; an Object that lies near a long Piece is on a wall.

The map gives a second test. The lidar sweeps the floor the camera looks
at, so the cell a physical object stands in has been seen: it is free or
occupied (inferred; measured for nine Objects below). An Object in a cell
the lidar has never seen, or off the grid, has been placed behind a wall
or past the map's edge.

There is one exception. The lidar never sees inside a thing it sees all
round, so a post appears in the map as a ring of occupied cells with
never-seen cells in the middle, and an Object placed on the post's center
would be ruled out. Never-seen cells that touch by a side form a *Patch*.
A Patch that does not reach the edge of the grid and is no larger than a
0.40 m square is the inside of something too small to be a wall, and
rules nothing out.

![The post of room2 on the Occupancy Grid](img/checking-objects-post-room2.png)

*The Occupancy Grid of `room2` around a post 0.17 m square; each cell is
0.05 m. Black cells are occupied, white free, gray never seen. Green
circle: the center of the Object found there. The four gray cells are one
Patch of 0.01 m², closed in by occupied and free cells.*

An Object is not judged at its center. Association sometimes joins the
Sightings of two neighbors, and the center then lies between them. The
Object is judged at its *usual-height place*: the mean position of the
Sightings whose height is within 30% of the Object's own, which leaves out
a taller or lower neighbor.

The result is the Object's *Map Ruling*: "wall", "unknown", or none. It is
a mark, not a removal, and it is not final. An Object's Sightings and the
map both grow, so every Object is judged again after each batch of
Sightings and whenever a new Occupancy Grid arrives, and a Map Ruling that
no longer holds is cleared.

### The data structures

**Data structure: Occupancy Grid**

The Occupancy Grid is the input, from the SLAM system:

| Field | Kind | Holds |
|---|---|---|
| `values` | array (rows, cols) | for each square cell, −1 when the lidar has never seen it, otherwise 0 to 100; a cell is occupied at 65 or more |
| `cell_m` | scalar, m | the side of one cell; 0.05 on these recordings |
| `origin_xy_m` | pair (x, y), m | the map position of the corner of cell (0, 0); rows run along y, columns along x |

Until the first Occupancy Grid arrives, no Object has a Map Ruling.

Real values from `live1221c`, at the end of the run: 145 × 252 cells, of
which 1,007 are occupied, 11,141 free and 24,392 never seen (counted on
the run's saved map).

**Data structure: Piece table**

From it the stage builds, once per Occupancy Grid, the Piece table
(`StructureMap`). The last two fields have one entry per occupied cell,
N in all:

| Field | Kind | Holds |
|---|---|---|
| `is_unknown` | array (rows, cols) of boolean | whether the lidar has never seen each cell |
| `unknown_patch_m2` | array (rows, cols), m² | for each cell, the area of its Patch: 0 for a cell that has been seen, infinite for a Patch that reaches the edge of the grid |
| `cell_m`, `origin_xy_m` | scalar; pair (x, y), m | as in the Occupancy Grid |
| `centre_xy_m` | array (N, 2), m | the center of each occupied cell in the map frame |
| `piece_length_m` | array (N,), m | for each occupied cell, the longer side of the bounding box of its Piece |

### The algorithms

**Algorithm 1. FROM-GRID.** Build the Piece table from an Occupancy Grid
(`structure.py:111`).

- **In:** *values*, *cell_m*, *origin_xy_m*, the Occupancy Grid
- **Out:** the Piece table

1. *is_unknown* ← the cells with *values* < 0
2. *is_occupied* ← the cells with *values* ≥ 65
3. *pieces* ← the cells of *is_occupied*, numbered by groups that touch,
   corners included (connected-component labeling, 8 neighbors)
4. *unknown_patch_m2* ← PATCH-AREAS-M2(*is_unknown*, *cell_m*)
5. **for each** occupied cell, at row *row* and column *col*, **do**
   1. its entry of *centre_xy_m* ← *origin_xy_m* + (*col* + 0.5,
      *row* + 0.5) · *cell_m*
   2. its entry of *piece_length_m* ← *cell_m* × the larger of the row
      count and the column count of the bounding box of its Piece

**Algorithm 2. PATCH-AREAS-M2.** Measure the Patch each cell belongs to
(`structure.py:58`).

- **In:** *is_unknown*, array (rows, cols) of boolean
- **In:** *cell_m*, the side of one cell, m
- **Out:** *unknown_patch_m2*, array (rows, cols), m²

1. *patches* ← the cells of *is_unknown*, numbered by groups that touch by
   a side (connected-component labeling, 4 neighbors)
2. *area_m2* of each Patch ← its number of cells · *cell_m*²
3. *area_m2* ← infinite, for each Patch with a cell in the first or last
   row or column of the grid
4. **return** for each cell the *area_m2* of its Patch, and 0 for a cell
   in no Patch

**Algorithm 3. IS-UNMAPPED.** Whether a position lies in unknown space: off the grid,
or in a Patch too large to be the inside of a small thing
(`structure.py:117`).

- **In:** *map_xy_m*, a position in the map frame, m
- **Out:** true or false

1. *col*, *row* ← (*map_xy_m* − *origin_xy_m*) / *cell_m*, rounded down
2. **if** *row*, *col* is off the grid **then return** true
3. **return** *unknown_patch_m2* at *row*, *col* > (0.40 m)²

**Algorithm 4. IS-STRUCTURE.** Whether a position lies on a long Piece
(`structure.py:134`).

- **In:** *map_xy_m*, a position in the map frame, m
- **Out:** true or false; false when no cell is occupied

1. *distance_m* ← the distance from *map_xy_m* to each entry of
   *centre_xy_m*
2. *nearest* ← the occupied cell with the smallest *distance_m*
3. **return** *distance_m* of *nearest* ≤ 0.15 m and *piece_length_m* of
   *nearest* ≥ 0.40 m

**Algorithm 5. VERDICT.** The Map Ruling for a position (`structure.py:126`).

- **In:** *map_xy_m*, a position in the map frame, m
- **Out:** "unknown", "wall" or none

1. **if** IS-UNMAPPED(*map_xy_m*) **then return** "unknown"
2. **if** IS-STRUCTURE(*map_xy_m*) **then return** "wall"
3. **return** none

**Algorithm 6. USUAL-HEIGHT-XY-M.** The Object's usual-height place
(`objects.py:140`).

- **In:** *tracked*, an Object
- **In:** *min_sightings*, the fewest agreeing Sightings that count
- **Out:** a position in the map frame, m

1. *agreeing_xy_m* ← the *map_xy_m* of each Sighting of *tracked* with
   |*sighting.height_m* − *tracked.height_m*| ≤ 0.3 · *tracked.height_m*
2. **if** *agreeing_xy_m* has fewer than *min_sightings* entries **then
   return** *tracked.xy_m*
3. **return** the mean of *agreeing_xy_m*

**Algorithm 7. JUDGE-STRUCTURE.** Give every Object its Map Ruling from the newest
Occupancy Grid (`label_free_discovery_pipeline.py:138`).

- **In:** *objects*, every Object of the Catalog, promoted or not
- **Out:** none; each *tracked.structure* is "unknown", "wall" or none

1. **if** no Occupancy Grid has arrived **then return**
2. **for each** *tracked* in *objects* **do**
   1. *place_xy_m* ← USUAL-HEIGHT-XY-M(*tracked*), with
      *min_sightings* = 5
   2. *tracked.structure* ← VERDICT(*place_xy_m*)

The unknown test comes first, so the two Map Rulings never overlap: an
Object in unknown space within reach of a wall is "unknown". An Object in
a small closed Patch goes on to the wall test. The post of `room2` passes
it: its ring is one Piece 0.25 m long, under the 0.40 m of a wall.

The Patch rule was introduced for that post, whose Object was ruled
"unknown". The limit was not fitted: across four recordings, the Patch
under the post is 0.01 m², and every other Object ruled "unknown" lies in
a Patch of 9 m² or more that reaches the edge of the grid (results file).
Replayed with the rule, the post and the column of `hard01` are kept, one
Object of `disc3` is kept, and two Objects of `sun01` change from
"unknown" to "wall" (results file).

The usual-height place was introduced for the second Fresca can of
`disc3`, which stood about 0.2 m from the end of a row of standing record
covers. One Object held both: 55 of its 119 Sightings have the can's
height, and the other 64 are mostly the covers, 0.32 m tall at the median.
Its center lay 0.13 m from the covers' occupied cells, inside the 0.15 m
reach, and the can was ruled "wall". The 55 Sightings of the can's own
height center 0.19 m away, outside it (results file). Replayed with both
rules, 4 of 42 Map Rulings change on `disc3` and none of 36 on `sun01`
(results file).

On `live1221c` the centers of all nine kept Objects lie in free cells
(measured on the run's saved map). The four the user named as placed
objects (two cans and two boxes, 0.09 to 0.18 m in size) have their
nearest occupied cell 0.19 to 0.71 m away: the lidar did not record them
at all. The likely reason is that its scan plane passes above them
(inferred, not measured).

![The Catalog on live1221c](img/catalog-live1221c.png)

*The Catalog at the end of `live1221c`, on the Occupancy Grid of that
moment. Black cells are occupied, white free, gray never seen; grid lines
are 1 m apart and the green triangle is the robot's start. Each circle is
an Object, drawn at its `size_m`, with its `object_id` beside it. Green:
kept. Orange: ruled "wall". Purple: ruled "unknown"; most lie in the gray
beyond the right-hand wall. Red: dropped by the votes of stage 2. Gray
circles: Objects with at least three Sightings that were never promoted.
The run predates the usual-height place and the Patch rule: each Object
was judged at its center, and any never-seen cell ruled it "unknown".*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `reach_m`, how near the nearest occupied cell must be | 0.15 m | fitted to `disc1` |
| `min_structure_m`, the shortest Piece that counts as a wall | 0.40 m | fitted to `disc1`, where the box's Piece was 0.25 m and the shortest wall Piece marked 0.45 m: a thin margin (results file). Its square, 0.16 m², is also the largest closed Patch that rules nothing out: reused, not fitted |
| `OCCUPIED_AT`, the grid value from which a cell is occupied | 65 | the default of the tool that saves the SLAM system's maps; not tuned |
| `SIZE_SLACK`, how far a Sighting's height may differ from the Object's and still agree | 0.3 of the Object's height | a guess, not tuned; it separated the can from the covers on `disc3` |
| `min_sightings`, the fewest agreeing Sightings for a usual-height place | 5 | the number of Sightings needed for promotion, reused; not tuned |

### What it gets wrong on its own

- **A row of physical objects, or one long one, is a wall.** Two record
  sleeves side by side on `disc1` made a Piece 0.65 m long and were marked
  (results file).
- **A physical object touching a wall is a wall.** On `name01` the big
  box, found 0.10 m from where it stood, touches the end of a low wall on
  the map; together they form one Piece 0.80 m long, and the box is ruled
  "wall" (results file). The big box of `sun01` is ruled "wall" too; the
  figure in *From Sightings to a Catalog* shows it. A rule that sets
  aside the cells under the Object was tried on the recordings: it brings
  back both boxes, and 19 other Objects that were not identified. It was
  not adopted (results file).
- **Short structure passes as a free-standing object.** The Occupancy
  Grid breaks walls; one wall on `disc1` lay on a Piece of a single cell.
  On `live1221c` Object 52 is kept 0.10 m from a Piece 0.25 m long, and
  the user names one of Objects 52 and 69 as sitting on a pillar (results
  file; distances measured on the saved map).
- **The margin is one cell.** Object 68 on `live1221c` is within reach,
  0.14 m from a Piece 0.35 m long: one more 0.05 m cell in that Piece
  would rule it "wall" (measured on the saved map).
- **Only the nearest cell counts.** An Object nearer a short fragment than
  a long wall is not marked, even if the wall is within reach (read from
  the code).
- **A neighbor of the same height is not left out.** The usual-height
  place separates joined neighbors only when their heights differ by more
  than 30% (read from the code).
- **A closed Patch of up to 0.16 m² rules nothing out, whatever closes
  it.** The rule takes the ring for a post. A gap in the map behind a
  wall, closed in by occupied cells and as small, would pass too (read
  from the code; not observed).
- **A Patch is closed only by cells the lidar has seen.** One never-seen
  cell in the ring joins the inside to the never-seen cells outside it,
  and the Object is "unknown" again (read from the code).
- **An Object ahead of the map is "unknown" for a while.** If the camera
  places an Object before the lidar map covers its cell, the Map Ruling
  stands until a later Occupancy Grid clears it (read from the code; not
  observed).
- **A Map Ruling stops nothing.** A ruled-out Object still takes
  Sightings, is promoted and is voted on (read from the code).

## Stage 2: Hit and Miss Votes

### The idea

A Depth Frame whose view passes through an Object's place and shows the
floor or wall beyond it says that nothing stands there. This is the
free-space evidence used in occupancy mapping [1] and in change detection
between visits [2]. Each Object is modeled as an upright *Cylinder* on the
floor, projected into each Depth Frame as a *Window* of pixels. Each
reading in the Window is placed back in the room and classified, and the
Depth Frame gives one *Verdict*. A Hit or a Miss is counted as a vote. An
Object with more Misses than Hits is dropped. A dropped Object keeps its
Sightings and votes: further Hits bring it back, and its later Sightings
join it and do not start a new Object.

### The data structures

**Data structure: Depth Frame**

A Depth Frame (`DepthView`) is the input, from the Placement stage:

| Field | Kind | Holds |
|---|---|---|
| `depth_mm` | array (rows, cols); 360 × 640 here, mm | distance along the lens axis at each pixel; 0 where there is no reading |
| `intrinsics` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px`, pixels | focal lengths and principal point; `fx_px` is 457.7 for this image |
| `camera_in_map` | array (4, 4), m and rotation | the camera's pose in the map frame: x right, y down, z along the lens axis |
| `map_in_camera` | array (4, 4), m and rotation | its inverse |

**Data structure: Cylinder**

The Cylinder (`Cylinder`) stands for one Object:

| Field | Kind | Holds |
|---|---|---|
| `centre_xy_m` | pair (x, y), m | the Object's `xy_m` |
| `radius_m` | scalar, m | half the Object's `size_m`, plus 0.05 m of slack for position error |
| `height_m` | scalar, m | the Object's `height_m` |

**Data structure: Window**

The Window is the block of pixels the Cylinder covers in one Depth
Frame. It is missing when the Cylinder's center is out of the picture or
outside the range band:

| Field | Kind | Holds |
|---|---|---|
| `row_lo`, `row_hi` | two scalars, pixels | rows from the Cylinder's top down to the floor cut, 0.04 m above the floor |
| `col_lo`, `col_hi` | two scalars, pixels | columns one `radius_m` either side of the Cylinder's center |
| `centre_depth_m` | scalar, m | distance along the lens axis to the Cylinder's center |

**Data structure: Readings**

The Readings are the Window's pixels that have a reading, M in all:

| Field | Kind | Holds |
|---|---|---|
| `depth_m` | array (M,), m | each reading's distance along the lens axis |
| `points` | array (M, 3), m | each reading as a point (x, y, z) in the map frame; z is height above the floor |

The **Verdict** (`Verdict`) is the output for one Depth Frame and one
Object. It is one of four values, and missing when the Window is missing:

| Value | Meaning |
|---|---|
| *Hit* | at least a tenth of the Readings are *present*: above the floor cut and inside the Cylinder, with tolerance |
| *Miss* | at least half are *through*: not present, and further from the camera than the Cylinder's far side |
| *blocked* | at least half are *in front*: nearer than the Cylinder's near side, so something hides the place |
| *unknown* | none of the above, or fewer than five Readings |

Real counts from `sun01`, at the end of the run:

| Object | `hit_frames` | `miss_frames` | Dropped |
|---|---|---|---|
| Diet Coke can | 44 | 0 | no |
| little box | 121 | 1 | no |
| tape measure | 47 | 5 | no |
| false Object at (0.05, 0.23) | 2 | 37 | yes |

### The algorithms

**Algorithm 8. WINDOW-PX.** The Window a Cylinder covers in one Depth Frame
(`see_through.py:108`).

- **In:** *cylinder*, a Cylinder; *view*, a Depth Frame
- **Out:** a Window, or none

1. *centre* ← the point at *cylinder.centre_xy_m*, halfway between the
   floor cut and *cylinder.height_m*, in the camera's frame by
   *view.map_in_camera*
2. *depth_m* ← the *z* of *centre*
3. **return** none **unless** 0.3 m ≤ *depth_m* ≤ 2.0 m, the Proposer's
   range band
4. *col_px* ← *cx_px* + *fx_px* · (the *x* of *centre*) / *depth_m*
5. **return** none **unless** 60 ≤ *col_px* < the image width; the
   Proposer does not trust the 60 columns on the left
6. *half_width_px* ← *fx_px* · *cylinder.radius_m* / *depth_m*
7. *row_lo* ← the image row of the point at *cylinder.centre_xy_m* and
   height *cylinder.height_m*
8. *row_hi* ← the image row of the point there at height 0.04 m, the
   floor cut, plus 1
9. *col_lo* ← *col_px* − *half_width_px*, and *col_hi* ← *col_px* +
   *half_width_px* + 1
10. hold *row_lo*, *row_hi*, *col_lo* and *col_hi* within the picture, and
    *col_lo* at 60 or more
11. **return** none **if** the block is empty
12. **return** *row_lo*, *row_hi*, *col_lo*, *col_hi* and *depth_m*, as
    *centre_depth_m*

**Algorithm 9. FRAME-VERDICT.** What one Depth Frame says about one Object
(`see_through.py:161`).

- **In:** *cylinder*, the Object's Cylinder; *view*, a Depth Frame
- **Out:** a Verdict, or none when the Object's place is not in view

1. *window* ← WINDOW-PX(*cylinder*, *view*)
2. **if** *window* is none **then return** none
3. *depth_m*, *points* ← the Readings of *window*: each pixel with a
   reading, as its distance along the lens axis and as a point in the map
   frame, by *view.intrinsics* and *view.camera_in_map*
4. **if** there are fewer than 5 Readings **then return** unknown
5. *step_m* ← *centre_depth_m*² / (*fx_px* · 0.075 m), one step of stereo
   depth at that range
6. *tolerance_m* ← 2 · *step_m*
7. *off_centre_m* ← the horizontal distance of each of *points* from
   *cylinder.centre_xy_m*
8. *is_present* ← the Readings with *z* ≥ 0.04 m and *off_centre_m* ≤
   *cylinder.radius_m* + *tolerance_m*
9. *is_through* ← the Readings not in *is_present*, with *depth_m* >
   *centre_depth_m* + *cylinder.radius_m* + *tolerance_m*
10. *is_in_front* ← the Readings with *depth_m* < *centre_depth_m* −
    *cylinder.radius_m* − *tolerance_m*
11. **if** the share of Readings in *is_present* ≥ 0.10 **then return**
    Hit
12. **if** the share in *is_through* ≥ 0.50 **then return** Miss
13. **if** the share in *is_in_front* ≥ 0.50 **then return** blocked
14. **return** unknown

**Algorithm 10. ADD-VOTES.** Let one Depth Frame vote on every Object
(`see_through.py:211`).

- **In:** *objects*, every Object of the Catalog, promoted or not, as it
  stands
- **In:** *view*, one Depth Frame
- **Out:** none; each Object in view gains a Hit or a Miss, or nothing

1. **for each** *tracked* in *objects* **do**
   1. *verdict* ← FRAME-VERDICT(the Cylinder of *tracked*, *view*)
   2. **if** *verdict* is Hit **then** *tracked.hit_frames* ←
      *tracked.hit_frames* + 1
   3. **if** *verdict* is Miss **then** *tracked.miss_frames* ←
      *tracked.miss_frames* + 1

An Object is dropped while its `miss_frames` exceed its `hit_frames`.

The Placement stage releases Depth Frames in the same batches as
Sightings. Within a batch the order is fixed: the Sightings are added and
the Catalog is settled, as *From Sightings to a Catalog* describes; every
Depth Frame of the batch then votes on every Object; and stage 1 judges
every Object last (read from the code). When two Objects are joined, their
Hit and Miss counts are added.

`tolerance_m` is two steps of stereo depth. It grows with the square of
range, as stereo depth error does: one step of disparity is z²/(f·b), with
f the focal length `fx_px` and b the 0.075 m baseline. At 1 m
`tolerance_m` is 0.06 m; at 2 m, 0.23 m (computed from the formula). A Hit
needs only a tenth of the Window present because a thin physical object
fills little of its Window.

Offline, every Depth Frame of a recording is instead counted against each
Object's final place; on `sun01` both remove the same five Objects (run of
the package for an earlier version of this text).

### Tunable constants

None of the numbers was fitted to a recording (from the code):

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `floor_cut_m`; `min_range_m`, `max_range_m`; `left_margin_px` | 0.04 m; 0.3 m, 2.0 m; 60 columns | the Proposer's, so the check looks where the Proposer looks |
| `position_slack_m`, added to the Cylinder's radius | 0.05 m | the position error of the placed objects on `disc3`, 0.04 to 0.09 m |
| `tolerance_steps`, the depth tolerance | 2 stereo steps | from the camera's geometry |
| `min_present_share`, the share present for a Hit | 0.10 | set before the experiment |
| `min_verdict_share`, the share through for a Miss, or in front for blocked | 0.50 | set before the experiment |
| `min_readings`, the fewest Readings | 5 | set before the experiment |
| Dropped when Misses outnumber Hits (a rule, not a number) | | set before the experiment. Dropping at a Miss share of 25% or 40% was tried on the recordings and loses real objects: at 40%, still the Diet Coke can of `sun01` (results file) |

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
- **The votes use the center, not the usual-height place.** An Object
  that holds two neighbors is checked between them (read from the code).
- **A false Object can collect only Hits.** Object 30 on `live1221c` has
  19 Sightings from 3 Viewpoints, 27 Hits and no Misses, and the user
  found nothing there. Not explained (results file).

## References

[1] A. Elfes, "Using occupancy grids for mobile robot perception and
navigation," *Computer* 22(6), 46–57, 1989.

[2] R. Ambruş, N. Bore, J. Folkesson and P. Jensfelt, "Meta-rooms:
Building and maintaining long term spatial models in a dynamic world,"
*IEEE/RSJ International Conference on Intelligent Robots and Systems*,
2014.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| 1. Map Check | `dome_semantic/discovery/structure.py` | `StructureTuning`, `patch_areas_m2`, `StructureMap`, `StructureMap.from_grid`, `StructureMap.is_unmapped`, `StructureMap.is_structure`, `StructureMap.verdict` |
| 1. Map Check, the usual-height place | `dome_semantic/discovery/objects.py` | `SIZE_SLACK`, `agrees`, `TrackedObject.usual_height_xy_m` |
| 1. Map Check, when it runs | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `LabelFreeDiscoveryPipeline.set_map`, `LabelFreeDiscoveryPipeline.judge_structure` |
| 2. Hit and Miss Votes | `dome_semantic/discovery/see_through.py` | `SeeThroughTuning`, `Cylinder`, `DepthView`, `cylinder_for`, `window_px`, `pixel_points_in_map`, `frame_verdict`, `add_votes`, `is_dropped` |
| The order within a batch, both stages | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `LabelFreeDiscoveryPipeline.place_held`, `dropped`, `status_of` |

Checked against commit `afa0ed7`.
