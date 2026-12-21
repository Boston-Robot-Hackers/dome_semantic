# TF39 Label-free object discovery on the robot (F39)

**Date Created:** 2026-12-20

## Status

| Step | Title | Status |
|---|---|---|
| TF39.0 | Record the experiments so far | done |
| TF39.1 | Decide how the live chain is placed and published | done (2026-12-20): place after the next key scan from slam's `/pose`; new `DiscoveredObjectArray`; proposer 51 ms a frame, one frame in five. `TF39-results.md` |
| TF39.2 | Port the pure chain into the package | done (2026-12-20): same as the prototypes at every stage on `disc3` (`prototype-new/check_port.py`). Open: placing while the robot stands still |
| TF39.3 | H1 votes as frames arrive | done (2026-12-20): approach A, votes add up as frames are placed; `sun01` removes the same 5 as offline. A removed object can come back. Open: approach B, frames kept and objects judged again (`TF39-results.md`) |
| TF39.4 | The discovery node | done (2026-12-21): live with markers, telemetry, the wall and unknown-space rules, `DiscoveredObjectArray` on `/semantic/discovered`, `robot.launch.py --unit discovery`; checked on the robot (message and markers agree on all 28 objects). Its test runs through `LiveChain`, not through ROS |
| TF39.5 | Replay `sun01` through the node | done (2026-12-21): all six placed objects found and kept; 10 others kept (16 offline); 50 to 68 ms a used frame. The standing-still placement still grows to about 900 ms at 88 objects. `sun01_truth_rotated.csv` is not in slam's `map` frame. `TF39-results.md` |
| TF39.6 | Run it live on the robot | not done |
| TF39.7 | H0: the Mac as model server | not done |
| TF39.8 | H3: appearance proposes | not done |
| TF39.9 | H5: naming, with size and a verdict | not done |
| TF39.10 | The hard-case held-out recording | not done |
| TF39.11 | Write the tests | not done |

## TF39.0 — Record the experiments so far

**Description**: The merged design's experiments ran before this feature
existed (2026-12-19 and 20), in `prototype-new/`: H1 kept, H2 and H4
dropped, the held-out `sun01` recorded. Results and pictures are in
`prototype-new/results.md`; the decisions are in the merged design's
*Results so far*.

**Test**: none; it is a record.

## TF39.1 — Decide how the live chain is placed and published

**Description**: Three choices, each written down with what it rests on:

- **Placement:** sightings are kept relative to the robot with their stamps.
  When slam corrects its path, are they placed again from slam's live pose
  graph, from `map → odom` at each stamp, or both? Offline, only the saved
  posegraph has been tried; the recorded poses were up to 0.20 m off.
- **Output:** a new message in `dome_semantic_msgs` or an existing one, its
  topic, and what it carries (centre, size, height, sightings, viewpoints,
  on-a-wall).
- **Cost:** the proposer on every frame or one in five, as offline; the H1
  check over how many recent frames.

**Test**: none; it is a decision, presented to the user.

## TF39.2 — Port the pure chain into the package

**Description**: Move the proposer, association and promotion, the wall
test and the see-through verdict from `prototypes/` and `prototype-new/`
into `dome_semantic/` as pure modules, no ROS, the same numbers.

**Test**: on the `disc3` cache, the ported chain gives the same promoted
objects, positions and verdicts as the prototypes.

## TF39.3 — H1 votes as frames arrive

**Description**: Offline, H1 counts every frame of a recording at once.
Live, each frame adds its votes to the objects in view, and an object is
removed when its *through* votes pass its *seen* votes. Decide whether a
removed object can come back.

**Test**: fed the `sun01` frames in order, the objects removed by the end
are the five removed offline.

## TF39.4 — The discovery node

**Description**: A node that takes the depth image and TF, keeps the
sightings, places and associates them, applies H1 and the wall test, and
publishes the output decided in TF39.1, with RViz markers. Off by default,
switched on from the launch.

**Message:** every object with its status (candidate, promoted, dropped)
and its counts, so the station can show each kind on its own and the stats
with each object (F39, *Later: showing it on the station*).

**A dropped object may be promoted (user, 2026-12-21).** Promotion counts
sightings and viewpoints whatever H1 says; the status shows the map's
verdict first, then dropped, then promoted. One promoted while dropped
shows as dropped, and as promoted once its hits catch up (#16 in
`live1221`, #43 in `live1221b`). The code already did this.

**Launch:** a `discovery` unit in this package's `robot.launch.py` that
starts the node (it sets its own nice 10 and one BLAS thread). dome2 F26
(`dm discover`) includes it, with dome_vision's detection off (dome_vision
F74): a run uses discovery or the can/cup chain, never both (2026-12-20).

**Test**: with a fake depth stream of one box in front of a fake robot, the
node publishes one object at the box.

## TF39.5 — Replay `sun01` through the node

**Description**: Play the `sun01` bag into the node and compare its objects
at the end with the offline result.

**Test**: none written; a measurement. All six placed objects found, the
counts close to the offline ones, and the time per frame on the Pi.

**Afterwards, prune `prototype-new/`:** once this replay agrees with the
offline result, `replay_h1.py` (TF39.3's check) is replaced, and the port
check `check_port.py` can go with what only it uses: `run_h1.py`,
`see_through.py`, and `prototypes/`' `proposer.py`, `associate.py` and
`structure_map.py` (the package's tests cover the chain). Keep
`bag_reader.py`, `posegraph_reader.py`, the scorers and the answer sheets
for TF39.10, and `explain_object.py` and `object_photos.py`.

## TF39.6 — Run it live on the robot

**Description**: The demo of F39: objects placed and on a sheet, the robot
driven by hand, discovery on.

**Test**: none; it needs the robot. Each placed object appears once; one
taken away disappears.

## TF39.7 — H0: the Mac as model server

**Description**: A stateless HTTP server on native macOS (segment, describe,
nearest word, name) and a client on the robot. Time it on whole `disc3`
frames and crops. Its pass rule is the merged design's.

**Test**: the client against a fake server: requests, timeouts, and the
robot carrying on when the Mac does not answer.

## TF39.8 — H3: appearance proposes

**Description**: Outlines from the Mac's segmenter as a second proposer,
beside the geometric one. Its pass rule is the merged design's.

**Test**: none written; a measurement on `wall1a` and `disc1`.

## TF39.9 — H5: naming, with size and a verdict

**Description**: Name each promoted object from its crops, its measured
size and its verdicts. Whether images may go to a cloud model, or the Mac
only, is the user's decision first.

**Test**: none written; a person accepts or rejects each name.

## TF39.10 — The hard-case held-out recording

**Description**: The layout the merged design lists: two objects touching,
one against a wall, a chair, something flat, something 2 cm tall. Recorded
once, for the final comparison of the baseline against the merged chain.

**Test**: none; a measurement against the sheet.

## TF39.11 — Write the tests

**Description**: Once the behaviour has settled, write the tests named in
the steps above, and run both suites.

**Test**: the suites pass.
