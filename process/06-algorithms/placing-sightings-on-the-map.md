---
system: "Candidates and Depth Images relative to the robot, with the robot's odometry pose, and the SLAM system's Key Scans go in; Sightings and Depth Frames placed in the map frame come out"
touches:
  - dome_semantic/discovery/placement.py
  - dome_semantic/discovery/live_chain.py
checked: "0ad70bb"
---

# Placing Sightings on the Map

## Abstract

A *Candidate*, something the Proposer found standing on the floor in one
*Depth Image*, is located relative to the robot. Its position on the map
therefore depends on the robot's pose in the map frame at the time of the
image. The SLAM system determines that pose only at its Key Scans. A *Key
Scan* is a lidar scan that the SLAM system retains as a node of its pose
graph, one per 0.3 m of travel. For each Key Scan it records both the
robot's odometry pose and its estimated pose in the map. Between Key
Scans, the published pose carries the most recent Key Scan's Correction
while odometry accumulates drift.

**Approach.** At each Key Scan, the *Correction* from odometry to the map
follows exactly from the scan's two poses. Between two consecutive Key
Scans, the Correction is interpolated linearly in time. Each input is held
until a Key Scan at or after its timestamp arrives, and is then placed
through the interpolated Correction. Placement is therefore delayed by one
Key Scan interval, about 4 s on the `sun01` recording. When the robot
stands still and no Key Scan comes for 10 s, the last Correction is kept.
Frame conventions follow REP 105 [1]; Key Scan poses are those of
slam_toolbox [2].

**Inputs and outputs.** Two kinds of input are placed, each with its
timestamp and the robot's odometry pose at that time: Candidates, from the
Proposer, and whole Depth Images, kept for a later visibility check. The
Key Scans arrive alongside them, from the SLAM system. The outputs are
*Sightings*, Candidates with their centers in the map frame, which the
Association and Promotion stage consumes; and *Depth Frames*, Depth Images
with the camera's pose in the map frame, which the Hit and Miss Votes
stage consumes.

## The chain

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
| 1. Correction Track | Key Scans, one at a time | the Correction as a function of time, up to the latest Key Scan | Key Scans arrive in time order, each stamped with the scan's own time; a Key Scan's poses do not change after it arrives; the map and odometry frames coincide when the run starts |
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
interpolated.

### The data structures

All poses lie on the floor plane: a position in meters and a heading in
radians, or the equivalent 4×4 homogeneous matrix.

A **Key Scan** (`KeyScan`) is the input, as the SLAM system reports it:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `stamp_s` | scalar | s since 1970 | the scan's own timestamp |
| `odom_pose` | triple (x, y, yaw) | m, m, rad | the robot's pose in the odometry frame at `stamp_s` |
| `map_pose` | triple (x, y, yaw) | m, m, rad | the SLAM system's pose of the robot in the map frame for that scan |

The **Correction Track** (`CorrectionTrack`) is the output: the Correction
over time.

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `stamps_s` | list of scalars | s since 1970 | one time per entry. The first is the start of the run |
| `corrections` | list of triples (x, y, yaw), parallel to `stamps_s` | m, m, rad | the Correction at each time. The first is (0, 0, 0) |
| `last_stamp_s` | scalar | s since 1970 | the last entry of `stamps_s`. The Correction Track is defined from the start of the run up to this time, and nothing is placed beyond it |

### The algorithms

```python
def add(track, scan):
    """
    Add one Key Scan's Correction to the end of the Correction Track.

    Inputs:
        track    the Correction Track so far
        scan     the next Key Scan
    Outputs:
        none     track gains one entry
    Raises if scan is not later than the track's last entry.
    """
    require(scan.stamp_s > track.last_stamp_s)
    # map_pose = correction · odom_pose, solved for the correction.
    C = matrix(scan.map_pose) @ inverse(matrix(scan.odom_pose))
    x, y, yaw = translation(C), heading(C)
    last_yaw = track.corrections[-1].yaw
    yaw = last_yaw + wrap_to_pi(yaw - last_yaw)
    track.stamps_s.append(scan.stamp_s)
    track.corrections.append((x, y, yaw))

def hold(track, t):
    """
    Keep the last Correction until time t, with no Key Scan.

    Inputs:
        track    the Correction Track so far
        t        a time later than track.last_stamp_s, s
    Outputs:
        none     track gains one entry, equal to its last Correction
    """
    require(t > track.last_stamp_s)
    track.stamps_s.append(t)
    track.corrections.append(track.corrections[-1])

def at(track, t):
    """
    The Correction at time t, interpolated between entries.

    Inputs:
        track    the Correction Track
        t        a time from the start of the run to track.last_stamp_s, s
    Outputs:
        C        the Correction at t: a 4×4 rigid transform from the
                 odometry frame to the map frame
    """
    x, y, yaw = (linear_interp(t, track.stamps_s, column)
                 for column in columns(track.corrections))
    return matrix(x, y, yaw)
```

The heading is unwrapped against the previous entry so that interpolation
between, say, +179° and −179° crosses 180° (a turn of 2°) rather than
sweeping 358° through 0°. The three components are interpolated
separately. For Corrections of a few centimeters and a few degrees, this
is indistinguishable from interpolating along the rigid motion itself
(inferred, not measured).

`hold` exists for a robot that stands still. The Correction only absorbs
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
- **A late or reordered Key Scan is refused**, not merged: `add` raises if
  a Key Scan is not later than the last entry. That includes a Key Scan
  whose time falls inside a stretch already covered by `hold` (read from
  the code).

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

A **Held Sighting** (`HeldSighting`) is one Candidate waiting to be
placed:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `stamp_s` | scalar | s since 1970 | the Depth Image's timestamp |
| `base_in_odom` | array (4, 4) | m and rotation | the robot's pose in the odometry frame at `stamp_s` |
| `in_base_xy_m` | pair (x, y) | m | the Candidate's center on the floor, relative to the robot: ahead, left |
| `size_m` | scalar | m | the Candidate's largest dimension; passed through unchanged |
| `height_m` | scalar | m | the Candidate's height; passed through unchanged |

A **Held Depth Frame** (`HeldView`) is one Depth Image waiting to be
placed:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `stamp_s` | scalar | s since 1970 | the Depth Image's timestamp |
| `base_in_odom` | array (4, 4) | m and rotation | the robot's pose in the odometry frame at `stamp_s` |
| `depth_mm` | array (rows, cols) of unsigned 16-bit integers | mm | the Depth Image: distance along the lens axis at each pixel, 0 where the camera has no reading |
| `intrinsics` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px` | pixels | focal lengths and principal point of that image |

A **Sighting** (`Sighting`) is the first output, consumed by Association
and Promotion, which joins Sightings into Objects and uses `robot_xy_m` to
count Viewpoints:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `stamp_s` | scalar | s since 1970 | the Depth Image's timestamp |
| `map_xy_m` | pair (x, y) | m | the Candidate's center in the map frame |
| `robot_xy_m` | pair (x, y) | m | the robot's position in the map frame at `stamp_s` |
| `size_m`, `height_m` | two scalars | m | as in the Held Sighting |

A **Depth Frame** (`DepthView`) is the second output, consumed by Hit and
Miss Votes, which projects each Object's place into the image:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `depth_mm`, `intrinsics` | as in the Held Depth Frame | | unchanged |
| `camera_in_map` | array (4, 4) | m and rotation | the camera's pose in the map frame |
| `map_in_camera` | array (4, 4) | m and rotation | its inverse |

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

```python
def split_ready(held, track):
    """
    Separate the held inputs the Correction Track now covers from the rest.

    Inputs:
        held     Held Sightings or Held Depth Frames, in any order
        track    the Correction Track
    Outputs:
        ready    those at or before track.last_stamp_s
        waiting  the rest, still held
    """
    ready   = [h for h in held if h.stamp_s <= track.last_stamp_s]
    waiting = [h for h in held if h.stamp_s >  track.last_stamp_s]
    return ready, waiting

def place_sighting(h, track):
    """
    Place one Held Sighting in the map frame.

    Inputs:
        h        a ready Held Sighting
        track    the Correction Track
    Outputs:
        sighting the Sighting
    """
    base_in_map = at(track, h.stamp_s) @ h.base_in_odom
    center = base_in_map @ (h.in_base_xy_m.x, h.in_base_xy_m.y, 0, 1)
    return Sighting(h.stamp_s, center.xy, translation(base_in_map).xy,
                    h.size_m, h.height_m)

def place_frame(h, track, camera_in_base):
    """
    Place one Held Depth Frame: the camera's pose in the map frame.

    Inputs:
        h               a ready Held Depth Frame
        track           the Correction Track
        camera_in_base  the camera's fixed 4×4 pose on the robot,
                        including its height and pitch
    Outputs:
        view            the Depth Frame
    """
    camera_in_map = at(track, h.stamp_s) @ h.base_in_odom @ camera_in_base
    return DepthView(h.depth_mm, h.intrinsics,
                     camera_in_map, inverse(camera_in_map))

def place_if_idle(held, track, now):
    """
    Keep the last Correction when no Key Scan has come for 10 s.

    Inputs:
        held     every Held Sighting and Held Depth Frame
        track    the Correction Track
        now      the time of the newest Depth Image, s
    Outputs:
        placed   True when the Correction Track was extended; the caller
                 then splits and places as after a Key Scan
    """
    newest = max(h.stamp_s for h in held)       # nothing held: return False
    if now - track.last_stamp_s < 10 or newest <= track.last_stamp_s:
        return False
    hold(track, newest)
    return True
```

After each Key Scan the caller adds it to the Correction Track, splits the
held inputs, places the ready ones, and keeps the rest. After each Depth
Image it calls `place_if_idle`. Depth Images that arrive before the first
Key Scan are not held at all (results file).

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| An input is ready when its `stamp_s` is no later than `last_stamp_s` (a rule, not a number) | | its delay is one Key Scan interval, about 3.8 s on average on `sun01` (measured, results file) |
| `idle_s`, the wait without a Key Scan before the last Correction is kept | 10 s | from the code; not tuned, and not yet measured on a recording |

### What it gets wrong on its own

- **A robot that does not drive waits 10 s.** No Key Scan is added while
  the robot stands or turns in place. The gaps are long on every recording
  (measured, results file):

  | Recording | Longest gap between Key Scans | Time after the last Key Scan | Movement after it |
  |---|---|---|---|
  | `disc1` | 33 s | 60 s | 0.04 m, 6° |
  | `disc3` | 82 s | 111 s | 0.26 m, 4° |
  | `sun01` | 26 s | 44 s | 0.01 m |

  Before `place_if_idle` existed, whatever came after the last Key Scan
  was never placed: on `disc3`, 1,507 of 4,288 Candidates, and three sheet
  objects were never promoted (results file). The 10 s rule has not been
  rerun on these recordings.
- **A robot that turns in place, or creeps, is placed with an old
  Correction.** `place_if_idle` tests only for the absence of a Key Scan,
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

## Results

| Check | Recording | Outcome | Source |
|---|---|---|---|
| The stage against the offline prototype, same inputs | `disc3` | 2,781 Sightings placed, identical to the prototype (largest difference 0 m); 1,507 held back after the last Key Scan. Run before `place_if_idle` existed | port check, re-run |
| Inputs left held at the end, the chain run in time order | `sun01` | 162 Held Sightings and 87 Held Depth Frames. Run before `place_if_idle` existed | live replay, re-run |
| Key Scan poses as the SLAM system reports them during the run against the saved pose graph | `sun01` | all 46 Key Scans equal in stamp, position and heading | results file |

The prototype comparison checks the arithmetic, not the accuracy: neither
version has been compared with the true positions of the sheet objects
through placement alone.

## References

[1] W. Meeussen, *REP 105: Coordinate Frames for Mobile Platforms*, ROS
Enhancement Proposals, 2010.

[2] S. Macenski and I. Jambrecic, "SLAM Toolbox: SLAM for the dynamic
world," *Journal of Open Source Software* 6(61), 2783, 2021.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| 1. Correction Track | `dome_semantic/discovery/placement.py` | `KeyScan`, `CorrectionTrack.add`, `CorrectionTrack.hold`, `CorrectionTrack.at`, `planar_matrix` |
| 2. Hold and Place | `dome_semantic/discovery/placement.py` | `HeldSighting`, `HeldView`, `split_ready`, `place_ready`, `place_ready_views` |
| 2. Hold and Place, the standing-still rule | `dome_semantic/discovery/live_chain.py` | `LiveChain.place_if_idle`, `LiveChain.place_held` |
