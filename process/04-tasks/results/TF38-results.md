# TF38 results

## TF38.1 — The dry run (2026-12-18, robot standing still)

Run by the user with `dm slam MAP=f38dry`, `dm bag` and a second
`ros2 bag record`. Read back the same day.

**Bags:** `~/.dome/bags/f38dry-20261218-1006` (main) and
`~/.dome/bags/f38dry-extra`.

### What was measured

| | Value |
|---|---|
| Main bag | 95 MiB in 134 s: 43 MiB a minute, about 430 MiB for 10 minutes |
| `/oak/depth_small` | **160 x 90**, `16UC1`, millimetres, 10.0 Hz, 1174 frames, longest gap 0.20 s |
| Depth readings | 84 to 85% of pixels have a reading; median 0.76 m in this scene |
| `/oak/depth_small/camera_info` | 160 x 90, focal length 114.4 px, centre (79.9, 44.6) |
| `/oak/image/compressed` | JPEG, 512 x 512, 10.0 Hz, 1174 frames, about 28 KB each |
| Decoding | every sampled depth and RGB frame decoded (1 in 50) |
| Depth and RGB time stamps | identical, frame for frame |
| Frame of both | `camera_link` |
| Extra bag | 208 KiB in 87 s; `/oak/detections_3d` only, 874 messages, **all empty** |
| `throttled` | `0x0` before, during and after |
| Kernel log | no undervoltage lines this boot |

### What it shows

- **The depth in the bag is 160x90, not 640x360.** The camera sends
  640x360 as `/oak/depth`; `/oak/depth_small` is that reduced by
  `camera.depth_small_factor`, which is 4. `dm bag` records only the small
  one. At 114 px focal length a 5 cm object is about 3 pixels wide at 2 m
  and 11 at 0.5 m. **That may be too coarse for the geometric proposer**
  (TF38.4), whose size band starts at 5 cm.
- **The extra bag held one topic of three.** `/oak/camera_info` and
  `/telemetry/battery` are not in it. Its metadata lists only
  `/oak/detections_3d`, so the other two names did not reach the recorder.
- **The RGB crop is still not tied to the depth image.** That needs
  `/oak/camera_info`, which was not recorded.
- **No can or cup was in view,** so the empty detections say nothing about
  the detector.
- **Power held** with slam, Nav2, the camera and two recorders running,
  robot standing still. Battery telemetry was not recorded, so there are no
  watts.

### Not measured

- Load and power while driving.
- Whether `/oak/depth` (640x360) can be recorded beside the rest without
  dropping frames, and its size per minute.

## TF38.1 — The second dry run (2026-12-18, robot standing still)

Run by the user with `dm slam MAP=f38dry2` and
`prototypes/record_session.sh f38dry2`, two cans in view, one about 1.4 m
in front of the camera. One bag: `~/.dome/bags/f38dry2`.

| | Value |
|---|---|
| Bag | 123 MiB in 121 s: 61 MiB a minute, about 610 MiB for 10 minutes |
| `/oak/depth` | 640 x 360, `16UC1`, 10.0 Hz, 1208 frames, no gap over 0.10 s |
| `/oak/depth_small` | 160 x 90, 10.0 Hz, 1208 frames, no gap |
| `/oak/image/compressed` | 512 x 512, 10.0 Hz, 1205 frames, no gap; sampled frames decode |
| Depth and RGB time stamps | 1205 of 1208 depth frames have an RGB frame with the same stamp |
| `/oak/camera_info` (RGB) | 512 x 512, focal length 651.0 px, centre (257.5, 255.6) |
| `/oak/depth_small/camera_info` | 160 x 90, focal length 114.4 px, centre (79.9, 44.6) |
| `/oak/detections_3d` | 1205 messages, every one with **two** `can` detections; the last at 1.37 m |
| Power, from `/telemetry/battery` | 11.1 W mean, 13.5 W peak |
| 5 V rail | 5.18 V median, 5.14 V minimum; no undervoltage flag |
| `throttled` | `0x0` |
| Pack | 11.53 V, 80% |

- **All thirteen topics were recorded,** with no dropped camera frames.
- **RGB and depth do not cover the same view.** At 640 wide the depth's
  focal length is 458 px (114.4 x 4), about 70 degrees across; the RGB's is
  651 px over 512, about 43 degrees. So the RGB is a narrower, magnified
  centre part of what depth sees. The exact mapping, and whether depth is
  aligned to the RGB lens, is for TF38.3 to settle on a real frame.
- **`/oak/depth` has no `camera_info` of its own;** its intrinsics are the
  small image's times four.
- **Two can detections in every message, and two cans were in view** (the
  user, 2026-12-18). The detector found both in all 1205 frames.
- **Still not measured:** load and power while driving.

## TF38.2 — The recording session (2026-12-18)

Driven by the user by teleop, on battery, with `dm slam MAP=disc1` and
`prototypes/record_session.sh disc1`. Five objects; their positions are in
`TF38-ground-truth.md`.

**Bag:** `~/.dome/bags/disc1`, 284 MB in 30 chunks.
**Map:** `~/.dome/slam_maps/disc1.pgm`, `.yaml`, `.data` and `.posegraph`
(5.5 MB), saved at 10:34:30, about 20 s before the recording stopped.

**Question: is the data complete, and did the 5 V rail hold? Yes to both.**

| | Value |
|---|---|
| Length | 282 s (4.7 minutes); the plan said about 10 |
| Path, by odometry | 8.1 m, about 950 degrees of turning, moving 37% of the time |
| Speed | at most 0.16 m/s and 0.46 rad/s |
| `/oak/depth` | 640 x 360, 2813 frames, 10.0 Hz, 4 gaps of 0.2 s (one frame each) |
| `/oak/depth_small` | 160 x 90, 2816 frames, 1 gap |
| `/oak/image/compressed` | 512 x 512, 2812 frames, 1 gap; sampled frames decode |
| Depth and RGB time stamps | 2809 of 2813 depth frames have an RGB frame with the same stamp |
| `/scan`, `/odom`, `/imu/data`, `/tf`, `/tf_static`, `/map` | all present |
| `/oak/detections_3d` | 2813 messages, 1310 with detections: `can` 986, `cup` 938 |
| Power | 12.0 W mean, 15.3 W peak |
| 5 V rail | 5.17 V median, 5.10 V minimum; no undervoltage flag |
| `throttled` | `0x0` after the run |
| Pack | 11.30 V at start and end |

### What it shows

- **The robot finished on the mark.** In the `map` frame it ended 5 cm and
  6 degrees from where it started.
- **Odometry drifted and the map corrected it.** Odometry alone ends 0.40 m
  and 18 degrees off; the `map` to `odom` correction ends at 0.43 m and
  12 degrees, and its largest single step is 0.35 m. That step is the
  kind of correction that broke the old tracker (a can came back 0.36 m
  off), so the recording can test anchoring (TF38.7).
- **The detector reported `cup` 938 times, and no cup was placed.** One of
  the boxes or the ball is being called a cup. The cutover test (TF38.6)
  has to count that against the old detector.
- **Power held while driving,** with slam, Nav2, the camera and the
  recorder running.

### Not known yet

- **Whether each object was seen from two places,** before and after the
  correction. The proposer's output (TF38.4) will show it.
- **One lap or two,** and whether a second room was entered. The path is
  short, 8.1 m.
- **The objects' heights.**

## TF38.3 — The reader (2026-12-18)

`prototypes/bag_reader.py`. Run on the robot against `disc1`.

- **It gives, per frame,** the 640x360 depth image, the RGB picture of the
  same time stamp, and the robot's pose in `map` from the recorded `/tf`.
- **`camera_link` is an optical frame** (z ahead, x right, y down), with the
  4 degree pitch already in `/tf_static`. No extra rotation is needed.
- **Full-size depth intrinsics** come from the small image's `camera_info`:
  focal length 457.7 px, centre (321.0, 179.7).
- **The floor reads flat.** Out to 1 m, depth points on the floor are within
  6 mm of zero height (10th to 90th percentile). The camera's height and
  pitch need no correction.
- **The RGB picture is tied to the depth image** (settled 2026-12-18).
  Depth and colour share the `camera_link` frame: the depth points of each
  candidate, projected with the colour intrinsics (focal length 651 px,
  centre 257.5, 255.6), land on the right objects in four frames checked
  by eye, within about 20 pixels. Picture: `prototypes/out/depth_on_rgb.png`.
- **So the earlier mismatch was the pose.** Sheet positions drawn on RGB
  frames landed tens of centimetres off because the robot's pose in `map`
  was off at those moments, before the map corrected itself. That is what
  TF38.7 measures.
- **The colour picture is narrower than depth:** about 43 degrees against
  70. A candidate near the left or right edge of the depth image has no
  colour crop.

## TF38.4 — Geometric proposer (2026-12-18, first pass)

`prototypes/proposer.py`, scored by `prototypes/score_proposer.py` on every
fifth frame of `disc1` (562 frames), with poses from the recorded `/tf`.

```
python3 score_proposer.py ~/.dome/bags/disc1 sessions/disc1_truth.csv --picture out/disc1_proposer.png
```

**Question: how many of the placed objects does it find between 0.5 and
2 m, and how many false candidates per frame?**

| Object | Frames in view | Found | Share | Median error | Median size |
|---|---|---|---|---|---|
| Blue ball | 26 | 25 | 96% | 0.07 m | 0.06 m |
| Box | 77 | 52 | 68% | 0.10 m | 0.31 m |
| Diet Coke can | 128 | 71 | 55% | 0.12 m | 0.13 m |
| Middle box | 95 | 44 | 46% | 0.07 m | 0.15 m |
| Fresca can | 68 | 44 | 65% | 0.07 m | 0.31 m |

- **All five are found,** each in about half or more of the frames where
  it should be visible. Occlusion is not modelled, so some misses are
  objects hidden behind others.
- **5.1 unmatched candidates per frame,** down from 18.9 before the rule
  that a candidate must reach the floor. Most gather in a few places, so
  they are real things not on the sheet (a chair, a column base, a
  dehumidifier, a pen on the floor), not noise. How many are noise is not
  counted yet.
- **The sheet's frame is right.** Of the eight ways to read its axes, the
  one used fits the persistent compact things in the map with a mean
  distance of 0.15 m; the next best is 0.34 m.
- **Four of five sheet positions have a persistent thing of the right size
  within 0.2 m:** ball 0.06 m away, middle box 0.05, Diet Coke can 0.11,
  box 0.19.
- **The Fresca can is where the sheet says, and it merges with the wall
  behind it.** The user corrected it to (0.95, 0); the table uses that.
  The can stands about 10 cm in front of a wall end, with far clutter
  beside the wall (the user, 2026-12-18). Can-sized candidates sit 3 cm
  from the sheet position, but in most frames the can and the wall end
  come out as one candidate 0.3 to 0.4 m high.

### The depth-border filter (2026-12-18)

Stereo depth reports in-between depths along the outline of a near thing,
and from above those points bridge the gap to what is behind. Dropping
pixels whose 3x3 neighbourhood spans more than a set depth was tried, on
the same 562 frames. Each cell is *found at all / found at its own size /
frames in view*.

| Variant | Ball | Box | Diet Coke | Middle box | Fresca | Unmatched per frame |
|---|---|---|---|---|---|---|
| No filter | 25/25/26 | 52/45/77 | 71/55/128 | 44/31/95 | 44/13/68 | 5.11 |
| Step 0.10 m | 23/23/26 | 52/45/77 | 64/61/128 | 47/37/95 | 48/19/68 | 4.30 |
| **Step 0.05 m** | 23/23/26 | 52/45/77 | 64/62/128 | 48/40/95 | 49/21/68 | 3.88 |
| Step 0.03 m | 23/23/26 | 53/46/77 | 64/62/128 | 49/43/95 | 48/24/68 | 3.88 |
| 8 points a cell, no filter | 24/24/26 | 57/52/77 | 69/61/128 | 46/36/95 | 50/20/68 | 5.74 |

- **The filter helps everywhere but does not solve the Fresca can.** At its
  own size it goes from 13 to 21 of 68 frames; unmatched candidates drop
  from 5.1 to 3.9 a frame. The ball loses two frames.
- **0.05 m is now the default.** 0.03 is slightly better here but closer to
  the depth noise.
- **Why the can still merges:** the gap behind it is a few centimetres,
  one or two grid cells, which is about the depth error at 1.5 m. A
  top-down cluster cannot keep apart what the depth cannot separate.
  Appearance, or a view from the side, has to do that; so this case goes
  to association (TF38.8), where sightings from other directions see the
  can alone.

### Tuning used

Height 0.04 to 1.0 m above the floor, range 0.3 to 2.0 m, grid cell 3 cm
with at least 3 points, cluster of at least 40 points, lowest point within
0.10 m of the floor, size 0.05 to 1.5 m, not on the left, right or top edge. Since the filter:
depth step 0.05 m.

### What the pictures showed

- **Far depth is speckled.** Beyond about 1.5 m, shelves and furniture
  break into fragments. The floor rule removes most of them.
- **A pen on the floor is not proposed:** it is under the 4 cm floor band.
  This is what the deferred learned proposer is for.

### Left in TF38.4

- Count noise apart from real unlisted things.
- Look at the misses: occlusion, pose error, or the proposer.
- A test on synthetic depth (TF38.9).

## TF38.7 — Anchoring through the posegraph (2026-12-18)

`prototypes/posegraph_reader.py`, scored by `prototypes/score_objects.py`.

```
python3 score_objects.py ~/.dome/bags/disc1 ~/.dome/slam_maps/disc1.posegraph sessions/disc1_truth.csv --picture out/disc1_objects.png
```

### The trajectory source (the design note's open question)

- **The saved `.posegraph` holds the corrected path, and it can be read.**
  It is a Karto boost archive with no documented reader. Each scan slam
  kept has its odometry pose and, right after it, its corrected pose, as
  six doubles; the scan's time stamp follows about 14 000 bytes later.
  The reader finds them by value, using the bag's odometry. This also
  answers `dome_nav` TF51.2.
- **`disc1` has 25 key scans,** from 25 s to 222 s, about one per 0.3 m.
- **The recorded poses were up to 0.20 m off the corrected ones** (0.20 m
  at 25 s, 0.16 m at 222 s, 1 to 6 cm in between).
- **Between key scans the correction is interpolated.** Not checked
  against anything independent.
- **It depends on one slam_toolbox build's file layout** (Kilted). It
  raises if a scan's pose is not found exactly once.

### Question: does one can become one cluster after the loop? Yes.

Candidates from every fifth frame (2550), association gate 0.20 m.
*Objects* is the number of promoted objects within 0.25 m of the sheet
position; 1 is right.

| Object | Recorded poses: objects, sightings | Corrected path: objects, sightings |
|---|---|---|
| Diet Coke can | **3**, 82 in the largest | **1**, 171, from 5 viewpoints |
| Blue ball | 1, 12 | 1, 28 |
| Middle box | 1, 65 | 1, 63 |
| Fresca can | 2, 29 | 2, 58 |
| Box | 2, 73 | 4, 53 |

- **The Diet Coke can is the old tracker's failure, repeated and fixed.**
  With the poses recorded while driving it is three objects. Stored
  relative to the robot and re-projected through the corrected path, it is
  one, with all 171 sightings. Its position is 0.13 m from the sheet.
- **The ball gains sightings** (12 to 28): they were scattered before.
- **Position errors against the sheet: 0.03 to 0.15 m** with the corrected
  path.

## TF38.8 — Association and promotion (2026-12-18, first pass)

`prototypes/associate.py`: a sighting joins the nearest object within the
gate, else starts one; promoted with 5 sightings from 2 viewpoints.

**Question: does the object count match the sheet, with close pairs kept
apart? Not yet.**

- **Three of five are one object each:** the ball, the Diet Coke can and
  the middle box.
- **The close pairs stay apart.** The box and the Diet Coke can, and the
  Fresca can and the middle box, each 0.5 m apart, are never joined at a
  0.20 m gate.
- **The box is split into four.** It is about 0.3 m across, wider than the
  gate, and each side of it seen from a different direction lands more
  than 0.2 m from the last. A fixed gate smaller than the object cannot
  hold it together; the gate has to grow with the object's size.
- **The Fresca can is two objects:** the can alone, and the can merged with
  the wall end behind it (TF38.4). Median size 0.29 m, so the merged
  sightings still outnumber the clean ones.
- **41 promoted objects are not on the sheet,** of 50. The room is
  furnished (a chair, shelves, a column, a dehumidifier, boxes), so many
  are real, but one piece of furniture comes out as several objects for
  the same reason the box does. Not yet counted: how many distinct real
  things those 41 are.

### Second pass, 2026-12-18: a gate that grows with the object

**The question again: yes, on this recording.** All five sheet objects are
one object each with the corrected path, and the close pairs stay apart.

Two changes to `associate.py`:

- **An object's gate is its own size,** held between 0.20 and 0.40 m.
- **A joining pass at the end:** two objects whose centres are closer than
  the *smaller* one's gate become one.

Corrected path, every fifth frame, before and after:

| Object | Fixed 0.20 m gate: objects, sightings, error | Size-aware: objects, sightings, error |
|---|---|---|
| Blue ball | 1, 28, 0.15 m | 1, 28, 0.15 m |
| Box | **4**, 53, 0.14 m | **1**, 150, 0.09 m |
| Diet Coke can | 1, 171, 0.13 m | 1, 171, 0.13 m |
| Middle box | 1, 63, 0.04 m | 1, 60, 0.05 m |
| Fresca can | **2**, 58, 0.03 m | **1**, 56, 0.03 m |
| Promoted, not on the sheet | 41 | 25 |

- **Anchoring still matters.** With the recorded poses the same rule leaves
  the Diet Coke can as two objects and the box 0.21 m off.
- **Each of the three numbers was needed.** Tried on the cached sightings:
  - *Half or three quarters of the size as the gate:* the box stays split
    (4 and 3).
  - *No upper limit:* the middle box takes in a neighbour and moves from
    0.05 to 0.13 m off.
  - *Joining on the larger object's gate:* the Fresca can joins the wall end
    behind it and the middle box a neighbour; both move 0.15 to 0.19 m off,
    though the off-sheet count falls to 18.
  - *No joining pass:* the box stays two.
- **Chosen on one recording with five objects,** so the limits fit this
  room. They need a second recording before they are trusted.
- **The Fresca can's size is still 0.24 m:** the sightings merged with the
  wall end (TF38.4) are still in it.
- **An unlisted object at (0.75, −0.57), 0.13 m, 120 sightings,** is the
  strongest thing not on the sheet. Not identified.

### The 25 unlisted objects, checked against the room (2026-12-18)

The user named each one from the numbered picture
(`out/disc1_objects.png`, drawn with `--map`; numbers as in the report,
most sightings first). Four answers were corrected the same day, after the
frames behind them were traced (next section but one): 5 and 15 are the
record sleeves, not a wall; 12 and 20 are real, not nothing.

| What it is | Numbers | Objects | Things |
|---|---|---|---|
| Walls | 2; 3; 13; 8 and 9; 6, 10 and 16; 11, 18 and 23 | 11 | 6 |
| Two record sleeves, standing side by side | 5 and 15 | 2 | 1 |
| A column | 1 | 1 | 1 |
| A chair's legs | 4 and 14 | 2 | 1 |
| Part of a desk | 7 | 1 | 1 |
| A can knocked over during the run | 12 | 1 | 1 |
| A dehumidifier, glimpsed past the sleeves | 20 | 1 | 1 |
| Nothing there | 17, 19, 21, 22, 24, 25 | 6 | 0 |

- **19 of the 25 are real, and they are 12 things.** One wall, one chair
  or one row of sleeves comes out as two or three objects. The joining
  pass does not reach along them: the pieces are further apart than the
  0.40 m limit.
- **12 of the 19 are walls or the column:** fixed structure that the lidar
  map already holds.
- **Two real things were not on the sheet:** the sleeves and the
  knocked-over can. Both were found.
- **6 of the 30 promoted objects are nothing.** Five have 5 to 13
  sightings (19, 21, 22, 24, 25); 17 has 29.
- **20 is real but in the wrong place:** only a sliver of the dehumidifier
  shows past the sleeves, about 1.0 m from the robot.

### Walls set aside with the saved map (2026-12-18)

`prototypes/structure_map.py`; `score_objects.py --map` marks each object
that sits on a wall of the saved map.

**Question: can the lidar map tell the walls from the objects? Mostly,
not by occupancy alone, and a row of objects fools it.**

- **A plain "is it occupied" test also removes the box.** The lidar sees
  the box, so it is occupied cells on the map, 0.03 m from the object. It
  would also remove the column, the desk and one chair leg.
- **The size of the occupied piece separates them.** Occupied cells that
  touch are one piece. An object is on a wall when the nearest occupied
  cell is within 0.15 m and its piece is at least 0.40 m long.

| | Objects | Marked as wall |
|---|---|---|
| Sheet objects | 5 | 0 |
| Walls | 11 | 10 |
| Record sleeves | 2 | **2, wrongly** |
| Column, chair, desk, can, dehumidifier | 6 | 0 |
| Nothing there | 6 | 0 |

- **Two record sleeves side by side are marked as a wall.** Together they
  make an occupied piece 0.65 m long. Any row of objects, or one long
  object, looks like structure to this test.
- **Unlisted objects fall from 25 to 13**, but two of the 12 set aside are
  real objects.
- **The margin is thin.** The box's piece is 0.25 m long and the shortest
  wall piece that was marked is 0.45 m. The saved map breaks walls into
  short pieces: the one wall missed (16) sits on a piece of a single cell.
- **It does nothing for the 6 that are nothing:** all are in open floor.
- **One recording, and the map saved at the end of that same run.**

### Where the false objects come from (2026-12-18)

Each one's sightings were traced back to the depth image they came from.
Not a change to the code: the fixes below were tried on saved candidates
only.

**Question: are they made by the proposer or by association? By the
proposer, from four sources.**

| Source | What it looks like | Objects it feeds |
|---|---|---|
| The left band of the depth image | Columns below about 60 of 640 hold junk depth; the edge test only drops the outer 3 | 17, 19, 24 |
| The bottom rows | A strip of floor 2 to 6 rows high at the image's bottom, 0.31 m away, reading 5 to 6 cm high | 25, and parts of 12, 21, 22, 24 |
| The far floor line | A line 1 to 9 rows high where the floor meets what is behind it, 1.4 to 1.9 m away | 19, 22, 24 |
| Real things | A silver can lying on its side at 0.66 m (object 12, 1180 pixels); a dehumidifier glimpsed past two record sleeves (20) | 12, 20 |

- **12 is a real can, knocked over during the run** (the user, 2026-12-18).
  It lies on its side, 7 cm high, from 76 to 122 s, 0.34 m from the Diet
  Coke can's sheet position. So 12 is a true object that the sheet does
  not list, and 7 of the 30 promoted objects are nothing, not 8.
  Not explained: an upright can, 12 cm high, is also seen at the sheet
  position from 30 s to 170 s, including 99 to 122 s while the other lies
  on its side.
- **20 is the dehumidifier, seen past the edge of the record sleeves**
  (the user confirmed both, 2026-12-18). The robot, at its start, looks at
  the sleeves 0.65 m away; they fill the view and touch the image's edge,
  so they are rejected, and slivers of the dehumidifier behind them get
  through. Picture: `out/disc1_object20.png`.
- **That leaves 6 that are nothing:** 17, 19, 21, 22, 24, 25.
- **No filter is free.** Tried on the saved candidates:
  - *Drop clusters that start in the left 60 columns:* removes 19, 20 and
    24, and costs the box 70 of its 150 sightings.
  - *Drop clusters fewer than 6 rows high:* removes 12, 21, 22 and 25, and
    costs the ball 11 of its 28 sightings, because the ball is itself only
    3 to 8 rows high.
  - *Both:* only 17 is left of the 8. 17 is box-sized, 0.3 m behind the
    box on the same line of sight, and not explained.
- **The blue ball was promoted by luck.** It was seen in one pass, from
  1.05 m down to 0.63 m: one viewpoint. Its second viewpoint was three
  junk sightings from the left band, 0.42 m across, that landed beside it
  170 s later. With the left band dropped it has 24 sightings from one
  viewpoint and is not promoted. **So four of the five sheet objects are
  soundly found, not five.**
- **The ball is at the proposer's limit.** It is 6 cm high and the floor
  cut is 4 cm, so only its top 2 cm is used, which looks the same as a
  strip of floor noise.

### The left band of the depth image dropped (2026-12-18)

`proposer.py`: a new `left_margin_px` of 60. A cluster that reaches into
the first 60 of the image's 640 columns is dropped, as one cut by the edge
is. On `disc1` the first 20 columns have a depth reading in a quarter of
their pixels and the first 60 in under two thirds, against over four
fifths in the middle. The right side is only poor in its last 40 columns,
which the edge test and the camera's own blank strip already cover; a
right margin as well cost the box and the middle box sightings and removed
nothing false.

Corrected path, before and after. Objects not on the sheet were matched
to the user's answers by position.

| | Before | After |
|---|---|---|
| Sheet objects promoted | 5 | **4: the ball is not** |
| Box sightings | 150 | 80 |
| Promoted, not on the sheet | 25 | 21 |
| Of those, nothing there | 6 | **4** |
| Real things lost | | the dehumidifier glimpse; wall 13, gone or joined to the chair |

- **The ball is now reported as it was seen:** 24 sightings, one
  viewpoint, not promoted. The robot passed it once.
- **The box keeps one object from four viewpoints,** with half its
  sightings: many were taken with the box at the left of the view.
- **Gone:** false objects 19 and 24, which the left band made.
- **Left:** 17 (now 25 sightings, behind the box), 21, 22 and 25. They come
  from the strips of floor at the bottom and far end of the view, which
  this filter does not touch.

### Left in TF38.8

- Nothing. The object store was dropped from this step on 2026-12-19: the
  prototype needs none, and the follow-on features choose the format.

## A second recording, `disc3` (2026-12-18)

Six objects in a new layout (`TF38-ground-truth-disc3.md`), including a
second Fresca can and two boxes only 5 to 6 cm tall. Driven by the user
under `dm slam`, with `prototypes/record_session.sh disc3`. A first try,
`disc2`, started from the wrong spot and was abandoned; its bag and map
were deleted on 2026-12-30 (user).

**Bag:** `~/.dome/bags/disc3`, 527 MB, 539 s. **Map:** `disc3.pgm`, `.yaml`,
`.data`, `.posegraph`, saved at 17:37 before the recording stopped.

| | `disc3` | `disc1` |
|---|---|---|
| Length | 539 s | 282 s |
| Path, by odometry | 20.4 m, moving 40% of the time | 8.1 m, 37% |
| Fastest | 0.28 m/s, 0.82 rad/s | 0.16 m/s, 0.46 rad/s |
| `/oak/depth` frames | 5,047 | 2,813 |
| Key scans | 64 | 25 |
| Power | 11.8 W mean, 17.2 W peak | 12.0 W, 15.3 W |
| 5 V rail | 5.17 V median, 5.10 V minimum; no undervoltage | 5.17 V, 5.10 V |
| `throttled` after | `0x0` | `0x0` |

- **The driving was jerky.** The pad's commands arrived up to 0.55 s apart
  over Wi-Fi, past `twist_mux`'s 0.5 s timeout (`dome_pad` I02). For part
  of the run the robot was driven from a keyboard teleop that publishes
  straight to `/cmd_vel` (`dome2` I05).

### Question: do `disc1`'s settings hold on a new layout? Yes, for the sheet.

Run with every number unchanged, corrected path, one frame in five
(4,288 candidates).

```
python3 score_objects.py ~/.dome/bags/disc3 ~/.dome/slam_maps/disc3.posegraph sessions/disc3_truth.csv --map ~/.dome/slam_maps/disc3.yaml --picture out/disc3_objects.png
```

| Object | Objects | Error | Sightings | Views | Size |
|---|---|---|---|---|---|
| Fresca can A | 1 | 0.13 m | 350 | 8 | 0.12 m |
| Little box (6 cm) | 1 | 0.23 m | 94 | 7 | 0.11 m |
| Fresca can B | 1 | 0.10 m | 60 | 5 | 0.13 m |
| Photo box (5 cm) | 1 | 0.15 m | 78 | 5 | 0.19 m |
| Red block (20 cm) | 1 | 0.20 m | 89 | 4 | 0.33 m |
| Diet Coke can | 1 | 0.23 m | 92 | 5 | 0.12 m |

- **All six are one object each, and all are promoted,** including the two
  low boxes. On `disc1` the 6 cm ball was seen from one viewpoint only; here
  the route passed the low boxes from 5 and 7, so the ball's failure was the
  route, not the height.
- **The two Fresca cans stay two objects,** 1.4 m apart.
- **The errors share one offset.** Every object is found 0.10 to 0.23 m
  further along the sheet's +y than the sheet says, 0.17 m on average; with
  that removed, they scatter 0.07 m. **The cause is the start:** the user
  put the robot's front, not its centre, on the mark (confirmed
  2026-12-18), so the centre was about 0.17 m behind it. Taking the 0.17 m
  off, the errors are 0.04 to 0.09 m: Fresca can A 0.09, little box 0.06,
  Fresca can B 0.07, photo box 0.07, red block 0.04, Diet Coke can 0.09.
- **With the recorded path** the little box is two objects; the corrected
  path makes it one.
- **Unlisted objects: 49 promoted,** 24 of them marked as on a wall, 25
  left. The run saw much more of the room than `disc1` (20.4 m driven, 64
  key scans). Not yet checked against the room.

### Five of the unlisted objects, checked against the room (2026-12-18)

The five strongest of the 25 not on the sheet and not marked as walls, named
by the user from pictures with each one circled (`out/disc3_ask_N.png`).
Positions in the room, with the 0.17 m start shift taken off.

| # | Where | Size | Sightings | What it is |
|---|---|---|---|---|
| 5 | (0.9, 1.7) | 0.18 m | 102 | wires or clutter |
| 6 | (2.4, −1.5) | 0.61 m | 88 | wire clutter |
| 9 | (0.9, −1.4) | 0.45 m | 58 | a column |
| 13 | (0.25, −0.95) | 0.34 m | 41 | nothing there |
| 16 | (3.5, −0.1) | 0.51 m | 39 | wire clutter |

- **Four of five are real things on the floor.** Three are clutter of
  wires, which is what an open-ended proposer should report.
- **13 is false,** 0.25 m from the photo box. Probably the photo box seen
  from one side and placed off; not checked.
- **A piece of trash 2 cm tall,** 15 cm from the photo box, was not found.
  It is under the 4 cm floor cut, so it cannot be.
- **20 of the 25 are not checked.**

## TF38.5 — Model timing, on the Pi (2026-12-19)

The first of the three places (Pi, camera, the VM on the Mac). Plain PyTorch 2.16 on the
CPU, 4 threads, in `~/venvs/f38-models` (`prototypes/requirements-models.txt`).
Both models are Apache-2.0.

- **MobileSAM** (`vit_t`): given a box, outlines the object in it. It
  encodes the whole frame once, then outlines each box cheaply.
- **SigLIP base** (`google/siglip-base-patch16-224`): one embedding per
  crop, for text queries.

Input: the proposer's candidates on `disc3`, one frame in 20, cut into the
colour picture by projecting each cluster's depth pixels (1,088 crops from
234 frames). Timed on 30 of those frames, 4 boxes a frame on average. The
robot's base stack was running; camera and slam were not.

**Question: how long per crop, and what does it cost in power? Too slow for
every frame; fine for one crop per object.**

| Step | Median | 90th percentile |
|---|---|---|
| MobileSAM, encoding one frame | 6.35 s | 6.53 s |
| MobileSAM, outlining one box in it | 0.38 s | 0.41 s |
| SigLIP, one crop | 0.89 s | 0.90 s |
| SigLIP, in batches of 8 | 0.97 s per crop | |

| Power | Idle, 10 s | During the run |
|---|---|---|
| Pi's own power (its PMIC's rails) | 2.7 W mean | 5.6 W mean, 9.8 W peak |
| 5 V rail | 5.20 V mean, 5.18 min | 5.15 V mean, 5.06 min |
| Throttled or undervoltage | none | none |

- **Every frame is out of reach:** at two frames a second the proposer would
  need MobileSAM 13 times faster.
- **One crop per object is easy:** a run catalogues tens of objects; at
  about 7 s for an outline and 1 s for an embedding, 50 objects take about
  7 minutes of background work over a drive of several minutes.
- **No network needed once downloaded:** the run was made with the model hub
  set offline. Not tested with the network actually unplugged.
- **PyTorch is not the limit of the hardware:** a plain matrix product runs
  at 70 GFLOP/s on 4 threads, which would encode a frame in well under a
  second. A quarter of the encoder's time is memory layout copies. A runtime
  built for ARM (ONNX Runtime) may be much faster; not tried.
- **The PMIC figure is the Pi alone,** not the robot's total of about 12 W
  measured on the recordings; the two are not comparable.

### Side check: does an outline split the can from what it merges with?

Not answered. The 34 candidates near the `disc1` Fresca can's sheet position
that were large enough to be a merge turned out, in the three looked at, to be
the two record sleeves standing beside the can, and one strip of floor. The
box from depth missed the can itself. On the sleeves, MobileSAM's three
proposed outlines include each sleeve alone and both together, so it can
split a row of objects that depth and the lidar map join. The box drawn from
depth is offset from the picture by up to about 20 pixels, as known.

### ONNX Runtime on the Pi (2026-12-19)

Both models exported to ONNX (opset 17) and run with ONNX Runtime 1.32 on
the CPU, 4 threads, as they are (fp32) and with 8-bit weights (dynamic
quantisation). Same random input for each; *agreement* is the cosine
between its output and PyTorch's, 1 being identical.

| Model | PyTorch | ONNX Runtime fp32 | ONNX Runtime 8-bit |
|---|---|---|---|
| MobileSAM encoder, one frame | 5.83 s | **3.33 s**, agreement 1.0000 | 4.93 s, agreement 0.92 |
| SigLIP, one crop | 0.80 s | 0.76 s, agreement 1.0000 | **0.43 s**, agreement 0.996 |

- **MobileSAM: ONNX Runtime fp32 is 1.75 times faster.** 8-bit is slower
  than fp32 and changes the output too much (0.92); not usable as it is.
- **SigLIP: 8-bit nearly halves the time** and keeps the output at 0.996.
  Whether that changes which crops rank first is TF38.6's question.
- **Per object, with the faster of each:** about 3.7 s (encode a frame,
  outline a box) plus 0.4 s (embed). 50 objects take about 3.5 minutes.
- **Every frame is still out of reach:** 3.3 s a frame against the 0.5 s
  that two frames a second would allow.
- PyTorch's encoder time here (5.83 s) is lower than in the first run
  (6.35 s): that run timed real frames and included the preprocessing.

### On the camera's own accelerator (2026-12-19)

The OAK-D Lite alone, with the robot's stack not using it. The network is
the present can/cup detector (YOLO11n, 512 by 512), standing in for a
one-class detector of the same size; only its inference is timed, not the
decoding of its output. Stereo depth runs at the same time, as on the
robot. 30 s each, after 3 s to settle.

| Cameras at | Network | Depth | Camera's own CPUs | Pi's power | 5 V rail, lowest |
|---|---|---|---|---|---|
| 10 frames/s | **10.0 results/s**, every frame | 10.0 frames/s | 16%, 14% | 2.8 W mean | 5.16 V |
| 30 frames/s | **16.8 results/s**, its limit | 30.0 frames/s | 53%, 45% | 2.8 W mean | 5.14 V |

- **A nano-size detector runs on every frame**, with room to spare: about
  17 a second at its limit, against the 2 a second the proposer uses.
- **It costs the Pi nothing:** the Pi's own power stays at idle (2.8 W).
  The camera draws from the same 5 V rail, which held above 5.14 V with no
  throttling. The camera's own draw was not measured.
- **This is a detector, not a segmenter:** boxes, not outlines. A
  SAM-class model does not fit on this chip. Whether a small segmentation
  network does, and how fast, is not measured.
- **The stand-in has classes.** A one-class "anything on the floor" detector
  of the same size would run at the same rate, but has to be trained first
  (design note, section 5).

### Side check, on purpose: cans in front of a wall (2026-12-19)

Two still recordings of 20 s, `wall1a` and `wall1b`, made with `dm slam`
started from this session. Three cans were placed in a row along a flat
wall, 40 cm apart, at 0, 10 and 20 cm from it; the robot faced the wall
with its centre about 1.5 m from it (`wall1a`), then about 1.0 m
(`wall1b`). One frame from the middle of each was used.

- **Only two cans are in view** in either recording: the 0 cm can (left)
  and the 10 cm can (the Fresca, right of centre). The 20 cm can is out of
  view to the right; the robot sat a little left of the middle can or turned
  slightly, and the colour picture is only about 43° across. Gaps confirmed
  by the user.
- **The recordings have no `map → odom` transform**, so `bag_reader.Session`
  refuses them; the `disc` recordings had it. Read here without the map pose,
  which a still robot does not need. Not explained.

**What depth does.**

- **At 1.5 m both cans merge with the wall:** one cluster 1.7 m wide that
  runs off the image, so it is dropped and neither can is proposed. Depth at
  this range comes in steps of 4 to 5 cm (1.31, 1.35, 1.39, 1.44, 1.50 m).
  The 0 cm can's front is about 7 cm from the wall, no more than the noise
  along bare wall (5 to 6 cm); the 10 cm can's front stands out 0.14 m and
  still joins the wall.
- **At 1.0 m the 10 cm can is proposed alone,** 0.13 m high, 0.83 m ahead;
  the 0 cm can is cut by the image's left edge, so this range says nothing
  about it. A vertical seam between two wall
  panels is proposed too, a false candidate 0.30 m tall and 4 mm wide.
  Picture: `prototypes/out/wall1b_clusters.png`.

**What colour does.** MobileSAM in its automatic mode (a 16 by 16 grid of
prompts over the whole frame, no box from depth):

- **At 1.5 m it outlines both cans apart from the wall,** the left one whole
  and the Fresca can in three pieces (top, label band, bottom), along with the
  baseboard, the tape, the two wall panels and the floor. Picture:
  `prototypes/out/wall1a_sam_everything.png`.
- **It takes about 145 s a frame on the Pi**, 16 and 19 outlines.

**So:** colour separates what depth merges, but in our design colour only
refines a box that depth proposes, and a can merged into a wall cluster
never gets a box. To use it here, colour has to look where depth gave up:
inside a dropped cluster, or as a proposer of its own on a faster machine.

### Left in TF38.5

- The Ubuntu VM on the Mac (nothing runs on the Mac natively).
- The 20 cm can, and the 0 cm can at 1.0 m: neither was tested.
