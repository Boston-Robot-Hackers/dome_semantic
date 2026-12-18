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
