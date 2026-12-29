---
system: "Inputs: Sightings placed in the map frame. Outputs: an ObjectCatalogue of TrackedObjects, each with its center, size, height, Viewpoint count and promotion."
version: 8
last_update: 2026-12-29
---

# From Sightings to a Catalog

*Version 8. Last updated 2026-12-29.*

## Abstract

The *Proposer*, the stage of *Proposing Candidates from a Depth Image*
that finds compact shapes standing on the floor in one [Depth Image](#depth-image),
reports each shape as a [Candidate](#candidate). *Judging Candidates* has a trained
classifier score each [Candidate](#candidate) on a masked tile of the color image, and
passes on only the accepted ones, or all of them when its filter is off. A
[Candidate](#candidate) passed on and placed on the map is a [Sighting](#sighting). One physical object yields hundreds of [Sightings](#sighting), scattered by
depth and pose error, alongside [Sightings](#sighting) of walls, furniture and noise. A
list of [Sightings](#sighting) is not a list of objects: it must be grouped, and the
groups filtered for persistence.

**Approach.** [Sightings](#sighting) are grouped into [TrackedObjects](#trackedobject) by nearest-neighbor
gating: a [Sighting](#sighting) joins the nearest [TrackedObject](#trackedobject) whose center lies within that
[TrackedObject's](#trackedobject) *Gate*, a radius equal to the [TrackedObject's](#trackedobject) size, held between 0.20
and 0.40 m. [TrackedObjects](#trackedobject) that come to overlap are joined. A [TrackedObject](#trackedobject) is
*promoted*, counted as real, once it has five [Sightings](#sighting) from two distinct
*Viewpoints*.

**Inputs and outputs.** The input is the [Sightings](#sighting) made by the Placement
stage of a separate Mechanism, *Placing Sightings on the Map*. It places
each [Candidate](#candidate) on the map through the robot's pose at the moment of its
[Depth Image](#depth-image), as corrected by the SLAM system, and releases the [Sightings](#sighting)
in batches, one per [KeyScan](#keyscan): a lidar scan the SLAM system keeps as a
node of its pose graph, about one per 0.3 m of travel. The output is the
[ObjectCatalogue](#objectcatalogue): the list of [TrackedObjects](#trackedobject), each with a center, size, height,
Viewpoint count and promotion. Two later Mechanisms consume it. *Checking
Objects against the Map and the Camera* compares each [TrackedObject](#trackedobject) with the
lidar map and with what the depth camera sees at its place, and *Naming
Objects* gives each promoted [TrackedObject](#trackedobject) a name.

This Mechanism is one of the Mechanisms of label-free discovery. *Label-Free Discovery: Overview*, the
overview, shows how they connect.

## The stages

Association and Promotion is a single stage.

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Association and Promotion | [Sightings](#sighting), in time order | the [ObjectCatalogue](#objectcatalogue): [TrackedObjects](#trackedobject), each with a center, size, height, Viewpoint count and promotion | the [Sightings](#sighting) of one physical object scatter by less than its Gate, 0.20 to 0.40 m; two physical objects stand further apart than the smaller one's Gate |

## Stage: Association and Promotion

### The idea

Each [Sighting](#sighting) joins the existing [TrackedObject](#trackedobject) it is closest to, provided it lies
within that [TrackedObject's](#trackedobject) *Gate*, a radius around the [TrackedObject's](#trackedobject) center
(nearest-neighbor gating [1]). A [Sighting](#sighting) that falls in no Gate starts a
new [TrackedObject](#trackedobject). A fixed small Gate splits a large physical object, whose sides
are seen from different directions at different places; a fixed large Gate
merges neighbors. The Gate is therefore the [TrackedObject's](#trackedobject) own size, held
between 0.20 and 0.40 m. After each batch of [Sightings](#sighting), [TrackedObjects](#trackedobject) that have
drifted to overlap are joined.

Noise tends to repeat from one place: a strip of floor at the bottom of
the image, seen while the robot turns. A real object is seen again after
the robot has moved. A *Viewpoint* is a place or direction the robot saw
the [TrackedObject](#trackedobject) from, distinct from every earlier one. A [TrackedObject](#trackedobject) is promoted
only after five [Sightings](#sighting) from two Viewpoints.

### The data structures

**Data structure: <a id="depth-image" class="def">Depth Image</a>**

A [Depth Image](#depth-image) is one image from the depth camera: a distance at every
pixel, `depth_mm`, with the lens parameters `intrinsics`, an [Intrinsics](#intrinsics).
The code has no class for it; the two values travel together.

**Data structure: <a id="intrinsics" class="def">Intrinsics</a>**

[Intrinsics](#intrinsics) (`Intrinsics`) is the lens numbers of one image: its focal lengths and the
pixel where the lens axis meets it.

**Data structure: <a id="colourframe" class="def">ColourFrame</a>**

A [ColourFrame](#colourframe) (`ColourFrame`) is the image the color camera takes at the
same moment as a [Depth Image](#depth-image), used by *Judging Candidates* and by *Naming
Objects*.

**Data structure: <a id="candidate" class="def">Candidate</a>**

A [Candidate](#candidate) (`Candidate`) is one compact shape standing on the floor in
one [Depth Image](#depth-image), found by the Proposer and located relative to the robot.

**Data structure: <a id="keyscan" class="def">KeyScan</a>**

A [KeyScan](#keyscan) (`KeyScan`) is a lidar scan the SLAM system keeps, with its pose
on the map; *Placing Sightings on the Map* uses it to place the [Candidates](#candidate).

**Data structure: <a id="objectcrop" class="def">ObjectCrop</a>**

An [ObjectCrop](#objectcrop) (`ObjectCrop`) is a [Candidate](#candidate) cut out of the [ColourFrame](#colourframe) taken
with its [Depth Image](#depth-image), for *Naming Objects*.

**Data structure: <a id="sighting" class="def">Sighting</a>**

A [Sighting](#sighting) (`Sighting`) is the input, one per [Candidate](#candidate), from the
Placement stage:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s | when the [Depth Image](#depth-image) was taken |
| `map_xy_m` | pair (x, y), m | the [Candidate's](#candidate) center in the map frame |
| `robot_xy_m` | pair (x, y), m | the robot's position in the map frame at that moment |
| `size_m` | scalar, m | the [Candidate's](#candidate) largest dimension |
| `height_m` | scalar, m | its highest point above the floor |
| `crop` | an [ObjectCrop](#objectcrop) | missing when no [ColourFrame](#colourframe) was read or it does not show the [Candidate](#candidate) whole. Not read here |

A real [Sighting](#sighting) from `sun01`, the first of the Fresca can: `map_xy_m`
(−1.11, 0.38), `robot_xy_m` (0.00, 0.00), `size_m` 0.13, `height_m` 0.13.

**Data structure: <a id="trackedobject" class="def">TrackedObject</a>**

A [TrackedObject](#trackedobject) (`TrackedObject`) is a group of [Sightings](#sighting) taken to be one
physical object:

| Field | Kind | Holds |
|---|---|---|
| `object_id` | scalar | a number given when the [TrackedObject](#trackedobject) is made and kept for good |
| `sightings` | list of [Sighting](#sighting) | its [Sightings](#sighting), in time order; never empty |
| `xy_m` | pair (x, y), m | its center: the mean of its [Sightings](#sighting)' `map_xy_m` |
| `size_m` | scalar, m | the median of its [Sightings](#sighting)' `size_m` |
| `height_m` | scalar, m | the median of its [Sightings](#sighting)' `height_m` |
| `has_new_sightings` | boolean | whether it gained [Sightings](#sighting) since its Viewpoints were last counted |
| `viewpoint_count` | scalar, count | how many Viewpoints it was seen from; 0 until first counted, then at least 1 |
| `is_promoted` | boolean | whether it counts as real |
| `structure`, `hit_frames`, `miss_frames` | scalar, two counts | the marks *Checking Objects against the Map and the Camera* sets by testing each [TrackedObject](#trackedobject) against the lidar map and the [Depth Images](#depth-image): missing, 0 and 0 in a new [TrackedObject](#trackedobject). Not read here, but the two counts are added when [TrackedObjects](#trackedobject) are joined |

`xy_m` is a mean so that it moves smoothly as [Sightings](#sighting) arrive; `size_m`
and `height_m` are medians so that a few [Sightings](#sighting) merged with a wall
behind the physical object do not inflate them.

**Data structure: <a id="objectcatalogue" class="def">ObjectCatalogue</a>**

The [ObjectCatalogue](#objectcatalogue) (`ObjectCatalogue`) is the output:

| Field | Kind | Holds |
|---|---|---|
| `objects` | list of [TrackedObject](#trackedobject) | every [TrackedObject](#trackedobject) so far, oldest first; one is never deleted, only joined to another |
| `next_id` | scalar | the `object_id` the next new [TrackedObject](#trackedobject) gets; starts at 0 |

Real values from `sun01`, at the end of the run:

| [TrackedObject](#trackedobject) | [Sightings](#sighting) | Viewpoints | `size_m` | Gate | Promoted |
|---|---|---|---|---|---|
| little box | 110 | 5 | 0.15 m | 0.20 m | yes |
| big box | 35 | 5 | 0.31 m | 0.31 m | yes |
| tape measure | 49 | 5 | 0.07 m | 0.20 m | yes |
| a false [TrackedObject](#trackedobject) at (0.05, 0.23) | 7 | 3 | 0.11 m | 0.20 m | yes |

### The algorithms

**Algorithm 1. GATE-FOR.** The [TrackedObject's](#trackedobject) Gate: its size, held within fixed limits
(`objects.py:186`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Outputs:** the radius of the Gate around *tracked.xy_m*, m

1. **return** *tracked.size_m*, raised to 0.20 m if smaller and lowered to
   0.40 m if larger

---

**Algorithm 2. ADD.** Join one [Sighting](#sighting) to the nearest [TrackedObject](#trackedobject), measured in Gates, or
start a new [TrackedObject](#trackedobject) (`objects.py:200`).

- **Inputs:** *sighting*, one [Sighting](#sighting), later than any already added
- **Inputs:** *objects*, the [ObjectCatalogue's](#objectcatalogue) [TrackedObjects](#trackedobject)
- **Outputs:** none; *sighting* is in exactly one [TrackedObject](#trackedobject) of *objects*

1. *nearest* ← none
2. *nearest_gates* ← 1.0, the distance of the Gate itself
3. **for each** *tracked* in *objects* **do**
   1. *distance_m* ← the distance from *tracked.xy_m* to
      *sighting.map_xy_m*
   2. *gates* ← *distance_m* / GATE-FOR(*tracked*)
   3. **if** *gates* ≤ *nearest_gates* **then** *nearest* ← *tracked* and
      *nearest_gates* ← *gates*
4. **if** *nearest* is none **then**
   1. *nearest* ← a new [TrackedObject](#trackedobject) with *object_id* ← *next_id*, appended to
      *objects*
   2. *next_id* ← *next_id* + 1
5. append *sighting* to *nearest.sightings*
6. *nearest.has_new_sightings* ← true

---

**Algorithm 3. OVERLAPPING-PAIR.** Find two [TrackedObjects](#trackedobject) that lie closer than the smaller
one's Gate (`objects.py:217`).

- **Inputs:** *objects*, the [ObjectCatalogue's](#objectcatalogue) [TrackedObjects](#trackedobject)
- **Outputs:** the first such pair in list order, *kept* before *absorbed*; or
  none

1. **for each** *kept* in *objects*, oldest first, **do**
   1. **for each** *absorbed* after *kept* in *objects* **do**
      1. *limit_m* ← the smaller of GATE-FOR(*kept*) and
         GATE-FOR(*absorbed*)
      2. **if** the distance from *kept.xy_m* to *absorbed.xy_m* ≤
         *limit_m* **then return** *kept*, *absorbed*
2. **return** none

---

**Algorithm 4. SETTLE.** Join overlapping [TrackedObjects](#trackedobject), then decide promotion
(`objects.py:229`).

- **Inputs:** *objects*, after a batch of ADD calls
- **Outputs:** none; no two [TrackedObjects](#trackedobject) lie closer than the smaller one's Gate,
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
   3. *tracked.is_promoted* ← *tracked* has at least 5 [Sightings](#sighting) and
      *tracked.viewpoint_count* ≥ 2

---

**Algorithm 5. COUNT-VIEWPOINTS.** Count the distinct places and directions a [TrackedObject](#trackedobject)
was seen from (`objects.py:162`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Outputs:** its number of Viewpoints, at least 1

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

Distance is measured in Gates, not meters: the distance to each [TrackedObject](#trackedobject) is
divided by that [TrackedObject's](#trackedobject) Gate, so closeness is judged relative to the
[TrackedObject's](#trackedobject) size. The [Sightings](#sighting) of a large physical object lie on its faces,
far from its center; those of a small one lie close to it (inferred; the
effect of this choice was not measured on its own). With the two Gates
from `sun01`, a [Sighting](#sighting) 0.15 m from the big box (Gate 0.31 m) and 0.12 m
from the tape measure (Gate 0.20 m) is 0.48 Gates from the first and 0.60
from the second, and joins the big box. In meters it would join the tape
measure (computed; the two distances are chosen for illustration).

The joining test uses the smaller Gate of the pair: with the larger one, a
can joined the end of a wall 0.3 m behind it (measured on `disc1`, results
file). Each join moves a center and can change a size, so the search for a
pair starts again after it.

A [TrackedObject](#trackedobject) that gained no [Sightings](#sighting), by ADD or by a join, keeps its
`viewpoint_count` and `is_promoted`: both depend only on its [Sightings](#sighting)
(read from the code).

The Placement stage releases one batch of [Sightings](#sighting) per [KeyScan](#keyscan). The
[Sightings](#sighting) of a batch are added in time order and the [ObjectCatalogue](#objectcatalogue) is then
settled once. The same order holds when a recording is replayed and when the robot drives
(read from the code).

![The ObjectCatalogue on sun01](img/catalog-sun01.png)

*The [ObjectCatalogue](#objectcatalogue) at the end of `sun01`. Dark squares: occupied cells of the
lidar map. Blue crosses: the six physical objects laid out and measured
for the recording, turned 162° to the map by the robot's heading at the
start. Green circles: promoted [TrackedObjects](#trackedobject), drawn at their `size_m`. Orange
squares and red crosses: promoted [TrackedObjects](#trackedobject) that *Checking Objects against
the Map and the Camera* ruled out,
as on a wall or as seen through. Gray dots: [TrackedObjects](#trackedobject) never promoted.*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| The Gate equals the [TrackedObject's](#trackedobject) `size_m` (a rule, not a number) | | fitted to `disc1`: with half or three quarters of the size as the Gate, the 0.3 m box stays split into 4 or 3 [TrackedObjects](#trackedobject) |
| `gate_m`, the smallest Gate | 0.20 m | the fixed Gate of the first attempt, kept as the floor; not tuned |
| `max_gate_m`, the largest Gate | 0.40 m | fitted to `disc1`: without it, the middle box absorbs a neighbor and moves from 0.05 to 0.13 m off |
| Joining on the smaller Gate (a rule, not a number) | | fitted to `disc1`: on the larger, the Fresca can joins a wall end and the middle box a neighbor, 0.15 to 0.19 m off |
| `min_sightings`, [Sightings](#sighting) to promote | 5 | from the design, not tuned |
| `min_viewpoints`, Viewpoints to promote | 2 | from the design, not tuned |
| `viewpoint_distance_m`, `viewpoint_angle_deg`: a new Viewpoint | 0.5 m apart or 30° apart | from the design, not tuned |

The three Gate choices were then held unchanged on `disc3` and `sun01`
(results files).

Every constant here was fitted or set on runs without the filter of
*Judging Candidates*, on all of the Proposer's [Candidates](#candidate). The two
promotion constants are unchanged with the filter on: in a replay of
`hard01`, 3 [Sightings](#sighting) in place of 5 changed nothing, and 1 Viewpoint in
place of 2 added only second copies of physical objects already in the
[ObjectCatalogue](#objectcatalogue) (results file).

### What it gets wrong on its own

- **One wall or one chair becomes several [TrackedObjects](#trackedobject).** Its parts lie
  further apart than the 0.40 m Gate. On `disc1`, 19 real unlisted
  [TrackedObjects](#trackedobject) were 12 physical things (results file).
- **Two physical objects closer than a Gate become one [TrackedObject](#trackedobject).** On
  `disc3` a Fresca can stood about 0.2 m from the end of a row of record
  covers. One [TrackedObject](#trackedobject) took both: 55 of its 119 [Sightings](#sighting) have the can's
  height, and the other 64 are mostly the covers (results file). Its
  center lies between the two.
- **A [Sighting's](#sighting) center is the near face, not the middle.** The Proposer
  sees only the side facing the camera. Viewpoints on opposite sides pull
  the mean back toward the middle; one Viewpoint leaves it short by up to
  half the physical object's depth (from the Proposer's design; not
  measured here).
- **A [Sighting](#sighting) never changes [TrackedObject](#trackedobject).** Once joined, it stays, even if the
  [TrackedObject's](#trackedobject) center later moves away from it; only whole [TrackedObjects](#trackedobject) are
  joined.
- **A [TrackedObject](#trackedobject) seen from one place is never promoted**, however often: the
  6 cm ball on `disc1`, 24 [Sightings](#sighting) from one Viewpoint (results file).
  Conversely, three junk [Sightings](#sighting) once gave it a false second Viewpoint.
- **Promotion can be lost.** `is_promoted` is recomputed whenever the
  [TrackedObject](#trackedobject) gains [Sightings](#sighting), and `viewpoint_count` depends on bearings from
  the current `xy_m`, which those [Sightings](#sighting) move (read from the code; not
  observed).
- **Nothing here is evidence against a [TrackedObject](#trackedobject).** A promoted [TrackedObject](#trackedobject) may be
  a stretch of wall or a patch of noise seen from two places. *Checking
  Objects against the Map and the Camera* deals with both.

## References

[1] Y. Bar-Shalom and T. E. Fortmann, *Tracking and Data Association*,
Academic Press, 1988.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| Association and Promotion | `dome_semantic/discovery/objects.py` | `AssociationTuning`, `Sighting`, `TrackedObject`, `gate_for`, `count_viewpoints`, `ObjectCatalogue.add`, `ObjectCatalogue.overlapping_pair`, `ObjectCatalogue.settle` |
| Association and Promotion, the order within a batch | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `LabelFreeDiscoveryPipeline.place_held` |

Checked against commit `4ab224a`.
