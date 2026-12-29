---
system: "Inputs: the accepted Candidates of each Depth Image with their ObjectCrops, the Depth Images, the robot's odometry pose, the SLAM system's KeyScans and its lidar Occupancy Grid. Outputs: an ObjectCatalogue of TrackedObjects in the map frame, each with its center, size, height, Viewpoint count, promotion, Map Ruling, Hit and Miss counts and status."
version: 3
last_update: 2026-12-29
---

# Building the Catalog

*Version 3. Last updated 2026-12-29.*

## Abstract

*Finding Candidates in a Frame* proposes compact shapes standing on the floor
in one [Depth Image](#depth-image), judges each with a classifier on the color
image, and passes on the accepted [Candidates](#candidate), or all of them when
its filter is off. A
[Candidate](#candidate) is located relative to the robot, and one physical object
yields hundreds of them, scattered by depth and pose error, alongside
[Candidates](#candidate) of walls, furniture and noise. They must be placed on
the map, grouped into objects and tested: a stretch of wall is seen as often as
a box, and a patch of depth noise seen from two places looks as persistent.

**Approach.** Each [Candidate](#candidate) is held until the SLAM system has a
pose of the robot on both sides of its moment, and is then placed on the map as
a [Sighting](#sighting). [Sightings](#sighting) near one another are grouped
into [TrackedObjects](#trackedobject), and a [TrackedObject](#trackedobject) is
*promoted*, counted as real, once it has been seen often enough from two places.
Two independent checks then add evidence against it: the lidar map, for walls
and unmapped space, and the depth camera, which may see past the place where
the [TrackedObject](#trackedobject) is recorded.

**Inputs and outputs.** The accepted [Candidates](#candidate), each with its
[ObjectCrop](#objectcrop), come from *Finding Candidates in a Frame*. The
[Depth Images](#depth-image) come from the depth camera and the odometry pose
from the robot; both are used by Hold and Place. The [KeyScans](#keyscan), used
by the Correction Track, and the lidar [Occupancy Grid](#occupancy-grid), used
by the Map Check, come from the SLAM system. The output is the
[ObjectCatalogue](#objectcatalogue): the [TrackedObjects](#trackedobject) in the
map frame, each with its center, size, height, Viewpoint count, promotion, Map
Ruling, Hit and Miss counts and the status derived from them. *Naming Objects*
asks a vision-language model for a name for each promoted
[TrackedObject](#trackedobject), and *Scoring a Run* compares the saved list of
[TrackedObjects](#trackedobject) with an Answer Sheet. This Subsystem is one of
the Subsystems of Label-Free Discovery; *Label-Free Discovery: Overview*, the
overview, shows how they connect.

## The stages

```mermaid
%%{init: {'themeVariables': {'fontSize': '24px'}, 'flowchart': {'rankSpacing': 28, 'nodeSpacing': 24, 'padding': 10, 'wrappingWidth': 420}}}%%
flowchart TD
    K[KeyScans] --> T[1 · Correction Track]
    I[Candidates, Depth Images,<br/>odometry pose] --> P[2 · Hold and Place]
    T --> P
    P -->|Sightings| A[3 · Association and Promotion]
    A --> C[(ObjectCatalogue)]
    G[Occupancy Grid] --> W[4 · Map Check]
    C --> W
    P -->|DepthViews| H[5 · Hit and Miss Votes]
    C --> H
    W -->|Map Ruling| C
    H -->|Hit and Miss counts| C
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| 1. Correction Track | [KeyScans](#keyscan), one at a time | the Correction as a function of time, up to the latest [KeyScan](#keyscan) | [KeyScans](#keyscan) arrive in time order, each stamped with the scan's own time; a [KeyScan's](#keyscan) poses do not change after it arrives |
| 2. Hold and Place | [HeldSightings](#heldsighting) and [HeldViews](#heldview), in any order; the [CorrectionTrack](#correctiontrack) | [Sightings](#sighting) and [DepthViews](#depthview); the inputs not yet placeable | each input's odometry pose is the robot's at the input's own timestamp; a [KeyScan](#keyscan) later than the input arrives, or the robot is standing still |
| 3. Association and Promotion | [Sightings](#sighting), in time order | the [ObjectCatalogue](#objectcatalogue): [TrackedObjects](#trackedobject), each with a center, size, height, Viewpoint count and promotion | the [Sightings](#sighting) of one physical object scatter by less than its Gate, 0.20 to 0.40 m; two physical objects stand further apart than the smaller one's Gate |
| 4. Map Check | every [TrackedObject's](#trackedobject) [Sightings](#sighting); the [Occupancy Grid](#occupancy-grid) | each [TrackedObject's](#trackedobject) Map Ruling: on a wall, in unknown space, or neither | walls appear in the [Occupancy Grid](#occupancy-grid) as occupied Pieces at least 0.40 m long; no free-standing object does, or touches one; the lidar has seen the cell every physical object stands in, unless it sees the object all round and the object is under 0.40 m across |
| 5. Hit and Miss Votes | [DepthViews](#depthview); every [TrackedObject](#trackedobject), as it stands when the [DepthView](#depthview) is placed | Hit and Miss counts per [TrackedObject](#trackedobject); dropped when Misses outnumber Hits | the [TrackedObject's](#trackedobject) center and size cover where the physical object stands, to within 0.05 m; the physical object did not move |

The second assumption of stage 2 is the one that breaks in practice: a robot
that does not drive produces no [KeyScans](#keyscan) (stage 2, *What it gets
wrong*). That of stage 5 is the tightest: a center placed wrongly, or a size
inflated by merged [Sightings](#sighting), turns Hits into Misses. Stages 4 and
5 both read the [ObjectCatalogue](#objectcatalogue) and mark its
[TrackedObjects](#trackedobject); neither reads the other's result.

## Stage 1: the Correction Track

### The idea

Odometry gives the robot's pose in the *odometry frame*: smooth and
continuous, but drifting with distance driven. SLAM gives the robot's
pose in the *map frame*, but only at [KeyScans](#keyscan). The *Correction* is the
rigid transform that takes the odometry frame to the map frame:
`map_pose = correction · odom_pose`. At a [KeyScan](#keyscan) both poses are known,
so the Correction is exact there. Between [KeyScans](#keyscan) it is unknown and is
interpolated. Frame conventions follow REP 105 [1]; [KeyScan](#keyscan) poses are
those of slam_toolbox [2].

### The data structures

All poses lie on the floor plane: a position in meters and a heading in
radians, or the equivalent 4×4 homogeneous matrix.

**Data structure: <a id="keyscan" class="def">KeyScan</a>**

A [KeyScan](#keyscan) (`KeyScan`) is the input, as the SLAM system reports it:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s since 1970 | the scan's own timestamp |
| `odom_pose` | triple (x, y, yaw), m, m, rad | the robot's pose in the odometry frame at `stamp_s` |
| `map_pose` | triple (x, y, yaw), m, m, rad | the SLAM system's pose of the robot in the map frame for that scan |

**Data structure: <a id="correctiontrack" class="def">CorrectionTrack</a>**

The [CorrectionTrack](#correctiontrack) (`CorrectionTrack`) is the output: the Correction
over time.

| Field | Kind | Holds |
|---|---|---|
| `stamps_s` | list of scalars, s since 1970 | one time per entry. The first is the start of the run, 1 ms before the first [KeyScan](#keyscan) |
| `corrections` | list of triples (x, y, yaw), parallel to `stamps_s`, m, m, rad | the Correction at each time. The first is (0, 0, 0) |
| `last_stamp_s` | scalar, s since 1970 | the last entry of `stamps_s`. The [CorrectionTrack](#correctiontrack) is defined from the start of the run up to this time, and nothing is placed beyond it |

### The algorithms

**Algorithm 1. ADD.** Add one [KeyScan's](#keyscan) Correction to the end of the [CorrectionTrack](#correctiontrack) (`placement.py:92`).

- **Inputs:** *scan*, the next [KeyScan](#keyscan)
- **Outputs:** none; *stamps_s* and *corrections* gain one entry. Refused, as
  an error, when *scan.stamp_s* ≤ *last_stamp_s*

1. *correction* ← the 4×4 matrix of *scan.map_pose* · the inverse of the
   4×4 matrix of *scan.odom_pose*
2. *yaw_rad* ← the heading of *correction*
3. *last_yaw_rad* ← the heading of the last entry of *corrections*
4. *yaw_rad* ← *last_yaw_rad* + (*yaw_rad* − *last_yaw_rad*, wrapped into
   −π to π)
5. append *scan.stamp_s* to *stamps_s*
6. append the *x* and *y* of *correction*, and *yaw_rad*, to *corrections*

---

**Algorithm 2. HOLD.** Keep the last Correction until a given time, with no [KeyScan](#keyscan)
(`placement.py:109`).

- **Inputs:** *stamp_s*, a time later than *last_stamp_s*, s
- **Outputs:** none; the track gains one entry, equal to its last Correction

1. append *stamp_s* to *stamps_s*
2. append the last entry of *corrections* to *corrections*

---

**Algorithm 3. AT.** The Correction at a given time, interpolated between entries
(`placement.py:122`).

- **Inputs:** *stamp_s*, a time from the start of the run to *last_stamp_s*, s
- **Outputs:** the Correction at *stamp_s*: a 4×4 rigid transform from the
  odometry frame to the map frame

1. *x_m*, *y_m*, *yaw_rad* ← each component of *corrections*, interpolated
   linearly in time at *stamp_s* over *stamps_s*
2. **return** the 4×4 matrix of the pose (*x_m*, *y_m*, *yaw_rad*)

Step 1 of ADD solves `map_pose = correction · odom_pose` for the
Correction.

The heading is unwrapped against the previous entry so that interpolation
between, say, +179° and −179° crosses 180° (a turn of 2°) rather than
sweeping 358° through 0°. The three components are interpolated
separately. For Corrections of a few centimeters and a few degrees, this
is indistinguishable from interpolating along the rigid motion itself
(inferred, not measured).

HOLD exists for a robot that stands still. The Correction only absorbs
odometry drift, and a robot that has not moved has not drifted, so keeping
the last Correction is nearly exact there (inferred, not measured).

### Tunable constants

None of its own. The spacing of its entries is the SLAM system's: a [KeyScan](#keyscan) after 0.3 m of travel, and none for turning in place, since the
heading threshold is 0 (read from the SLAM configuration). On `sun01`, 46
[KeyScans](#keyscan) came one every 3.8 s, or 0.27 m of travel, on average (measured,
results file).

### What it gets wrong on its own

- **Drift is spread over time, not over distance.** Odometry drifts as the
  robot moves, but the Correction is interpolated linearly in time. When
  the robot stands still for part of an interval and then drives, the
  Correction is applied too early in the standing part and too late in the
  driving part. The size of this error has not been measured.
- **A loop closure is ignored.** When the SLAM system recognizes a
  revisited place, it moves past [KeyScans](#keyscan). The [CorrectionTrack](#correctiontrack) keeps the
  poses as they first arrived, so [Sightings](#sighting) already placed stay where they
  were put. On `sun01`, eleven snapshots of the pose graph 30 s apart
  agreed with the final one to the millimeter: no closure occurred
  (measured, results file). None of the three recordings contains one.
- **A late or reordered [KeyScan](#keyscan) is refused**, not merged: ADD raises an
  error if a [KeyScan](#keyscan) is not later than the last entry, and the caller
  skips such a [KeyScan](#keyscan) with a warning. That includes a [KeyScan](#keyscan) whose time
  falls inside a stretch already covered by HOLD (read from the code).

## Stage 2: Hold and Place

### The idea

An input cannot be placed until the Correction at its timestamp is known,
and that requires a [KeyScan](#keyscan) at or after the timestamp. Each input is
therefore held, relative to the robot and with the robot's odometry pose
at that moment, until such a [KeyScan](#keyscan) arrives. Then the robot's pose in
the map is the interpolated Correction times the odometry pose, and the
input follows from it.

A robot that stands still gets no [KeyScan](#keyscan). After 10 s without one, the
last Correction is kept up to the newest held input, and everything held
is placed.

### The data structures

**Data structure: <a id="depth-image" class="def">Depth Image</a>**

A [Depth Image](#depth-image) is an input, one image from the depth camera: a distance at every
pixel, `depth_mm`, with the lens parameters `intrinsics`, an [Intrinsics](#intrinsics).
The code has no class for it; the two values travel together.

**Data structure: <a id="intrinsics" class="def">Intrinsics</a>**

[Intrinsics](#intrinsics) (`Intrinsics`) is the lens numbers of one image: its focal lengths and the
pixel where the lens axis meets it.

| Field | Kind | Holds |
|---|---|---|
| `fx_px`, `fy_px` | two scalars, pixels | the focal lengths |
| `cx_px`, `cy_px` | two scalars, pixels | the principal point, the pixel where the lens axis meets the image |

**Data structure: <a id="colourframe" class="def">ColourFrame</a>**

A [ColourFrame](#colourframe) (`ColourFrame`) is the image the color camera takes at the
same moment as a [Depth Image](#depth-image). *Finding Candidates in a Frame* cuts from it
the tile its classifier scores and the [ObjectCrop](#objectcrop) of each
[Candidate](#candidate).

**Data structure: <a id="candidate" class="def">Candidate</a>**

A [Candidate](#candidate) (`Candidate`) is the input: one compact shape standing
on the floor in one [Depth Image](#depth-image), located relative to the robot,
which *Finding Candidates in a Frame* proposes and accepts.

**Data structure: <a id="objectcrop" class="def">ObjectCrop</a>**

An [ObjectCrop](#objectcrop) (`ObjectCrop`) is a [Candidate](#candidate) cut out of the [ColourFrame](#colourframe) taken
with its [Depth Image](#depth-image), for *Naming Objects*, with the classifier's score
where *Finding Candidates in a Frame* gave one; this Subsystem only
carries it along.

**Data structure: <a id="heldsighting" class="def">HeldSighting</a>**

A [HeldSighting](#heldsighting) (`HeldSighting`) is one [Candidate](#candidate) waiting to be
placed:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s since 1970 | the [Depth Image's](#depth-image) timestamp |
| `base_in_odom` | array (4, 4), m and rotation | the robot's pose in the odometry frame at `stamp_s` |
| `in_base_xy_m` | pair (x, y), m | the [Candidate's](#candidate) center on the floor, relative to the robot: ahead, left |
| `size_m` | scalar, m | the [Candidate's](#candidate) largest dimension; passed through unchanged |
| `height_m` | scalar, m | the [Candidate's](#candidate) height; passed through unchanged |
| `crop` | an [ObjectCrop](#objectcrop) | missing when no [ColourFrame](#colourframe) was read (naming and the classifier both off) or it does not show the [Candidate](#candidate) whole |

**Data structure: <a id="heldview" class="def">HeldView</a>**

A [HeldView](#heldview) (`HeldView`) is one [Depth Image](#depth-image) waiting to be
placed:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s since 1970 | the [Depth Image's](#depth-image) timestamp |
| `base_in_odom` | array (4, 4), m and rotation | the robot's pose in the odometry frame at `stamp_s` |
| `depth_mm` | array (rows, cols) of unsigned 16-bit integers, mm | the [Depth Image](#depth-image): distance along the lens axis at each pixel, 0 where the camera has no reading |
| `intrinsics` | an [Intrinsics](#intrinsics) | the lens numbers of that image |

**Data structure: <a id="sighting" class="def">Sighting</a>**

A [Sighting](#sighting) (`Sighting`) is a [Candidate](#candidate) placed on the
map: the first output of this stage, which Association and Promotion joins into
[TrackedObjects](#trackedobject):

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s since 1970 | the [Depth Image's](#depth-image) timestamp |
| `map_xy_m` | pair (x, y), m | the [Candidate's](#candidate) center in the map frame |
| `robot_xy_m` | pair (x, y), m | the robot's position in the map frame at `stamp_s` |
| `size_m` | scalar, m | the [Candidate's](#candidate) largest dimension |
| `height_m` | scalar, m | its highest point above the floor |
| `crop` | an [ObjectCrop](#objectcrop) | as in the [HeldSighting](#heldsighting) |

A real [Sighting](#sighting) from `sun01`, the first of the Fresca can: `map_xy_m`
(−1.11, 0.38), `robot_xy_m` (0.00, 0.00), `size_m` 0.13, `height_m` 0.13.

**Data structure: <a id="depthview" class="def">DepthView</a>**

A [DepthView](#depthview) (`DepthView`) is the second output, a
[Depth Image](#depth-image) placed on the map, on which the Hit and Miss Votes
are cast:

| Field | Kind | Holds |
|---|---|---|
| `depth_mm` | array (rows, cols); 360 × 640 here, mm | distance along the lens axis at each pixel; 0 where there is no reading |
| `intrinsics` | an [Intrinsics](#intrinsics) | the lens numbers of this image; `fx_px` is 457.7 |
| `camera_in_map` | array (4, 4), m and rotation | the camera's pose in the map frame: x right, y down, z along the lens axis |
| `map_in_camera` | array (4, 4), m and rotation | its inverse |

The order of events, for one [Sighting](#sighting) (a schematic, not data from a run):

```mermaid
sequenceDiagram
    participant P as Finding Candidates
    participant H as Hold and Place
    participant S as SLAM system
    S->>H: KeyScan k (time t_k)
    P->>H: accepted Candidate at time t, t_k < t
    Note over H: HeldSighting: t > last KeyScan
    S->>H: KeyScan k+1 (time t_k+1 ≥ t)
    Note over H: Correction at t interpolated<br/>between t_k and t_k+1
    H->>H: Sighting
```

### The algorithms

**Algorithm 4. SPLIT-READY.** Separate the held inputs the [CorrectionTrack](#correctiontrack) now covers
from the rest (`placement.py:131`).

- **Inputs:** *held*, [HeldSightings](#heldsighting) or [HeldViews](#heldview), in any order
- **Inputs:** *track*, the [CorrectionTrack](#correctiontrack)
- **Outputs:** *ready*, those at or before *track.last_stamp_s*; *waiting*,
  the rest, still held

1. *ready* ← the entries of *held* with *stamp_s* ≤ *track.last_stamp_s*
2. *waiting* ← the entries of *held* with *stamp_s* > *track.last_stamp_s*

---

**Algorithm 5. PLACE-READY.** Place the [HeldSightings](#heldsighting) the [CorrectionTrack](#correctiontrack) now covers
(`placement.py:138`).

- **Inputs:** *held*, the [HeldSightings](#heldsighting); *track*, the [CorrectionTrack](#correctiontrack)
- **Outputs:** *placed*, a list of [Sighting](#sighting); *waiting*, the [HeldSightings](#heldsighting)
  still held

1. *ready*, *waiting* ← SPLIT-READY(*held*, *track*)
2. **for each** *item* in *ready* **do**
   1. *base_in_map* ← AT(*item.stamp_s*) · *item.base_in_odom*, the
      robot's pose in the map frame
   2. *centre* ← *base_in_map* · the point *item.in_base_xy_m* on the
      floor
   3. append to *placed* a [Sighting](#sighting) with
      - *stamp_s* ← *item.stamp_s*
      - *map_xy_m* ← the *x* and *y* of *centre*
      - *robot_xy_m* ← the position of *base_in_map*
      - *size_m*, *height_m*, *crop* ← those of *item*

---

**Algorithm 6. PLACE-READY-VIEWS.** Place the [HeldViews](#heldview) the [CorrectionTrack](#correctiontrack)
now covers (`placement.py:164`).

- **Inputs:** *held*, the [HeldViews](#heldview); *track*, the [CorrectionTrack](#correctiontrack)
- **Inputs:** *camera_in_base*, the camera's fixed 4×4 pose on the robot,
  including its height and pitch
- **Outputs:** *placed*, a list of [DepthView](#depthview); *waiting*, the [HeldViews](#heldview) still held

1. *ready*, *waiting* ← SPLIT-READY(*held*, *track*)
2. **for each** *item* in *ready* **do**
   1. *camera_in_map* ← AT(*item.stamp_s*) · *item.base_in_odom* ·
      *camera_in_base*
   2. append to *placed* a [DepthView](#depthview) with *item.depth_mm*,
      *item.intrinsics*, *camera_in_map* and its inverse

---

**Algorithm 7. PLACE-IF-IDLE.** Keep the last Correction when no [KeyScan](#keyscan) has come for
10 s, and place what is held (`pipeline.py:187`).

- **Inputs:** *now_s*, the timestamp of the newest [Depth Image](#depth-image), s
- **Inputs:** the [HeldSightings](#heldsighting) and [HeldViews](#heldview), and the [CorrectionTrack](#correctiontrack)
- **Outputs:** whether anything was placed

1. *newest_s* ← the latest *stamp_s* among everything held; none when
   nothing is held
2. *is_idle* ← *now_s* − *last_stamp_s* ≥ 10 s
3. **if** *newest_s* is none, or not *is_idle*, or *newest_s* ≤
   *last_stamp_s* **then return** false
4. HOLD(*newest_s*)
5. place everything held, as after a [KeyScan](#keyscan)
6. **return** true

### The order within a batch

Stages 2 to 5 run together, on one batch of held inputs at a time. A batch is
released by a new [KeyScan](#keyscan), which is added to the
[CorrectionTrack](#correctiontrack) first (`add_key_scan`), or by
PLACE-IF-IDLE, which runs after each [Depth Image](#depth-image) used. In both
cases `place_held` then works in a fixed order (read from the code):

1. the held inputs the [CorrectionTrack](#correctiontrack) now covers are
   placed; the rest stay held
2. the batch's [Sightings](#sighting) are added to the
   [ObjectCatalogue](#objectcatalogue) in time order, and it is settled once
3. every [DepthView](#depthview) of the batch votes on every
   [TrackedObject](#trackedobject)
4. the Map Check judges every [TrackedObject](#trackedobject) (`judge_structure`)

A new [Occupancy Grid](#occupancy-grid) also runs the Map Check, outside any
batch (`set_map`). The same order holds when a recording is replayed and when
the robot drives. The run starts at the first [KeyScan](#keyscan):
[Depth Images](#depth-image) that arrive before it are not held at all.

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| An input is ready when its `stamp_s` is no later than `last_stamp_s` (a rule, not a number) | | its delay is one [KeyScan](#keyscan) interval, about 3.8 s on average on `sun01` (measured, results file) |
| `idle_s`, the wait without a [KeyScan](#keyscan) before the last Correction is kept | 10 s | a guess; not tuned |

### What it gets wrong on its own

- **A robot that does not drive waits 10 s.** No [KeyScan](#keyscan) is added while
  the robot stands or turns in place. The gaps are long on every recording
  (measured, results file):

  | Recording | Longest gap between [KeyScans](#keyscan) | Time after the last [KeyScan](#keyscan) | Movement after it |
  |---|---|---|---|
  | `disc1` | 33 s | 60 s | 0.04 m, 6° |
  | `disc3` | 82 s | 111 s | 0.26 m, 4° |
  | `sun01` | 26 s | 44 s | 0.01 m |

  Without the 10 s rule, whatever comes after the last [KeyScan](#keyscan) is never
  placed: on `disc3`, 1,507 of 4,288 [Candidates](#candidate), and three of the six
  objects laid out for the recording were never promoted. With it, all six
  are promoted (results file).
- **A robot that turns in place, or creeps, is placed with an old
  Correction.** PLACE-IF-IDLE tests only for the absence of a [KeyScan](#keyscan),
  not for the absence of motion. On `disc3` the robot moved 0.26 m in its
  last 111 s without a [KeyScan](#keyscan); odometry drift over that motion is not
  corrected (read from the code; the size of the error is not measured).
- **[HeldViews](#heldview) are large.** Each 640 × 360 image is about 0.46 MB.
  With the 10 s rule, at two frames a second, at most about 20 are held
  while standing, or about 9 MB (computed from the image size, not
  measured).
- **The odometry pose is taken as given.** If the caller attaches the
  odometry at the wrong moment, the placement error is the robot's
  motion over that offset; the stage cannot detect it.

## Stage 3: Association and Promotion

### The idea

Each [Sighting](#sighting) joins the existing [TrackedObject](#trackedobject) it is closest to, provided it lies
within that [TrackedObject's](#trackedobject) *Gate*, a radius around the [TrackedObject's](#trackedobject) center
(nearest-neighbor gating [3]). A [Sighting](#sighting) that falls in no Gate starts a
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
| `structure`, `hit_frames`, `miss_frames` | scalar, two counts | the Map Ruling of stage 4 and the Hit and Miss counts of stage 5: missing, 0 and 0 in a new [TrackedObject](#trackedobject) |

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

**Algorithm 8. GATE-FOR.** The [TrackedObject's](#trackedobject) Gate: its size, held within fixed limits
(`objects.py:186`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Outputs:** the radius of the Gate around *tracked.xy_m*, m

1. **return** *tracked.size_m*, raised to 0.20 m if smaller and lowered to
   0.40 m if larger

---

**Algorithm 9. ADD.** Join one [Sighting](#sighting) to the nearest [TrackedObject](#trackedobject), measured in Gates, or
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

**Algorithm 10. OVERLAPPING-PAIR.** Find two [TrackedObjects](#trackedobject) that lie closer than the smaller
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

**Algorithm 11. SETTLE.** Join overlapping [TrackedObjects](#trackedobject), then decide promotion
(`objects.py:229`).

- **Inputs:** *objects*, after a batch of ADD calls (Algorithm 9)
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

**Algorithm 12. COUNT-VIEWPOINTS.** Count the distinct places and directions a [TrackedObject](#trackedobject)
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

![The ObjectCatalogue on sun01](img/catalog-sun01.png)

*The [ObjectCatalogue](#objectcatalogue) at the end of `sun01`. Dark squares: occupied cells of the
lidar map. Blue crosses: the six physical objects laid out and measured
for the recording, turned 162° to the map by the robot's heading at the
start. Green circles: promoted [TrackedObjects](#trackedobject), drawn at their `size_m`. Orange
squares and red crosses: promoted [TrackedObjects](#trackedobject) that the Map Check or the Hit
and Miss Votes ruled out, as on a wall or as seen through. Gray dots: [TrackedObjects](#trackedobject) never promoted.*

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
*Finding Candidates in a Frame*, on all of the Proposer's [Candidates](#candidate). The two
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
  a stretch of wall or a patch of noise seen from two places. The Map
  Check and the Hit and Miss Votes deal with both.

## Stage 4: the Map Check

### The idea

The Proposer, the stage of *Finding Candidates in a Frame* that
finds compact shapes rising from the floor, reports walls as readily as
free-standing objects, and the lidar map, an [Occupancy Grid](#occupancy-grid) [4], already
holds the walls. "Is this spot occupied" is not the test: the lidar can
see a box too. What distinguishes a wall is length. Occupied cells that
touch form a *Piece*; a [TrackedObject](#trackedobject) that lies near a long Piece is on a wall.

The map gives a second test. The lidar sweeps the floor the camera looks
at, so the cell a physical object stands in has been seen: it is free or
occupied (inferred; measured for nine [TrackedObjects](#trackedobject) below). A [TrackedObject](#trackedobject) in a cell
the lidar has never seen, or off the grid, has been placed behind a wall
or past the map's edge.

There is one exception. The lidar never sees inside a thing it sees all
round, so a post appears in the map as a ring of occupied cells with
never-seen cells in the middle, and a [TrackedObject](#trackedobject) placed on the post's center
would be ruled out. Never-seen cells that touch by a side form a *Patch*.
A Patch that does not reach the edge of the grid and is no larger than a
0.40 m square is the inside of something too small to be a wall, and
rules nothing out.

![The post of room2 on the Occupancy Grid](img/checking-objects-post-room2.png)

*The [Occupancy Grid](#occupancy-grid) of `room2` around a post 0.17 m square; each cell is
0.05 m. Black cells are occupied, white free, gray never seen. Green
circle: the center of the [TrackedObject](#trackedobject) found there. The four gray cells are one
Patch of 0.01 m², closed in by occupied and free cells.*

A [TrackedObject](#trackedobject) is not judged at its center. Association sometimes joins the
[Sightings](#sighting) of two neighbors, and the center then lies between them. The
[TrackedObject](#trackedobject) is judged at its *usual-height place*: the mean position of the
[Sightings](#sighting) whose height is within 30% of the [TrackedObject's](#trackedobject) own, which leaves out
a taller or lower neighbor.

The result is the [TrackedObject's](#trackedobject) *Map Ruling*: "wall", "unknown", or none. It is
a mark, not a removal, and it is not final. A [TrackedObject's](#trackedobject) [Sightings](#sighting) and the
map both grow, so every [TrackedObject](#trackedobject) is judged again after each batch of
[Sightings](#sighting) and whenever a new [Occupancy Grid](#occupancy-grid) arrives, and a Map Ruling that
no longer holds is cleared.

### The data structures

**Data structure: <a id="occupancy-grid" class="def">Occupancy Grid</a>**

The [Occupancy Grid](#occupancy-grid) is the input, from the SLAM system:

| Field | Kind | Holds |
|---|---|---|
| `values` | array (rows, cols) | for each square cell, −1 when the lidar has never seen it, otherwise 0 to 100; a cell is occupied at 65 or more |
| `cell_m` | scalar, m | the side of one cell; 0.05 on these recordings |
| `origin_xy_m` | pair (x, y), m | the map position of the corner of cell (0, 0); rows run along y, columns along x |

Until the first [Occupancy Grid](#occupancy-grid) arrives, no [TrackedObject](#trackedobject) has a Map Ruling.

Real values from `live1221c`, at the end of the run: 145 × 252 cells, of
which 1,007 are occupied, 11,141 free and 24,392 never seen (counted on
the run's saved map).

**Data structure: <a id="structuremap" class="def">StructureMap</a>**

From it the stage builds, once per [Occupancy Grid](#occupancy-grid), the [StructureMap](#structuremap)
(`StructureMap`), which holds the Pieces. The last two fields have one entry
per occupied cell,
N in all:

| Field | Kind | Holds |
|---|---|---|
| `is_unknown` | array (rows, cols) of boolean | whether the lidar has never seen each cell |
| `unknown_patch_m2` | array (rows, cols), m² | for each cell, the area of its Patch: 0 for a cell that has been seen, infinite for a Patch that reaches the edge of the grid |
| `cell_m`, `origin_xy_m` | scalar; pair (x, y), m | as in the [Occupancy Grid](#occupancy-grid) |
| `centre_xy_m` | array (N, 2), m | the center of each occupied cell in the map frame |
| `piece_length_m` | array (N,), m | for each occupied cell, the longer side of the bounding box of its Piece |

### The algorithms

**Algorithm 13. FROM-GRID.** Build the [StructureMap](#structuremap) from an [Occupancy Grid](#occupancy-grid)
(`structure.py:111`).

- **Inputs:** *values*, *cell_m*, *origin_xy_m*, the [Occupancy Grid](#occupancy-grid)
- **Outputs:** the [StructureMap](#structuremap)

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

---

**Algorithm 14. PATCH-AREAS-M2.** Measure the Patch each cell belongs to
(`structure.py:58`).

- **Inputs:** *is_unknown*, array (rows, cols) of boolean
- **Inputs:** *cell_m*, the side of one cell, m
- **Outputs:** *unknown_patch_m2*, array (rows, cols), m²

1. *patches* ← the cells of *is_unknown*, numbered by groups that touch by
   a side (connected-component labeling, 4 neighbors)
2. *area_m2* of each Patch ← its number of cells · *cell_m*²
3. *area_m2* ← infinite, for each Patch with a cell in the first or last
   row or column of the grid
4. **return** for each cell the *area_m2* of its Patch, and 0 for a cell
   in no Patch

---

**Algorithm 15. IS-UNMAPPED.** Whether a position lies in unknown space: off the grid,
or in a Patch too large to be the inside of a small thing
(`structure.py:117`).

- **Inputs:** *map_xy_m*, a position in the map frame, m
- **Outputs:** true or false

1. *col*, *row* ← (*map_xy_m* − *origin_xy_m*) / *cell_m*, rounded down
2. **if** *row*, *col* is off the grid **then return** true
3. **return** *unknown_patch_m2* at *row*, *col* > (0.40 m)²

---

**Algorithm 16. IS-STRUCTURE.** Whether a position lies on a long Piece
(`structure.py:134`).

- **Inputs:** *map_xy_m*, a position in the map frame, m
- **Outputs:** true or false; false when no cell is occupied

1. *distance_m* ← the distance from *map_xy_m* to each entry of
   *centre_xy_m*
2. *nearest* ← the occupied cell with the smallest *distance_m*
3. **return** *distance_m* of *nearest* ≤ 0.15 m and *piece_length_m* of
   *nearest* ≥ 0.40 m

---

**Algorithm 17. VERDICT.** The Map Ruling for a position (`structure.py:126`).

- **Inputs:** *map_xy_m*, a position in the map frame, m
- **Outputs:** "unknown", "wall" or none

1. **if** IS-UNMAPPED(*map_xy_m*) **then return** "unknown"
2. **if** IS-STRUCTURE(*map_xy_m*) **then return** "wall"
3. **return** none

---

**Algorithm 18. USUAL-HEIGHT-XY-M.** The [TrackedObject's](#trackedobject) usual-height place
(`objects.py:140`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Inputs:** *min_sightings*, the fewest agreeing [Sightings](#sighting) that count
- **Outputs:** a position in the map frame, m

1. *agreeing_xy_m* ← the *map_xy_m* of each [Sighting](#sighting) of *tracked* with
   |*sighting.height_m* − *tracked.height_m*| ≤ 0.3 · *tracked.height_m*
2. **if** *agreeing_xy_m* has fewer than *min_sightings* entries **then
   return** *tracked.xy_m*
3. **return** the mean of *agreeing_xy_m*

---

**Algorithm 19. JUDGE-STRUCTURE.** Give every [TrackedObject](#trackedobject) its Map Ruling from the newest
[Occupancy Grid](#occupancy-grid) (`pipeline.py:207`).

- **Inputs:** *objects*, every [TrackedObject](#trackedobject) of the [ObjectCatalogue](#objectcatalogue), promoted or not
- **Outputs:** none; each *tracked.structure* is "unknown", "wall" or none

1. **if** no [Occupancy Grid](#occupancy-grid) has arrived **then return**
2. **for each** *tracked* in *objects* **do**
   1. *place_xy_m* ← USUAL-HEIGHT-XY-M(*tracked*), with
      *min_sightings* = 5
   2. *tracked.structure* ← VERDICT(*place_xy_m*)

The unknown test comes first, so the two Map Rulings never overlap: a
[TrackedObject](#trackedobject) in unknown space within reach of a wall is "unknown". A [TrackedObject](#trackedobject) in
a small closed Patch goes on to the wall test. The post of `room2` passes
it: its ring is one Piece 0.25 m long, under the 0.40 m of a wall.

The Patch rule was introduced for that post, whose [TrackedObject](#trackedobject) was ruled
"unknown". The limit was not fitted: across four recordings, the Patch
under the post is 0.01 m², and every other [TrackedObject](#trackedobject) ruled "unknown" lies in
a Patch of 9 m² or more that reaches the edge of the grid (results file).
Replayed with the rule, the post and the column of `hard01` are kept, one
[TrackedObject](#trackedobject) of `disc3` is kept, and two [TrackedObjects](#trackedobject) of `sun01` change from
"unknown" to "wall" (results file).

The usual-height place was introduced for the second Fresca can of
`disc3`, which stood about 0.2 m from the end of a row of standing record
covers. One [TrackedObject](#trackedobject) held both: 55 of its 119 [Sightings](#sighting) have the can's
height, and the other 64 are mostly the covers, 0.32 m tall at the median.
Its center lay 0.13 m from the covers' occupied cells, inside the 0.15 m
reach, and the can was ruled "wall". The 55 [Sightings](#sighting) of the can's own
height center 0.19 m away, outside it (results file). Replayed with both
rules, 4 of 42 Map Rulings change on `disc3` and none of 36 on `sun01`
(results file).

On `live1221c` the centers of all nine *kept* [TrackedObjects](#trackedobject)
(defined in stage 5, *The status of a TrackedObject*) lie in free cells
(measured on the run's saved map). The four the user named as placed
objects (two cans and two boxes, 0.09 to 0.18 m in size) have their
nearest occupied cell 0.19 to 0.71 m away: the lidar did not record them
at all. The likely reason is that its scan plane passes above them
(inferred, not measured).

![The ObjectCatalogue on live1221c](img/catalog-live1221c.png)

*The [ObjectCatalogue](#objectcatalogue) at the end of `live1221c`, on the [Occupancy Grid](#occupancy-grid) of that
moment. Black cells are occupied, white free, gray never seen; grid lines
are 1 m apart and the green triangle is the robot's start. Each circle is
a [TrackedObject](#trackedobject), drawn at its `size_m`, with its `object_id` beside it. Green:
kept. Orange: ruled "wall". Purple: ruled "unknown"; most lie in the gray
beyond the right-hand wall. Red: dropped by the votes of stage 2. Gray
circles: [TrackedObjects](#trackedobject) with at least three [Sightings](#sighting) that were never promoted.
The run predates the usual-height place and the Patch rule: each [TrackedObject](#trackedobject)
was judged at its center, and any never-seen cell ruled it "unknown".*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `reach_m`, how near the nearest occupied cell must be | 0.15 m | fitted to `disc1` |
| `min_structure_m`, the shortest Piece that counts as a wall | 0.40 m | fitted to `disc1`, where the box's Piece was 0.25 m and the shortest wall Piece marked 0.45 m: a thin margin (results file). Its square, 0.16 m², is also the largest closed Patch that rules nothing out: reused, not fitted |
| `OCCUPIED_AT`, the grid value from which a cell is occupied | 65 | the default of the tool that saves the SLAM system's maps; not tuned |
| `SIZE_SLACK`, how far a [Sighting's](#sighting) height may differ from the [TrackedObject's](#trackedobject) and still agree | 0.3 of the [TrackedObject's](#trackedobject) height | a guess, not tuned; it separated the can from the covers on `disc3` |
| `min_sightings`, the fewest agreeing [Sightings](#sighting) for a usual-height place | 5 | the number of [Sightings](#sighting) needed for promotion, reused; not tuned |

### What it gets wrong on its own

- **A row of physical objects, or one long one, is a wall.** Two record
  sleeves side by side on `disc1` made a Piece 0.65 m long and were marked
  (results file).
- **A physical object touching a wall is a wall.** On `name01` the big
  box, found 0.10 m from where it stood, touches the end of a low wall on
  the map; together they form one Piece 0.80 m long, and the box is ruled
  "wall" (results file). The big box of `sun01` is ruled "wall" too; the
  `sun01` figure of stage 3 shows it. A rule that sets
  aside the cells under the [TrackedObject](#trackedobject) was tried on the recordings: it brings
  back both boxes, and 19 other [TrackedObjects](#trackedobject) that were not identified. It was
  not adopted (results file).
- **Short structure passes as a free-standing object.** The [Occupancy
  Grid](#occupancy-grid) breaks walls; one wall on `disc1` lay on a Piece of a single cell.
  On `live1221c` [TrackedObject](#trackedobject) 52 is kept 0.10 m from a Piece 0.25 m long, and
  the user names one of [TrackedObjects](#trackedobject) 52 and 69 as sitting on a pillar (results
  file; distances measured on the saved map).
- **The margin is one cell.** [TrackedObject](#trackedobject) 68 on `live1221c` is within reach,
  0.14 m from a Piece 0.35 m long: one more 0.05 m cell in that Piece
  would rule it "wall" (measured on the saved map).
- **Only the nearest cell counts.** A [TrackedObject](#trackedobject) nearer a short fragment than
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
  and the [TrackedObject](#trackedobject) is "unknown" again (read from the code).
- **A [TrackedObject](#trackedobject) ahead of the map is "unknown" for a while.** If the camera
  places a [TrackedObject](#trackedobject) before the lidar map covers its cell, the Map Ruling
  stands until a later [Occupancy Grid](#occupancy-grid) clears it (read from the code; not
  observed).
- **A Map Ruling stops nothing.** A ruled-out [TrackedObject](#trackedobject) still takes
  [Sightings](#sighting), is promoted and is voted on (read from the code).

## Stage 5: Hit and Miss Votes

### The idea

A [DepthView](#depthview) whose view passes through a [TrackedObject's](#trackedobject) place and shows the
floor or wall beyond it says that nothing stands there. This is the
free-space evidence used in occupancy mapping [4] and in change detection
between visits [5]. Each [TrackedObject](#trackedobject) is modeled as an upright [Cylinder](#cylinder) on the
floor, projected into each [DepthView](#depthview) as a [Window](#window) of pixels. Each
reading in the [Window](#window) is placed back in the room and classified, and the
[DepthView](#depthview) gives one [FrameVerdict](#frameverdict). A Hit or a Miss is counted as a vote. A
[TrackedObject](#trackedobject) with more Misses than Hits is dropped. A dropped [TrackedObject](#trackedobject) keeps its
[Sightings](#sighting) and votes: further Hits bring it back, and its later [Sightings](#sighting)
join it and do not start a new [TrackedObject](#trackedobject).

### The data structures

**Data structure: <a id="cylinder" class="def">Cylinder</a>**

The [Cylinder](#cylinder) (`Cylinder`) stands for one [TrackedObject](#trackedobject):

| Field | Kind | Holds |
|---|---|---|
| `centre_xy_m` | pair (x, y), m | the [TrackedObject's](#trackedobject) `xy_m` |
| `radius_m` | scalar, m | half the [TrackedObject's](#trackedobject) `size_m`, plus 0.05 m of slack for position error |
| `height_m` | scalar, m | the [TrackedObject's](#trackedobject) `height_m` |

**Data structure: <a id="window" class="def">Window</a>**

The [Window](#window) is the block of pixels the [Cylinder](#cylinder) covers in one [DepthView](#depthview); the code
has no class for it. It is missing when the [Cylinder's](#cylinder) center is out of the image or
outside the range band:

| Field | Kind | Holds |
|---|---|---|
| `row_lo`, `row_hi` | two scalars, pixels | rows from the [Cylinder's](#cylinder) top down to the floor cut, 0.04 m above the floor |
| `col_lo`, `col_hi` | two scalars, pixels | columns one `radius_m` either side of the [Cylinder's](#cylinder) center |
| `centre_depth_m` | scalar, m | distance along the lens axis to the [Cylinder's](#cylinder) center |

**Data structure: <a id="readings" class="def">Readings</a>**

The [Readings](#readings) are the [Window's](#window) pixels that have a reading, M in all; the code has no class for them:

| Field | Kind | Holds |
|---|---|---|
| `depth_m` | array (M,), m | each reading's distance along the lens axis |
| `points` | array (M, 3), m | each reading as a point (x, y, z) in the map frame; z is height above the floor |

**Data structure: <a id="frameverdict" class="def">FrameVerdict</a>**

A [FrameVerdict](#frameverdict) (`FrameVerdict`) is the output for one [DepthView](#depthview) and one [TrackedObject](#trackedobject). It
is one of four values, and missing when the [Window](#window) is missing:

| Value | Meaning |
|---|---|
| *Hit* | at least a tenth of the [Readings](#readings) are *present*: above the floor cut and inside the [Cylinder](#cylinder), with tolerance |
| *Miss* | at least half are *through*: not present, and further from the camera than the [Cylinder's](#cylinder) far side |
| *blocked* | at least half are *in front*: nearer than the [Cylinder's](#cylinder) near side, so something hides the place |
| *unknown* | none of the above, or fewer than five [Readings](#readings) |

Real counts from `sun01`, at the end of the run:

| [TrackedObject](#trackedobject) | `hit_frames` | `miss_frames` | Dropped |
|---|---|---|---|
| Diet Coke can | 44 | 0 | no |
| little box | 121 | 1 | no |
| tape measure | 47 | 5 | no |
| false [TrackedObject](#trackedobject) at (0.05, 0.23) | 2 | 37 | yes |

### The algorithms

**Algorithm 20. WINDOW-PX.** The [Window](#window) a [Cylinder](#cylinder) covers in one [DepthView](#depthview)
(`see_through.py:112`).

- **Inputs:** *cylinder*, a [Cylinder](#cylinder); *view*, a [DepthView](#depthview)
- **Outputs:** a [Window](#window), or none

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
10. hold *row_lo*, *row_hi*, *col_lo* and *col_hi* within the image, and
    *col_lo* at 60 or more
11. **return** none **if** the block is empty
12. **return** *row_lo*, *row_hi*, *col_lo*, *col_hi* and *depth_m*, as
    *centre_depth_m*

---

**Algorithm 21. FRAME-VERDICT.** What one [DepthView](#depthview) says about one [TrackedObject](#trackedobject)
(`see_through.py:172`).

- **Inputs:** *cylinder*, the [TrackedObject's](#trackedobject) [Cylinder](#cylinder); *view*, a [DepthView](#depthview)
- **Outputs:** a [FrameVerdict](#frameverdict), or none when the [TrackedObject's](#trackedobject) place is not in view

1. *window* ← WINDOW-PX(*cylinder*, *view*)
2. **if** *window* is none **then return** none
3. *depth_m*, *points* ← the [Readings](#readings) of *window*: each pixel with a
   reading, as its distance along the lens axis and as a point in the map
   frame, by *view.intrinsics* and *view.camera_in_map*; when there are
   more than 1,500, every *k*-th in row order, with *k* the smallest whole
   number that leaves 1,500 or fewer
4. **if** there are fewer than 5 [Readings](#readings) **then return** unknown
5. *step_m* ← *centre_depth_m*² / (*fx_px* · 0.075 m), one step of stereo
   depth at that range
6. *tolerance_m* ← 2 · *step_m*
7. *off_centre_m* ← the horizontal distance of each of *points* from
   *cylinder.centre_xy_m*
8. *is_present* ← the [Readings](#readings) with *z* ≥ 0.04 m and *off_centre_m* ≤
   *cylinder.radius_m* + *tolerance_m*
9. *is_through* ← the [Readings](#readings) not in *is_present*, with *depth_m* >
   *centre_depth_m* + *cylinder.radius_m* + *tolerance_m*
10. *is_in_front* ← the [Readings](#readings) with *depth_m* < *centre_depth_m* −
    *cylinder.radius_m* − *tolerance_m*
11. **if** the share of [Readings](#readings) in *is_present* ≥ 0.10 **then return**
    Hit
12. **if** the share in *is_through* ≥ 0.50 **then return** Miss
13. **if** the share in *is_in_front* ≥ 0.50 **then return** blocked
14. **return** unknown

---

**Algorithm 22. ADD-VOTES.** Let one [DepthView](#depthview) vote on every [TrackedObject](#trackedobject)
(`see_through.py:222`).

- **Inputs:** *objects*, every [TrackedObject](#trackedobject) of the [ObjectCatalogue](#objectcatalogue), promoted or not, as it
  stands
- **Inputs:** *view*, one [DepthView](#depthview)
- **Outputs:** none; each [TrackedObject](#trackedobject) in view gains a Hit or a Miss, or nothing

1. **for each** *tracked* in *objects* **do**
   1. *verdict* ← FRAME-VERDICT(the [Cylinder](#cylinder) of *tracked*, *view*)
   2. **if** *verdict* is Hit **then** *tracked.hit_frames* ←
      *tracked.hit_frames* + 1
   3. **if** *verdict* is Miss **then** *tracked.miss_frames* ←
      *tracked.miss_frames* + 1

A [TrackedObject](#trackedobject) is dropped while its `miss_frames` exceed its `hit_frames`.

`tolerance_m` is two steps of stereo depth. It grows with the square of
range, as stereo depth error does: one step of disparity is z²/(f·b), with
f the focal length `fx_px` and b the 0.075 m baseline. At 1 m
`tolerance_m` is 0.06 m; at 2 m, 0.23 m (computed from the formula). A Hit
needs only a tenth of the [Window](#window) present because a thin physical object
fills little of its [Window](#window).

Offline, every [DepthView](#depthview) of a recording is instead counted against each
[TrackedObject's](#trackedobject) final place; on `sun01` both remove the same five [TrackedObjects](#trackedobject) (measured with
the package).

### The status of a TrackedObject

The Map Ruling, the votes and promotion combine into one status (`status_of`),
the first of these that applies:

| Status | When |
|---|---|
| "wall" or "unknown" | the [TrackedObject](#trackedobject) has that Map Ruling |
| "dropped" | its `miss_frames` exceed its `hit_frames` |
| "promoted" | `is_promoted` is true |
| "candidate" | none of the above |

A [TrackedObject](#trackedobject) with the status "promoted" is *kept*. Kept
[TrackedObjects](#trackedobject) are intended for the mission layer, which does
not yet consume them, and are the ones *Naming Objects* names, by showing images
of them to a vision-language model. The status is derived each time it is read
and is not stored. Neither the Map Check nor the votes delete a
[TrackedObject](#trackedobject), and both are repeated as the run goes on, so
either result can be reversed.

### Tunable constants

None of the numbers was fitted to a recording (from the code):

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `floor_cut_m`; `min_range_m`, `max_range_m`; `left_margin_px` | 0.04 m; 0.3 m, 2.0 m; 60 columns | the Proposer's, so the check looks where the Proposer looks |
| `position_slack_m`, added to the [Cylinder's](#cylinder) radius | 0.05 m | the position error of the placed objects on `disc3`, 0.04 to 0.09 m |
| `tolerance_steps`, the depth tolerance | 2 stereo steps | from the camera's geometry |
| `min_present_share`, the share present for a Hit | 0.10 | set before the experiment |
| `min_verdict_share`, the share through for a Miss, or in front for blocked | 0.50 | set before the experiment |
| `min_readings`, the fewest [Readings](#readings) | 5 | set before the experiment |
| `max_readings`, the most [Readings](#readings) used of one window | 1,500 | for speed; on `sun01` no [TrackedObject's](#trackedobject) status changes (results file) |
| Dropped when Misses outnumber Hits (a rule, not a number) | | set before the experiment. Dropping at a Miss share of 25% or 40% was tried on the recordings and loses real objects: at 40%, still the Diet Coke can of `sun01` (results file) |

### What it gets wrong on its own

- **A moved physical object is dropped where it was, and nothing says
  where it went.** The can knocked over on `disc1` was dropped: 16 Hits,
  68 Misses (results file).
- **A thin physical object in an oversized [Cylinder](#cylinder) is seen through.** A
  single chair caster on `disc3` was dropped; either the chair moved, or a
  0.14 m [Cylinder](#cylinder) plus slack is much wider than a caster. Not resolved
  (results file).
- **A [TrackedObject](#trackedobject) hidden behind another survives.** Its [FrameVerdicts](#frameverdict) are blocked,
  which vote neither way: [TrackedObject](#trackedobject) 17 on `disc1`, 0.3 m behind the box,
  19 Hits, 1 Miss, 11 blocked (results file).
- **A misplaced real [TrackedObject](#trackedobject) is dropped**, since its recorded place is
  empty: the dehumidifier glimpse on `disc1` (results file).
- **Early votes are cast against a moving center.** While the robot
  drives, a [DepthView](#depthview) votes on the [TrackedObject](#trackedobject) as it stands when the [DepthView](#depthview) is placed, before later [Sightings](#sighting) have settled its `xy_m` and
  `size_m` (read from the code).
- **The votes use the center, not the usual-height place.** A [TrackedObject](#trackedobject)
  that holds two neighbors is checked between them (read from the code).
- **A false [TrackedObject](#trackedobject) can collect only Hits.** [TrackedObject](#trackedobject) 30 on `live1221c` has
  19 [Sightings](#sighting) from 3 Viewpoints, 27 Hits and no Misses, and the user
  found nothing there. Not explained (results file).

## References

[1] W. Meeussen, *REP 105: Coordinate Frames for Mobile Platforms*, ROS
Enhancement Proposals, 2010.

[2] S. Macenski and I. Jambrecic, "SLAM Toolbox: SLAM for the dynamic
world," *Journal of Open Source Software* 6(61), 2783, 2021.

[3] Y. Bar-Shalom and T. E. Fortmann, *Tracking and Data Association*,
Academic Press, 1988.

[4] A. Elfes, "Using occupancy grids for mobile robot perception and
navigation," *Computer* 22(6), 46–57, 1989.

[5] R. Ambruş, N. Bore, J. Folkesson and P. Jensfelt, "Meta-rooms:
Building and maintaining long term spatial models in a dynamic world,"
*IEEE/RSJ International Conference on Intelligent Robots and Systems*,
2014.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| 1. Correction Track | `dome_semantic/discovery/catalogue/placement.py` | `KeyScan`, `CorrectionTrack`, `CorrectionTrack.add`, `CorrectionTrack.hold`, `CorrectionTrack.at`, `planar_matrix` |
| 2. Hold and Place | `dome_semantic/discovery/catalogue/placement.py` | `HeldSighting`, `HeldView`, `split_ready`, `place_ready`, `place_ready_views` |
| 2. Hold and Place, what is held | `dome_semantic/discovery/pipeline.py` | `LabelFreeDiscoveryPipeline.add_frame` |
| 2. Hold and Place, the standing-still rule | `dome_semantic/discovery/pipeline.py` | `LabelFreeDiscoveryPipeline.add_key_scan`, `LabelFreeDiscoveryPipeline.place_if_idle` |
| 2. Hold and Place, the start of the run | `dome_semantic/ros/discovery_node.py` | `start_pipeline`, `take_key_scan`, `take_depth` |
| 3. Association and Promotion | `dome_semantic/discovery/catalogue/objects.py` | `AssociationTuning`, `Sighting`, `TrackedObject`, `gate_for`, `count_viewpoints`, `ObjectCatalogue.add`, `ObjectCatalogue.overlapping_pair`, `ObjectCatalogue.settle` |
| 4. Map Check | `dome_semantic/discovery/catalogue/structure.py` | `StructureTuning`, `patch_areas_m2`, `StructureMap`, `StructureMap.from_grid`, `StructureMap.is_unmapped`, `StructureMap.is_structure`, `StructureMap.verdict` |
| 4. Map Check, the usual-height place | `dome_semantic/discovery/catalogue/objects.py` | `SIZE_SLACK`, `agrees`, `TrackedObject.usual_height_xy_m` |
| 4. Map Check, when it runs | `dome_semantic/discovery/pipeline.py` | `LabelFreeDiscoveryPipeline.set_map`, `LabelFreeDiscoveryPipeline.judge_structure` |
| 4. Map Check, the arrival of an Occupancy Grid | `dome_semantic/ros/discovery_node.py` | `take_map` |
| 5. Hit and Miss Votes | `dome_semantic/discovery/catalogue/see_through.py` | `SeeThroughTuning`, `Cylinder`, `DepthView`, `FrameVerdict`, `cylinder_for`, `window_px`, `pixel_points_in_map`, `frame_verdict`, `add_votes`, `is_dropped` |
| 5. Hit and Miss Votes, the status | `dome_semantic/discovery/catalogue/status.py` | `dropped`, `status_of` |
| The order within a batch, stages 2 to 5 | `dome_semantic/discovery/pipeline.py` | `LabelFreeDiscoveryPipeline.place_held` |

Checked against commit `11a16f9`.
