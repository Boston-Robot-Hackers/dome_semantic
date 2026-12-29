---
system: "Candidates and Depth Images relative to the robot, with the robot's odometry pose, and the SLAM system's Key Scans go in; Sightings and Depth Frames placed in the map frame come out"
version: 7
last_update: 2026-12-25
---

# Placing Sightings on the Map

*Version 7. Last updated 2026-12-25.*

## Abstract

A *Candidate* is a compact shape standing on the floor in one *Depth
Image*, found from the image's geometry alone by the Proposer, the stage
of *Proposing Candidates from a Depth Image*. It is located relative to
the robot. Its position on the map therefore depends on the robot's pose
in the map frame at the time of the image. The SLAM system determines that
pose only at its Key Scans. A *Key Scan* is a lidar scan that the SLAM
system retains as a node of its pose graph, one per 0.3 m of travel. For
each Key Scan it records both the robot's odometry pose and its estimated
pose in the map. Between Key Scans, the published pose carries the most
recent Key Scan's Correction while odometry accumulates drift.

**Approach.** At each Key Scan, the *Correction* from odometry to the map
follows exactly from the scan's two poses. Between two consecutive Key
Scans, the Correction is interpolated linearly in time. Each input is held
until a Key Scan at or after its timestamp arrives, and is then placed
through the interpolated Correction. Placement is therefore delayed by one
Key Scan interval, about 4 s on the `sun01` recording. When the robot
stands still and no Key Scan comes for 10 s, the last Correction is kept.

**Inputs and outputs.** Two kinds of input are placed, each with its
timestamp and the robot's odometry pose at that time: Candidates, from the
Proposer, and whole Depth Images, kept for a later visibility check. The
Key Scans arrive alongside them, from the SLAM system. The outputs are
*Sightings*, Candidates with their centers in the map frame, which the
Association and Promotion stage of *From Sightings to a Catalog* groups
into Objects; and *Depth Frames*, Depth Images with the camera's pose in
the map frame, which the Hit and Miss Votes stage of *Checking Objects
against the Map and the Camera* uses to test whether the camera sees each
Object where it should.

This Mechanism is one of five in the label-free discovery chain. *The
Label-Free Discovery Chain*, the overview, shows how they connect.

## The stages

```mermaid
flowchart LR
    K[Key Scans] --> T[1 · Correction Track]
    S[Held Sightings] --> P[2 · Hold and Place]
    V[Held Depth Frames] --> P
    T --> P
    P --> PS[Sightings]
    P --> PV[Depth Frames]
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| 1. Correction Track | Key Scans, one at a time | the Correction as a function of time, up to the latest Key Scan | Key Scans arrive in time order, each stamped with the scan's own time; a Key Scan's poses do not change after it arrives |
| 2. Hold and Place | Held Sightings and Held Depth Frames, in any order; the Correction Track | Sightings and Depth Frames; the inputs not yet placeable | each input's odometry pose is the robot's at the input's own timestamp; a Key Scan later than the input arrives, or the robot is standing still |

The second assumption of stage 2 is the one that breaks in practice: a
robot that does not drive produces no Key Scans (stage 2, *What it gets
wrong*).

## Stage 1: the Correction Track

### The idea

Odometry gives the robot's pose in the *odometry frame*: smooth and
continuous, but drifting with distance driven. SLAM gives the robot's
pose in the *map frame*, but only at Key Scans. The *Correction* is the
rigid transform that takes the odometry frame to the map frame:
`map_pose = correction · odom_pose`. At a Key Scan both poses are known,
so the Correction is exact there. Between Key Scans it is unknown and is
interpolated. Frame conventions follow REP 105 [1]; Key Scan poses are
those of slam_toolbox [2].

### The data structures

All poses lie on the floor plane: a position in meters and a heading in
radians, or the equivalent 4×4 homogeneous matrix.

**Data structure: Key Scan**

A Key Scan (`KeyScan`) is the input, as the SLAM system reports it:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s since 1970 | the scan's own timestamp |
| `odom_pose` | triple (x, y, yaw), m, m, rad | the robot's pose in the odometry frame at `stamp_s` |
| `map_pose` | triple (x, y, yaw), m, m, rad | the SLAM system's pose of the robot in the map frame for that scan |

**Data structure: Correction Track**

The Correction Track (`CorrectionTrack`) is the output: the Correction
over time.

| Field | Kind | Holds |
|---|---|---|
| `stamps_s` | list of scalars, s since 1970 | one time per entry. The first is the start of the run, 1 ms before the first Key Scan |
| `corrections` | list of triples (x, y, yaw), parallel to `stamps_s`, m, m, rad | the Correction at each time. The first is (0, 0, 0) |
| `last_stamp_s` | scalar, s since 1970 | the last entry of `stamps_s`. The Correction Track is defined from the start of the run up to this time, and nothing is placed beyond it |

### The algorithms

**Algorithm 1. ADD.** Add one Key Scan's Correction to the end of the Correction
Track (`placement.py:92`).

- **In:** *scan*, the next Key Scan
- **Out:** none; *stamps_s* and *corrections* gain one entry. Refused, as
  an error, when *scan.stamp_s* ≤ *last_stamp_s*

1. *correction* ← the 4×4 matrix of *scan.map_pose* · the inverse of the
   4×4 matrix of *scan.odom_pose*
2. *yaw_rad* ← the heading of *correction*
3. *last_yaw_rad* ← the heading of the last entry of *corrections*
4. *yaw_rad* ← *last_yaw_rad* + (*yaw_rad* − *last_yaw_rad*, wrapped into
   −π to π)
5. append *scan.stamp_s* to *stamps_s*
6. append the *x* and *y* of *correction*, and *yaw_rad*, to *corrections*

**Algorithm 2. HOLD.** Keep the last Correction until a given time, with no Key Scan
(`placement.py:109`).

- **In:** *stamp_s*, a time later than *last_stamp_s*, s
- **Out:** none; the track gains one entry, equal to its last Correction

1. append *stamp_s* to *stamps_s*
2. append the last entry of *corrections* to *corrections*

**Algorithm 3. AT.** The Correction at a given time, interpolated between entries
(`placement.py:122`).

- **In:** *stamp_s*, a time from the start of the run to *last_stamp_s*, s
- **Out:** the Correction at *stamp_s*: a 4×4 rigid transform from the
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

None of its own. The spacing of its entries is the SLAM system's: a Key
Scan after 0.3 m of travel, and none for turning in place, since the
heading threshold is 0 (read from the SLAM configuration). On `sun01`, 46
Key Scans came one every 3.8 s, or 0.27 m of travel, on average (measured,
results file).

### What it gets wrong on its own

- **Drift is spread over time, not over distance.** Odometry drifts as the
  robot moves, but the Correction is interpolated linearly in time. When
  the robot stands still for part of an interval and then drives, the
  Correction is applied too early in the standing part and too late in the
  driving part. The size of this error has not been measured.
- **A loop closure is ignored.** When the SLAM system recognizes a
  revisited place, it moves past Key Scans. The Correction Track keeps the
  poses as they first arrived, so Sightings already placed stay where they
  were put. On `sun01`, eleven snapshots of the pose graph 30 s apart
  agreed with the final one to the millimeter: no closure occurred
  (measured, results file). None of the three recordings contains one.
- **A late or reordered Key Scan is refused**, not merged: ADD raises an
  error if a Key Scan is not later than the last entry. That includes a
  Key Scan whose time falls inside a stretch already covered by HOLD (read
  from the code).

## Stage 2: Hold and Place

### The idea

An input cannot be placed until the Correction at its timestamp is known,
and that requires a Key Scan at or after the timestamp. Each input is
therefore held, relative to the robot and with the robot's odometry pose
at that moment, until such a Key Scan arrives. Then the robot's pose in
the map is the interpolated Correction times the odometry pose, and the
input follows from it.

A robot that stands still gets no Key Scan. After 10 s without one, the
last Correction is kept up to the newest held input, and everything held
is placed.

### The data structures

**Data structure: Depth Image**

A Depth Image is the second input: one image from the depth camera: a distance at every
pixel, `depth_mm`, with the lens parameters `intrinsics` (`Intrinsics`).
The code has no class for it; the two values travel together.

**Data structure: Color Picture**

A Color Picture (`ColourFrame`) is the picture the color camera takes at
the same moment as a Depth Image, used by *Naming Objects*, the Mechanism
that cuts each Candidate out of it and asks a vision-language model what
the Object is.

**Data structure: Candidate**

A Candidate (`Candidate`) is the input: one compact shape standing on the floor in
one Depth Image, found by the Proposer and located relative to the robot.

**Data structure: Crop**

A Crop (`ObjectCrop`) is a Candidate's picture, a Candidate cut out of the Color Picture taken
with its Depth Image, made by Naming Objects; this stage only
carries it along.

**Data structure: Object**

An Object (`TrackedObject`) is a group of Sightings taken to be one
physical object, made by Association and Promotion.

**Data structure: Held Sighting**

A Held Sighting (`HeldSighting`) is one Candidate waiting to be
placed:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s since 1970 | the Depth Image's timestamp |
| `base_in_odom` | array (4, 4), m and rotation | the robot's pose in the odometry frame at `stamp_s` |
| `in_base_xy_m` | pair (x, y), m | the Candidate's center on the floor, relative to the robot: ahead, left |
| `size_m` | scalar, m | the Candidate's largest dimension; passed through unchanged |
| `height_m` | scalar, m | the Candidate's height; passed through unchanged |
| `crop` | a Crop | the Candidate cut out of the Color Picture, for Naming Objects; missing when naming is off or the picture does not show it whole; passed through unchanged |

**Data structure: Held Depth Frame**

A Held Depth Frame (`HeldView`) is one Depth Image waiting to be
placed:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s since 1970 | the Depth Image's timestamp |
| `base_in_odom` | array (4, 4), m and rotation | the robot's pose in the odometry frame at `stamp_s` |
| `depth_mm` | array (rows, cols) of unsigned 16-bit integers, mm | the Depth Image: distance along the lens axis at each pixel, 0 where the camera has no reading |
| `intrinsics` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px`, pixels | focal lengths and principal point of that image |

**Data structure: Sighting**

A Sighting (`Sighting`) is the first output, consumed by Association
and Promotion, which joins Sightings into Objects and uses `robot_xy_m` to
count Viewpoints:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s since 1970 | the Depth Image's timestamp |
| `map_xy_m` | pair (x, y), m | the Candidate's center in the map frame |
| `robot_xy_m` | pair (x, y), m | the robot's position in the map frame at `stamp_s` |
| `size_m`, `height_m`, `crop` | two scalars, m; a Crop | as in the Held Sighting |

**Data structure: Depth Frame**

A Depth Frame (`DepthView`) is the second output, consumed by Hit and
Miss Votes, which projects each Object's place into the image:

| Field | Kind | Holds |
|---|---|---|
| `depth_mm`, `intrinsics` | as in the Held Depth Frame | unchanged |
| `camera_in_map` | array (4, 4), m and rotation | the camera's pose in the map frame |
| `map_in_camera` | array (4, 4), m and rotation | its inverse |

The order of events, for one Sighting (a schematic, not data from a run):

```mermaid
sequenceDiagram
    participant P as Proposer
    participant H as Hold and Place
    participant S as SLAM system
    S->>H: Key Scan k (time t_k)
    P->>H: Candidate at time t, t_k < t
    Note over H: Held Sighting: t > last Key Scan
    S->>H: Key Scan k+1 (time t_k+1 ≥ t)
    Note over H: Correction at t interpolated<br/>between t_k and t_k+1
    H->>H: Sighting
```

### The algorithms

**Algorithm 4. SPLIT-READY.** Separate the held inputs the Correction Track now covers
from the rest (`placement.py:131`).

- **In:** *held*, Held Sightings or Held Depth Frames, in any order
- **In:** *track*, the Correction Track
- **Out:** *ready*, those at or before *track.last_stamp_s*; *waiting*,
  the rest, still held

1. *ready* ← the entries of *held* with *stamp_s* ≤ *track.last_stamp_s*
2. *waiting* ← the entries of *held* with *stamp_s* > *track.last_stamp_s*

**Algorithm 5. PLACE-READY.** Place the Held Sightings the Correction Track now covers
(`placement.py:138`).

- **In:** *held*, the Held Sightings; *track*, the Correction Track
- **Out:** *placed*, a list of Sighting; *waiting*, the Held Sightings
  still held

1. *ready*, *waiting* ← SPLIT-READY(*held*, *track*)
2. **for each** *item* in *ready* **do**
   1. *base_in_map* ← AT(*item.stamp_s*) · *item.base_in_odom*, the
      robot's pose in the map frame
   2. *centre* ← *base_in_map* · the point *item.in_base_xy_m* on the
      floor
   3. append to *placed* a Sighting with
      - *stamp_s* ← *item.stamp_s*
      - *map_xy_m* ← the *x* and *y* of *centre*
      - *robot_xy_m* ← the position of *base_in_map*
      - *size_m*, *height_m*, *crop* ← those of *item*

**Algorithm 6. PLACE-READY-VIEWS.** Place the Held Depth Frames the Correction Track
now covers (`placement.py:164`).

- **In:** *held*, the Held Depth Frames; *track*, the Correction Track
- **In:** *camera_in_base*, the camera's fixed 4×4 pose on the robot,
  including its height and pitch
- **Out:** *placed*, a list of Depth Frame; *waiting*, the Held Depth
  Frames still held

1. *ready*, *waiting* ← SPLIT-READY(*held*, *track*)
2. **for each** *item* in *ready* **do**
   1. *camera_in_map* ← AT(*item.stamp_s*) · *item.base_in_odom* ·
      *camera_in_base*
   2. append to *placed* a Depth Frame with *item.depth_mm*,
      *item.intrinsics*, *camera_in_map* and its inverse

**Algorithm 7. PLACE-IF-IDLE.** Keep the last Correction when no Key Scan has come for
10 s, and place what is held (`label_free_discovery_pipeline.py:118`).

- **In:** *now_s*, the timestamp of the newest Depth Image, s
- **In:** the Held Sightings and Held Depth Frames, and the Correction
  Track
- **Out:** whether anything was placed

1. *newest_s* ← the latest *stamp_s* among everything held; none when
   nothing is held
2. *is_idle* ← *now_s* − *last_stamp_s* ≥ 10 s
3. **if** *newest_s* is none, or not *is_idle*, or *newest_s* ≤
   *last_stamp_s* **then return** false
4. HOLD(*newest_s*)
5. place everything held, as after a Key Scan
6. **return** true

After each Key Scan, the Key Scan is added to the Correction Track and the
held inputs it now covers are placed, as one batch; the rest stay held.
After each Depth Image, PLACE-IF-IDLE runs. The run starts at the first
Key Scan: Depth Images that arrive before it are not held at all (read
from the code).

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| An input is ready when its `stamp_s` is no later than `last_stamp_s` (a rule, not a number) | | its delay is one Key Scan interval, about 3.8 s on average on `sun01` (measured, results file) |
| `idle_s`, the wait without a Key Scan before the last Correction is kept | 10 s | a guess; not tuned |

### What it gets wrong on its own

- **A robot that does not drive waits 10 s.** No Key Scan is added while
  the robot stands or turns in place. The gaps are long on every recording
  (measured, results file):

  | Recording | Longest gap between Key Scans | Time after the last Key Scan | Movement after it |
  |---|---|---|---|
  | `disc1` | 33 s | 60 s | 0.04 m, 6° |
  | `disc3` | 82 s | 111 s | 0.26 m, 4° |
  | `sun01` | 26 s | 44 s | 0.01 m |

  Without the 10 s rule, whatever comes after the last Key Scan is never
  placed: on `disc3`, 1,507 of 4,288 Candidates, and three of the six
  objects laid out for the recording were never promoted. With it, all six
  are promoted (results file).
- **A robot that turns in place, or creeps, is placed with an old
  Correction.** PLACE-IF-IDLE tests only for the absence of a Key Scan,
  not for the absence of motion. On `disc3` the robot moved 0.26 m in its
  last 111 s without a Key Scan; odometry drift over that motion is not
  corrected (read from the code; the size of the error is not measured).
- **Held Depth Frames are large.** Each 640 × 360 image is about 0.46 MB.
  With the 10 s rule, at two frames a second, at most about 20 are held
  while standing, or about 9 MB (computed from the image size, not
  measured).
- **The odometry pose is taken as given.** If the caller attaches the
  odometry at the wrong moment, the placement error is the robot's
  motion over that offset; the stage cannot detect it.

## References

[1] W. Meeussen, *REP 105: Coordinate Frames for Mobile Platforms*, ROS
Enhancement Proposals, 2010.

[2] S. Macenski and I. Jambrecic, "SLAM Toolbox: SLAM for the dynamic
world," *Journal of Open Source Software* 6(61), 2783, 2021.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| 1. Correction Track | `dome_semantic/discovery/placement.py` | `KeyScan`, `CorrectionTrack`, `CorrectionTrack.add`, `CorrectionTrack.hold`, `CorrectionTrack.at`, `planar_matrix` |
| 2. Hold and Place | `dome_semantic/discovery/placement.py` | `HeldSighting`, `HeldView`, `split_ready`, `place_ready`, `place_ready_views` |
| 2. Hold and Place, the standing-still rule | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `LabelFreeDiscoveryPipeline.add_key_scan`, `LabelFreeDiscoveryPipeline.place_if_idle`, `LabelFreeDiscoveryPipeline.place_held` |
| 2. Hold and Place, the start of the run | `dome_semantic/discovery_node.py` | `start_chain`, `take_key_scan`, `take_depth` |

Checked against commit `47857d4`.
