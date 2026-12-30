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
| TF39.6 | Run it live on the robot | done (the user's decision, 2026-12-22), on the `live1221c` run: every placed object kept, 9 kept of 84 (`process/07-runs/live1221c/results.md`). Not shown: an object taken away disappearing; one or two objects appeared twice |
| TF39.7 | H0: the model server | done (the user's decision, 2026-12-22): server, client and tests (`dome_semantic/model_service/`), with Roboflow as the host for describe, nearest word and name, about 0.3 s a call. Whole frames fail on a CPU (52 s on the VM); the Mac will not be tried natively: Roboflow only (the user, 2026-12-22). `TF39-results.md` |
| TF39.8 | H3: appearance proposes | not built; moved to TF45.6. Closed with F39 (2026-12-30, D78). Was: on hold (2026-12-22): needs whole frames outlined, which only the Mac was to do. Look again if TF39.10 shows geometry missing objects |
| TF39.9 | H5: naming, with size and a verdict | done (2026-12-30): built, and tried on 12 `disc3` photos: crops, `ObjectNamer`, name and description in `DiscoveredObject`, off unless `--model_server_url` is given. Run live with names since (`name01`, `hard01`, `room2`, `room2hard`, `disc4`), the names scored under TF39.12. The user judged names on the sheets (D66, D67, D69) and made the two decisions below (D64, D65). `TF39-results.md` |
| TF39.10 | The hard-case held-out recording | recorded under TF39.12: `hard01` (2026-12-23) and `room2hard` (2026-12-29). Not done: the final comparison of the baseline against the merged pipeline; the comparison moved to TF45.8. Closed with F39 (2026-12-30, D78) |
| TF39.11 | Write the tests | done (2026-12-30): audited against the steps (D61), and the four behaviours with no test of their own now have one (D76): dropping and restoring, placement from key scans and while standing, joining and keeping apart, the proposer's cuts. 39 new tests today with the scorer's; the suite, against the source: 452 passed. `TF39-results.md` |
| TF39.12 | Measure accuracy: found, missed and named | done (2026-12-30; approved 2026-12-23): run record, scorer and replay built; `disc3`, `sun01`, `name01` and the hard-case run `hard01` scored (`hard01`: 6 of 10 listed kept, live and replayed). The second room `room2` scored: 4 of 4 free-standing objects kept, names 1 right and 1 acceptable of 4, no hard cases. The scorer takes the robot's start pose on the sheet. The hard cases in the second room, `room2hard`, scored (2026-12-29): of 12 listed, 6 kept live and 8 replayed. Its runs are done. Why live kept fewer than the replay: the frames used (one score is good to about 2 of 12). Open problems moved to F45. `process/07-runs/hard01/results.md`, `process/07-runs/room2/results.md`, `process/07-runs/room2hard/results.md`, `TF39-results.md` |
| TF39.13 | Better names | done as far as built (the user's go, 2026-12-23): the server asks Qwen3.5 2B, better on the crops of `hard01` and `room2`; live since `disc4` and `room2hard` (2026-12-29). Asking later, tried on three logs, does not save requests: not built. The crop that shows the object largest, tried on 10 objects, names no better: not built. **Two views side by side in one request** names better on 3 of 7 and worse on none: built on the user's go (2026-12-23), at most two requests an object; checked by replaying `room2` and `hard01` through the server; live in `disc4` and `room2hard` (2026-12-29: of 6 kept, 2 names right, 1 acceptable, 3 wrong). Voting and the CLIP check moved to TF45.5. `TF39-results.md` |
| TF39.14 | The unknown-space rule spares the inside of a small closed outline | done (the user's go, 2026-12-23): on four recordings only the `room2` post and the first room's column change, to kept; no listed object changes. `TF39-results.md` |
| TF39.15 | Measure each object's footprint on the floor | done (2026-12-23), measured and nothing built: furniture and legs have the same footprint, since only the legs stand on the floor. `TF39-results.md` |
| TF39.16 | Join the copies of one thing | tried (2026-12-23), not built: distance and height cannot tell a copy from a neighbour; frames that saw both can, on one case. Moved to TF45.4. `TF39-results.md` |
| TF39.17 | The see-through test reads at most 1,500 readings a window | done (the user's go, 2026-12-29): `max_readings` in `SeeThroughTuning`. `sun01` replayed on the Pi: placement 133 to 65 ms a batch mean, 429 to 166 ms at worst; no object's status changes, 6 of 90 gain or lose one vote. 5 new test cases. `TF39-results.md` |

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

### Design (2026-12-21)

**Transport.** Plain HTTP and JSON over the LAN, standard library only at
both ends (`http.server` on the Mac, `urllib` on the Pi). Pictures travel as
the camera's own JPEG, base64 in the JSON; the Pi never decodes or
re-encodes them. No session: the server keeps only its loaded models and a
memo of word embeddings.

**Endpoints.** Every reply carries `server_s`, the time spent in the model.

| Endpoint | Request | Reply |
|---|---|---|
| `GET /health` | | `models`: the name of each model loaded |
| `POST /segment` | `image` | `outlines`: each a `box` (x0, y0, x1, y1 pixels), `area_px`, `score`, `mask` (the box's pixels, one bit each, base64) |
| `POST /describe` | `image`, `boxes` (none: the whole picture) | `embeddings`, one unit vector per box |
| `POST /nearest_word` | `embeddings`, `words`, `top_k` | `matches`: per embedding, the `top_k` words with their scores |
| `POST /name` | `image`, `box`, `size_m` (width, depth, height) | `name`, `description`, `is_one_object`, `raw_text` |

A request that cannot be read gets 400; a model that fails gets 500; both
with an `error` text.

**Models.**

- *Segment:* MobileSAM in its automatic mode (a 16 by 16 grid of prompts,
  as in TF38.5's whole-frame run, 145 s a frame on the Pi), on the Mac's
  GPU (PyTorch `mps`).
- *Describe and nearest word:* SigLIP base (`siglip-base-patch16-224`),
  the same model as TF38.5, so embeddings match F38's. Words are embedded
  as "a photo of a {word}"; the score is the cosine.
- *Name:* a local vision-language model through `mlx-vlm`, asked for JSON
  with the measured size in the prompt. **Which model is the user's
  choice**; the default is Qwen2.5-VL 3B, 4-bit. Mac only until the cloud
  question (merged design, decision 3) is answered.

**Where the code lives.** `dome_semantic/model_service/`:

- `wire.py`: the shapes above, and packing pictures and masks. Shared by
  both ends.
- `client.py`: the robot's client. No ROS.
- `server.py`: the HTTP server. It takes any object with the four model
  methods, so the tests run it on the Pi with fake models.
- `mac_models.py` and `requirements-mac.txt`: the real models. Imported only
  on the Mac.
- `time_h0.py`: the timing run, on the Pi against the Mac.

- `model_common.py`: cropping, word ranking and reading a JSON answer,
  shared by the sets of models.
- `roboflow_models.py`: Roboflow's hosted models, as a second set
  (2026-12-22).

**Roboflow as the host (the user's decision, 2026-12-22).** The same server
runs on the robot, on localhost, with `RoboflowModels` in place of
`MacModels`; the client is unchanged. It offers describe, nearest word and
name. `/segment` answers 500: whole frames still need the Mac. Three
differences from the Mac's models:

- Embeddings are CLIP's, not SigLIP's: the two hosts' cannot be compared.
- `is_one_object` is null: Qwen3-VL 2B says yes to everything.
- The measured size is not in the prompt; it did not help.

Only the crop is sent. Choosing a good crop is the caller's work (TF39.9):
a frame that sighted the object, a sighting whose height agrees with it.

**When the Mac does not answer.** Each call has a timeout (default 2 s).
A refused connection, a timeout or an unreadable reply raises
`ModelServerUnavailable`, and the client marks the Mac absent: for the
next `retry_after_s` (default 30 s) every call raises at once, with no
request. So a missing Mac costs the robot one timeout every 30 s, not one
per call. An error reply (400, 500) raises `ModelServerError`, of which
`ModelServerUnavailable` is a kind, and does not mark the Mac absent. The
callers (H3, H5) catch `ModelServerError` and carry on with the existing
pipeline alone, calling from a worker thread, never from the frame loop.

**Timing on `disc3`.** `time_h0.py` reads `/oak/image/compressed` from
`~/.dome/bags/disc3`, one frame in 20. For each: the whole frame to
`/segment`; its eight largest outlines as crops to `/describe`, in one
request; those embeddings to `/nearest_word` against a short word list.
`/name` is timed in H5, where its prompt is settled. It prints the median and 90th percentile of
`server_s` and the round trip per endpoint, and writes every call to a CSV.
**Pass (merged design, H0): `/segment`'s median about 1 s or less.**

## TF39.8 — H3: appearance proposes

**Description**: Outlines from the Mac's segmenter as a second proposer,
beside the geometric one. Its pass rule is the merged design's.

**On hold (2026-12-22).** The user chose Roboflow and not the Mac. Roboflow's
segmenters (SAM 2, SAM 3) take prompts only: they do not outline a whole
frame unasked. Look again if TF39.10 shows the geometric proposer missing
objects; it would then need another method, and whole frames would leave
the house.

**Test**: none written; a measurement on `wall1a` and `disc1`.

## TF39.9 — H5: naming, with size and a verdict

**Description**: Name each promoted object from its crops, its measured
size and its verdicts. Whether images may go to a cloud model, or the Mac
only, is the user's decision first.

**Decided (user, 2026-12-30, D64):** the client's 2 s timeout and 30 s
absence window stay.

**Decided (user, 2026-12-30, D65):** the broad `except Exception` in
`server.py` is narrowed to a model's own failures (`ModelReplyError`,
`RuntimeError`); any other exception is not answered.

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

## TF39.12 — Measure accuracy: found, missed and named

**Why:** `name01` kept no recording and no photos, so a wrong name cannot be
traced to its crop, and only the five placed objects have an answer. Every
later change needs a number to beat.

**Description**:

- **Keep what was sent.** With naming on, the node writes each crop it sends
  to the run's folder, with the object's id, the answer and the time, and
  the last object list.
- **One recording with an answer sheet.** TF39.10's hard-case recording,
  made now and not at the end, with every object on the sheet: where it
  stands and what it is. The sheet also lists the room's fixed things the
  robot will see (furniture, posts, heaters), so a kept object that is none
  of them counts as false.
- **A scorer.** From the object list and the sheet: listed objects found,
  listed objects missed and which rule removed each (never proposed, not
  promoted, dropped, wall, unknown), kept objects that are nothing, and
  names right, acceptable or wrong.
- **A replay.** The recording through the package as live, with the saved
  crops or the server, so a change to crop choice, association or the wall
  rule is scored without driving.

**The baseline** is today's code on that recording, in `TF39-results.md`.

### The recording (for the user, at the robot)

**Layout**, on top of the usual grid of placed objects:

- two objects touching (a can against a box);
- one object against a wall, and one 0.3 m from a wall;
- a chair;
- something flat (a book or a magazine) and something about 2 cm tall;
- one object taken away half way through, to see it disappear.

**Drive** past each from at least two sides, within 2 m, and end by coming
back to the start, so slam may close a loop.

**The sheet**, `process/07-runs/<run>/sheet.csv`, one row per thing, in
metres from the robot's start (the format is in `discovery/scoring.py`;
`process/07-runs/name01/sheet.csv` is an example). The fixed things within
2 m of the path go in as `kind` `fixed`, with a radius that covers them.

**Commands**, each in its own terminal, after the usual stack is up and
`roboflow_models` is running:

    prototypes/proto-1/record_session.sh hard01                      # pi
    bl dome_semantic robot.launch.py --unit discovery --model_server_url http://127.0.0.1:8765 --run_folder ~/.dome/discovery_runs/hard01   # pi

Save the map as `hard01` before stopping slam: the replay reads its
posegraph.

**Test**: the scorer on a small made-up object list and sheet gives the
counts worked out by hand.

## TF39.13 — Better names

**Done here (2026-12-23):** the naming model is Qwen3.5 2B
(`roboflow_models.NAMING_MODEL`). What follows was written for the first
model and is still proposed.

**Description**: Four changes to `discovery/naming.py` and
`discovery/crops.py`, each scored on TF39.12's recording against the
baseline, and kept only if it helps.

- **Choose the crop by how large the object is in it.** Each crop records
  the object's box in pixels. The best crop is the largest among the sharp
  ones; today it is the sharpest, however small.
- **Ask again when a clearly better crop comes.** Today the name given at
  promotion, from as few as five sightings, is kept for the run. A name is
  replaced when a later crop shows the object at least half as large again.
- **Vote over three crops** from different viewpoints, where the object has
  them (the user's idea, 2026-12-22). The name given most often wins.
- **Check the name with CLIP.** The crop's nearest word, among the name
  given, "floor", "wall" and the other names of the run. When the vote is
  split or CLIP disagrees, the object is published as unsure, with its
  best guess, and not as named.

**To decide here:** how many requests an object may cost (the account has
50 credits a month), and whether "unsure" needs a field in
`DiscoveredObject`.

**Not in this step:** a stronger naming model, joining by height, and a
free-standing test in place of the wall reach. Each is proposed only if the
scores after this step call for it.

**Test**: with a fake server, an object's name follows the larger crop, the
majority of three, and turns unsure when the answers disagree.

## TF39.14 — The unknown-space rule spares the inside of a small closed outline

**Why:** `room2`'s post, 17 cm square, was seen in 31 frames from 4
viewpoints and never seen through, then ruled "unknown": its centre lies
in the never-seen middle of its own outline on the map. The user's view
(2026-12-23): a post's footprint is like a table leg's, so it is a thing
to be found.

**Description**: In `discovery/structure.py`, a spot in unknown space is
not ruled out when that unknown patch is closed in by occupied cells and
small. Worked out on `hard01`, `disc3` and `sun01`; `room2` only scored.

**Test**: a made-up grid with a hollow square the size of a post keeps an
object at its centre; one behind a wall or past the map's edge is still
ruled out.

## TF39.15 — Measure each object's footprint on the floor

**Why:** the user's rule from `room2`'s crops: a table or a chair is not an
object, one leg can be, and the footprint tells them apart. The one size
kept for an object does not: the furniture kept there is 0.43 to 0.53 m,
the legs 0.25 to 0.52 m.

**Description**: Keep, for each object, how far its points reach along the
floor, apart from its height. Then look at what it is for the legs and the
furniture of `hard01` and `room2`, before any rule. `dome_viz` F24 wants
the same footprint as a rotated rectangle.

**Test**: none yet; it is a measurement.

## TF39.16 — Join the copies of one thing

**Why:** one thing is often several objects (`hard01`: the roll of tape
three, an office chair six; `room2`: the black thing three).

**Description**: A rule that joins two objects that are one thing, without
joining two things that stand close. What was tried is in
`TF39-results.md`.

**Test**: two objects built from sightings of one thing are joined; two
seen together in the same frames are not.

## TF39.17 — The see-through test reads at most 1,500 readings a window

**Description**: Placement slows as objects grow because every placed frame
votes on every object in view, and a near object's window is tens of
thousands of pixels, each put back into the room. `SeeThroughTuning` gains
`max_readings` (1,500): a window with more readings uses every *k*-th, in
row order. The verdict is a matter of shares, which a sample keeps.

**Test**: a window larger than the cap is sampled over its whole height;
one within it keeps every reading; hit, miss and blocked come out the same
sampled and whole. `sun01` replayed with and without: statuses compared.
