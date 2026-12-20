---
system: "Object sightings and depth frames relative to the robot, with the robot's odometry pose, and slam's key scans go in; the same sightings and frames placed in the map frame come out"
touches:
  - dome_semantic/discovery/placement.py
  - dome_semantic/discovery/objects.py
  - dome_semantic/discovery/see_through.py
checked: "c14fc57"
---

# Placing sightings on the map

## Abstract

An object detected by the depth camera is located relative to the robot.
Its position on the map therefore depends on the robot's pose in the map
frame at the time of the image. The SLAM system determines that pose only
at its key scans. A key scan is a lidar scan that the SLAM system retains
as a node of its pose graph, one per 0.3 m of travel. For each key scan it
records both the robot's odometry pose and its estimated pose in the map.
Between key scans, the published pose carries the most recent key scan's
correction while odometry accumulates drift.

**Approach.** At each key scan, the correction from odometry to the map
follows exactly from the scan's two poses. Between two consecutive key
scans, the correction is interpolated linearly in time. Each input is
buffered until a key scan at or after its timestamp arrives, and is then
placed through the interpolated correction. Placement is therefore delayed
by one key-scan interval, about 4 s on the `sun01` recording. Frame
conventions follow REP 105 [1]; key-scan poses are those of
slam_toolbox [2].

**Inputs and outputs.** Two kinds of input are placed, each with its
timestamp and the robot's odometry pose at that time:

- **object sightings:** the centre, size and height of a candidate object
  relative to the robot, produced from one depth image by the geometric
  proposer, the preceding stage of the discovery chain;
- **depth frames:** whole depth images, kept for a later visibility check.

The key scans arrive alongside them. The outputs are the sightings'
centres in the map frame, with the robot's position at each, which the
association stage consumes; and the camera's pose in the map frame for
each depth frame, which the see-through check consumes.

## The chain

```mermaid
flowchart LR
    K[key scans] --> T[1 · correction track]
    S[held sightings] --> P[2 · hold and place]
    V[held depth frames] --> P
    T --> P
    P --> PS[placed sightings]
    P --> PV[placed depth frames]
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| 1. Correction track | key scans, one at a time | the correction as a function of time, up to the latest key scan | scans arrive in time order, each stamped with the scan's own time; a scan's poses do not change after it arrives; the map and odometry frames coincide when the run starts |
| 2. Hold and place | held sightings and held depth frames, in any order; the correction track | placed sightings and placed depth frames; the inputs not yet placeable | each input's odometry pose is the robot's at the input's own timestamp; a key scan later than the input will eventually arrive |

The second assumption of stage 2 is the one that breaks in practice: a
robot that does not drive produces no key scans (stage 2, *What it gets
wrong*).

## Stage 1: the correction track

### The idea

Odometry gives the robot's pose in the *odometry frame*: smooth and
continuous, but drifting with distance driven. SLAM gives the robot's
pose in the *map frame*, but only at key scans. The *correction* is the
rigid transform that takes the odometry frame to the map frame:
`map_pose = correction · odom_pose`. At a key scan both poses are known,
so the correction is exact there. Between key scans it is unknown and is
interpolated.

### The data structures

All poses lie on the floor plane: a position in metres and a heading in
radians, or the equivalent 3×3 (here 4×4) homogeneous matrix.

**`KeyScan`**, one per key scan, as SLAM reports it:

| Field | Holds | Unit |
|---|---|---|
| `stamp_s` | the scan's own timestamp | s since 1970 |
| `odom_pose` | the robot's pose in the odometry frame at `stamp_s` | (m, m, rad) |
| `map_pose` | SLAM's pose of the robot in the map frame for that scan | (m, m, rad) |

**`CorrectionTrack`**, the correction over time: two parallel lists,
`stamps_s` and `corrections`, one entry per key scan, each correction
stored as (x m, y m, yaw rad). The first entry is the start of the run
with correction (0, 0, 0). `last_stamp_s` is the latest key scan's time:
the track is defined from the start of the run up to that time, and
nothing is placed beyond it.

### The algorithms

```python
def add(track, scan):
    """
    Add one key scan's correction to the end of the track.

    Inputs:
        track    the CorrectionTrack so far
        scan     the next KeyScan
    Outputs:
        none     track gains one entry
    Raises if scan is not later than the track's last entry.
    """
    require(scan.stamp_s > track.last_stamp_s)
    # map_pose = correction · odom_pose, solved for the correction.
    C = matrix(scan.map_pose) @ inverse(matrix(scan.odom_pose))
    x, y, yaw = translation(C), heading(C)
    yaw = track.last_yaw + wrap_to_pi(yaw - track.last_yaw)
    track.append(scan.stamp_s, (x, y, yaw))

def at(track, t):
    """
    The correction at time t, interpolated between key scans.

    Inputs:
        track    the CorrectionTrack
        t        a time from the start of the run to track.last_stamp_s, s
    Outputs:
        C        the correction at t: a 4×4 rigid transform from the
                 odometry frame to the map frame
    """
    x, y, yaw = (linear_interp(t, track.stamps_s, column)
                 for column in track.corrections)
    return matrix(x, y, yaw)
```

The heading is unwrapped against the previous entry so that
interpolation between, say, +179° and −179° crosses 180° rather than
sweeping through 0°. The three components are interpolated separately.
For corrections of a few centimetres and a few degrees, this is
indistinguishable from interpolating along the rigid motion itself
(inferred, not measured).

### What it depends on

No threshold of its own. The spacing of its samples is SLAM's: a key scan
after 0.3 m of travel, and none for turning in place, since the heading
threshold is 0 (read from dome_nav's SLAM configuration). On `sun01`, 46
key scans came one every 3.8 s, or 0.27 m of travel, on average
(measured, results file).

### What it gets wrong on its own

- **Drift is spread over time, not over distance.** Odometry drifts as the
  robot moves, but the correction is interpolated linearly in time. When
  the robot stands still for part of an interval and then drives, the
  correction is applied too early in the standing part and too late in the
  driving part. The size of this error has not been measured.
- **A loop closure is ignored.** When SLAM recognises a revisited place,
  it moves past key scans. The track keeps the poses as they first
  arrived, so sightings already placed stay where they were put. On
  `sun01`, eleven snapshots of the pose graph 30 s apart agreed with the
  final one to the millimetre: no closure occurred (measured, results
  file). None of the three recordings contains one.
- **A late or reordered key scan is refused**, not merged: `add` raises if
  a scan is not later than the last one.

## Stage 2: hold and place

### The idea

An input cannot be placed until the correction at its timestamp is known,
and that requires a key scan at or after the timestamp. Each input is
therefore held, relative to the robot and with the robot's odometry pose at that
moment, until such a key scan arrives. Then the robot's pose in the map is
the interpolated correction times the odometry pose, and the input follows
from it.

### The data structures

A **held sighting** (`HeldSighting`) is one candidate object waiting to be
placed:

| Field | Holds | Unit |
|---|---|---|
| `stamp_s` | the depth image's timestamp | s since 1970 |
| `base_in_odom` | the robot's pose in the odometry frame at `stamp_s` | 4×4 |
| `in_base_xy_m` | the candidate's centre on the floor, relative to the robot: ahead, left | (m, m) |
| `size_m`, `height_m` | the candidate's largest dimension and its height; passed through unchanged | m |

A **held depth frame** (`HeldView`) is one depth image waiting to be
placed: `stamp_s` and `base_in_odom` as above, the image itself
(`depth_mm`, rows × columns of unsigned 16-bit distances along the lens
axis in millimetres, 0 where the camera has no reading), and the
`intrinsics` of that image (focal lengths and principal point, pixels).

The outputs:

| Output | Fields | Consumed by |
|---|---|---|
| **placed sighting** (`Sighting`) | `stamp_s`; `map_xy_m`, the candidate's centre in the map frame; `robot_xy_m`, the robot's position in the map frame at `stamp_s`; `size_m`; `height_m` | association, which joins sightings into objects and uses `robot_xy_m` to count distinct viewpoints |
| **placed depth frame** (`DepthView`) | `depth_mm`; `intrinsics`; `camera_in_map`, the camera's pose in the map frame, and its inverse `map_in_camera` | the see-through check, which projects each object's place into the image |

The order of events, for one sighting (a schematic, not data from a run):

```mermaid
sequenceDiagram
    participant P as proposer
    participant H as hold and place
    participant S as SLAM
    S->>H: key scan k (time t_k)
    P->>H: sighting at time t, t_k < t
    Note over H: held: t > last key scan
    S->>H: key scan k+1 (time t_k+1 ≥ t)
    Note over H: correction at t interpolated<br/>between t_k and t_k+1
    H->>H: placed sighting
```

### The algorithms

```python
def split_ready(held, track):
    """
    Separate the held inputs a key scan now follows from the rest.

    Inputs:
        held     held sightings or held depth frames, in any order
        track    the CorrectionTrack
    Outputs:
        ready    those at or before the track's last key scan
        waiting  the rest, still held
    """
    ready   = [h for h in held if h.stamp_s <= track.last_stamp_s]
    waiting = [h for h in held if h.stamp_s >  track.last_stamp_s]
    return ready, waiting

def place_sighting(h, track):
    """
    Place one held sighting in the map frame.

    Inputs:
        h        a ready held sighting
        track    the CorrectionTrack
    Outputs:
        sighting the placed Sighting
    """
    base_in_map = at(track, h.stamp_s) @ h.base_in_odom
    centre = base_in_map @ (h.in_base_xy_m.x, h.in_base_xy_m.y, 0, 1)
    return Sighting(h.stamp_s, centre.xy, translation(base_in_map).xy,
                    h.size_m, h.height_m)

def place_frame(h, track, camera_in_base):
    """
    Place one held depth frame: the camera's pose in the map frame.

    Inputs:
        h               a ready held depth frame
        track           the CorrectionTrack
        camera_in_base  the camera's fixed 4×4 pose on the robot,
                        including its height and pitch
    Outputs:
        view            the placed DepthView
    """
    camera_in_map = at(track, h.stamp_s) @ h.base_in_odom @ camera_in_base
    return DepthView(h.depth_mm, h.intrinsics,
                     camera_in_map, inverse(camera_in_map))
```

After each key scan the caller adds it to the track, splits the held
inputs, places the ready ones, and keeps the rest.

### What it depends on

One rule, not a threshold: an input is ready when its timestamp is no
later than the latest key scan. Its delay is one key-scan interval, about
3.8 s on average on `sun01` (measured, results file).

### What it gets wrong on its own

- **A robot that does not drive places nothing.** No key scan is added
  while the robot stands or turns in place, so its inputs wait until it
  has driven 0.3 m. The gaps are long on every recording (measured,
  results file):

  | Recording | Longest gap between key scans | Time after the last key scan | Movement after it |
  |---|---|---|---|
  | `disc1` | 33 s | 60 s | 0.04 m, 6° |
  | `disc3` | 82 s | 111 s | 0.26 m, 4° |
  | `sun01` | 26 s | 44 s | 0.01 m |

  At the end of a run, whatever came after the last key scan is never
  placed: on `disc3`, 1,507 of 4,288 candidates. Holding the last
  correction would be nearly exact here, since the correction only
  absorbs drift and a robot that has not moved has not drifted; the
  offline prototype does this, the stage does not.
- **Held depth frames are large.** Each 640 × 360 image is about 0.46 MB.
  At two frames a second, the 111 s wait on `disc3` would hold about
  220 frames, or about 100 MB (computed from the image size, not
  measured).
- **The odometry pose is taken as given.** If the caller attaches the
  odometry at the wrong moment, the placement error is the robot's
  motion over that offset; the stage cannot detect it.

## Results

| Check | Recording | Outcome | Source |
|---|---|---|---|
| The stage against the offline prototype, same inputs | `disc3` | 2,781 sightings placed, identical to the prototype (largest difference 0 m); 1,507 held back after the last key scan | port check, re-run |
| Inputs left held at the end, the chain run in time order | `sun01` | 162 sightings and 87 depth frames | live replay, re-run |
| Key-scan poses as SLAM reports them during the run against the saved pose graph | `sun01` | all 46 key scans equal in stamp, position and heading | results file |

The prototype comparison checks the arithmetic, not the accuracy: neither
version has been compared with the true positions of the objects through
placement alone.

## References

[1] W. Meeussen, *REP 105: Coordinate Frames for Mobile Platforms*, ROS
Enhancement Proposals, 2010.

[2] S. Macenski and I. Jambrecic, "SLAM Toolbox: SLAM for the dynamic
world," *Journal of Open Source Software* 6(61), 2783, 2021.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| 1. Correction track | `dome_semantic/discovery/placement.py` | `KeyScan`, `CorrectionTrack.add`, `CorrectionTrack.at`, `planar_matrix` |
| 2. Hold and place | `dome_semantic/discovery/placement.py` | `HeldSighting`, `HeldView`, `split_ready`, `place_ready`, `place_ready_views` |
| Output types | `dome_semantic/discovery/objects.py`, `dome_semantic/discovery/see_through.py` | `Sighting`, `DepthView` |
