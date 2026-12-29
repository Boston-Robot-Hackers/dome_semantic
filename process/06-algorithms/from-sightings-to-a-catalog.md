---
system: "Sightings placed in the map frame go in; a Catalog of Objects comes out, each with its center, size, height, Viewpoint count and promotion"
version: 7
last_update: 2026-12-25
---

# From Sightings to a Catalog

*Version 7. Last updated 2026-12-25.*

## Abstract

The *Proposer*, the stage of *Proposing Candidates from a Depth Image*
that finds compact shapes standing on the floor in one Depth Image,
reports each shape as a *Candidate*. A Candidate placed on the map is a
*Sighting*. One physical object yields hundreds of Sightings, scattered by
depth and pose error, alongside Sightings of walls, furniture and noise. A
list of Sightings is not a list of objects: it must be grouped, and the
groups filtered for persistence.

**Approach.** Sightings are grouped into *Objects* by nearest-neighbor
gating: a Sighting joins the nearest Object whose center lies within that
Object's *Gate*, a radius equal to the Object's size, held between 0.20
and 0.40 m. Objects that come to overlap are joined. An Object is
*promoted*, counted as real, once it has five Sightings from two distinct
*Viewpoints*.

**Inputs and outputs.** The input is the Sightings made by the Placement
stage of a separate Mechanism, *Placing Sightings on the Map*. It places
each Candidate on the map through the robot's pose at the moment of its
Depth Image, as corrected by the SLAM system, and releases the Sightings
in batches, one per *Key Scan*: a lidar scan the SLAM system keeps as a
node of its pose graph, about one per 0.3 m of travel. The output is the
*Catalog*: the list of Objects, each with a center, size, height,
Viewpoint count and promotion. Two later Mechanisms consume it. *Checking
Objects against the Map and the Camera* compares each Object with the
lidar map and with what the depth camera sees at its place, and *Naming
Objects* gives each promoted Object a name.

This Mechanism is one of five in the label-free discovery chain. *The
Label-Free Discovery Chain*, the overview, shows how they connect.

## The stages

Association and Promotion is a single stage.

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Association and Promotion | Sightings, in time order | the Catalog: Objects, each with a center, size, height, Viewpoint count and promotion | the Sightings of one physical object scatter by less than its Gate, 0.20 to 0.40 m; two physical objects stand further apart than the smaller one's Gate |

## Stage: Association and Promotion

### The idea

Each Sighting joins the existing Object it is closest to, provided it lies
within that Object's *Gate*, a radius around the Object's center
(nearest-neighbor gating [1]). A Sighting that falls in no Gate starts a
new Object. A fixed small Gate splits a large physical object, whose sides
are seen from different directions at different places; a fixed large Gate
merges neighbors. The Gate is therefore the Object's own size, held
between 0.20 and 0.40 m. After each batch of Sightings, Objects that have
drifted to overlap are joined.

Noise tends to repeat from one place: a strip of floor at the bottom of
the image, seen while the robot turns. A real object is seen again after
the robot has moved. A *Viewpoint* is a place or direction the robot saw
the Object from, distinct from every earlier one. An Object is promoted
only after five Sightings from two Viewpoints.

### The data structures

**Data structure: Depth Image**

A Depth Image is one image from the depth camera: a distance at every
pixel, `depth_mm`, with the lens parameters `intrinsics` (`Intrinsics`).
The code has no class for it; the two values travel together.

**Data structure: Color Picture**

A Color Picture (`ColourFrame`) is the picture the color camera takes at
the same moment as a Depth Image, used by Naming Objects.

**Data structure: Candidate**

A Candidate (`Candidate`) is one compact shape standing on the floor in
one Depth Image, found by the Proposer and located relative to the robot.

**Data structure: Crop**

A Crop (`ObjectCrop`) is a Candidate cut out of the Color Picture taken
with its Depth Image, made by Naming Objects for its own use.

**Data structure: Sighting**

A Sighting (`Sighting`) is the input, one per Candidate, from the
Placement stage:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s | when the Depth Image was taken |
| `map_xy_m` | pair (x, y), m | the Candidate's center in the map frame |
| `robot_xy_m` | pair (x, y), m | the robot's position in the map frame at that moment |
| `size_m` | scalar, m | the Candidate's largest dimension |
| `height_m` | scalar, m | its highest point above the floor |
| `crop` | a Crop | the Candidate cut out of the Color Picture, for Naming Objects; missing when naming is off or the picture does not show it whole. Not read here |

A real Sighting from `sun01`, the first of the Fresca can: `map_xy_m`
(−1.11, 0.38), `robot_xy_m` (0.00, 0.00), `size_m` 0.13, `height_m` 0.13.

**Data structure: Object**

An Object (`TrackedObject`) is a group of Sightings taken to be one
physical object:

| Field | Kind | Holds |
|---|---|---|
| `object_id` | scalar | a number given when the Object is made and kept for good |
| `sightings` | list of Sighting | its Sightings, in time order; never empty |
| `xy_m` | pair (x, y), m | its center: the mean of its Sightings' `map_xy_m` |
| `size_m` | scalar, m | the median of its Sightings' `size_m` |
| `height_m` | scalar, m | the median of its Sightings' `height_m` |
| `has_new_sightings` | boolean | whether it gained Sightings since its Viewpoints were last counted |
| `viewpoint_count` | scalar, count | how many Viewpoints it was seen from; 0 until first counted, then at least 1 |
| `is_promoted` | boolean | whether it counts as real |
| `structure`, `hit_frames`, `miss_frames` | scalar, two counts | the marks Checking Objects sets: missing, 0 and 0 in a new Object. Not read here, but the two counts are added when Objects are joined |

`xy_m` is a mean so that it moves smoothly as Sightings arrive; `size_m`
and `height_m` are medians so that a few Sightings merged with a wall
behind the physical object do not inflate them.

**Data structure: Catalog**

The Catalog (`ObjectCatalogue`) is the output:

| Field | Kind | Holds |
|---|---|---|
| `objects` | list of Object | every Object so far, oldest first; one is never deleted, only joined to another |
| `next_id` | scalar | the `object_id` the next new Object gets; starts at 0 |

Real values from `sun01`, at the end of the run:

| Object | Sightings | Viewpoints | `size_m` | Gate | Promoted |
|---|---|---|---|---|---|
| little box | 110 | 5 | 0.15 m | 0.20 m | yes |
| big box | 35 | 5 | 0.31 m | 0.31 m | yes |
| tape measure | 49 | 5 | 0.07 m | 0.20 m | yes |
| a false Object at (0.05, 0.23) | 7 | 3 | 0.11 m | 0.20 m | yes |

### The algorithms

**Algorithm 1. GATE-FOR.** The Object's Gate: its size, held within fixed limits
(`objects.py:186`).

- **In:** *tracked*, an Object
- **Out:** the radius of the Gate around *tracked.xy_m*, m

1. **return** *tracked.size_m*, raised to 0.20 m if smaller and lowered to
   0.40 m if larger

**Algorithm 2. ADD.** Join one Sighting to the nearest Object, measured in Gates, or
start a new Object (`objects.py:200`).

- **In:** *sighting*, one Sighting, later than any already added
- **In:** *objects*, the Catalog's Objects
- **Out:** none; *sighting* is in exactly one Object of *objects*

1. *nearest* ← none
2. *nearest_gates* ← 1.0, the distance of the Gate itself
3. **for each** *tracked* in *objects* **do**
   1. *distance_m* ← the distance from *tracked.xy_m* to
      *sighting.map_xy_m*
   2. *gates* ← *distance_m* / GATE-FOR(*tracked*)
   3. **if** *gates* ≤ *nearest_gates* **then** *nearest* ← *tracked* and
      *nearest_gates* ← *gates*
4. **if** *nearest* is none **then**
   1. *nearest* ← a new Object with *object_id* ← *next_id*, appended to
      *objects*
   2. *next_id* ← *next_id* + 1
5. append *sighting* to *nearest.sightings*
6. *nearest.has_new_sightings* ← true

**Algorithm 3. OVERLAPPING-PAIR.** Find two Objects that lie closer than the smaller
one's Gate (`objects.py:217`).

- **In:** *objects*, the Catalog's Objects
- **Out:** the first such pair in list order, *kept* before *absorbed*; or
  none

1. **for each** *kept* in *objects*, oldest first, **do**
   1. **for each** *absorbed* after *kept* in *objects* **do**
      1. *limit_m* ← the smaller of GATE-FOR(*kept*) and
         GATE-FOR(*absorbed*)
      2. **if** the distance from *kept.xy_m* to *absorbed.xy_m* ≤
         *limit_m* **then return** *kept*, *absorbed*
2. **return** none

**Algorithm 4. SETTLE.** Join overlapping Objects, then decide promotion
(`objects.py:229`).

- **In:** *objects*, after a batch of ADD calls
- **Out:** none; no two Objects lie closer than the smaller one's Gate,
  and *viewpoint_count* and *is_promoted* are current

1. **while** OVERLAPPING-PAIR(*objects*) gives a pair *kept*, *absorbed*
   **do**
   1. remove *absorbed* from *objects*
   2. append each of *absorbed.sightings* to *kept.sightings*, and put
      *kept.sightings* back in time order
   3. *kept.hit_frames* ← *kept.hit_frames* + *absorbed.hit_frames*
   4. *kept.miss_frames* ← *kept.miss_frames* + *absorbed.miss_frames*
   5. *kept.has_new_sightings* ← true
2. **for each** *tracked* in *objects* with *has_new_sightings* **do**
   1. *tracked.has_new_sightings* ← false
   2. *tracked.viewpoint_count* ← COUNT-VIEWPOINTS(*tracked*)
   3. *tracked.is_promoted* ← *tracked* has at least 5 Sightings and
      *tracked.viewpoint_count* ≥ 2

**Algorithm 5. COUNT-VIEWPOINTS.** Count the distinct places and directions an Object
was seen from (`objects.py:162`).

- **In:** *tracked*, an Object
- **Out:** its number of Viewpoints, at least 1

1. *robot_xy_m* ← the *robot_xy_m* of each of *tracked.sightings*, in time
   order
2. *to_robot* ← *robot_xy_m* − *tracked.xy_m*, for each
3. *bearings_rad* ← the direction of each *to_robot*, rad
4. *kept* ← an empty list of Viewpoints
5. **for each** position in *robot_xy_m*, with its *bearing_rad*, **do**
   1. *is_new* ← for every Viewpoint in *kept*, the position is at least
      0.5 m from it, or *bearing_rad* differs from its bearing by at
      least 30°
   2. **if** *is_new* **then** append the position and *bearing_rad* to
      *kept*
6. **return** the number of Viewpoints in *kept*

Distance is measured in Gates, not meters: the distance to each Object is
divided by that Object's Gate, so closeness is judged relative to the
Object's size. The Sightings of a large physical object lie on its faces,
far from its center; those of a small one lie close to it (inferred; the
effect of this choice was not measured on its own). With the two Gates
from `sun01`, a Sighting 0.15 m from the big box (Gate 0.31 m) and 0.12 m
from the tape measure (Gate 0.20 m) is 0.48 Gates from the first and 0.60
from the second, and joins the big box. In meters it would join the tape
measure (computed; the two distances are chosen for illustration).

The joining test uses the smaller Gate of the pair: with the larger one, a
can joined the end of a wall 0.3 m behind it (measured on `disc1`, results
file). Each join moves a center and can change a size, so the search for a
pair starts again after it.

An Object that gained no Sightings, by ADD or by a join, keeps its
`viewpoint_count` and `is_promoted`: both depend only on its Sightings
(read from the code).

The Placement stage releases one batch of Sightings per Key Scan. The
Sightings of a batch are added in time order and the Catalog is then
settled once. The same order holds when a recording is replayed and when the robot drives
(read from the code).

![The Catalog on sun01](img/catalog-sun01.png)

*The Catalog at the end of `sun01`. Dark squares: occupied cells of the
lidar map. Blue crosses: the six physical objects laid out and measured
for the recording, turned 162° to the map by the robot's heading at the
start. Green circles: promoted Objects, drawn at their `size_m`. Orange
squares and red crosses: promoted Objects that Checking Objects ruled out,
as on a wall or as seen through. Gray dots: Objects never promoted.*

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
- **Two physical objects closer than a Gate become one Object.** On
  `disc3` a Fresca can stood about 0.2 m from the end of a row of record
  covers. One Object took both: 55 of its 119 Sightings have the can's
  height, and the other 64 are mostly the covers (results file). Its
  center lies between the two.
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
- **Nothing here is evidence against an Object.** A promoted Object may be
  a stretch of wall or a patch of noise seen from two places. Checking
  Objects deals with both.

## References

[1] Y. Bar-Shalom and T. E. Fortmann, *Tracking and Data Association*,
Academic Press, 1988.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| Association and Promotion | `dome_semantic/discovery/objects.py` | `AssociationTuning`, `Sighting`, `TrackedObject`, `gate_for`, `count_viewpoints`, `ObjectCatalogue.add`, `ObjectCatalogue.overlapping_pair`, `ObjectCatalogue.settle` |
| Association and Promotion, the order within a batch | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `LabelFreeDiscoveryPipeline.place_held` |

Checked against commit `47857d4`.
