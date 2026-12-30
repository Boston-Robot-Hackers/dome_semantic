# TF39 results

## TF39.1 — How the live chain is placed and published (2026-12-20)

### What slam_toolbox gives out while it runs

Checked by playing `sun01` (scan, odometry, TF without `map → odom`) into
a fresh `async_slam_toolbox_node` with dome_nav's
`mapper_params_online_async.yaml`, on the robot's Pi, in sim time. Scripts
were throwaway (job tmp), not kept.

| Source | Gives | Stamp | Yaw | Usable live |
|---|---|---|---|---|
| `/pose` (PoseWithCovarianceStamped) | slam's pose of each key scan in `map`, once, when the scan is added | **the scan's own stamp**, published 0.06 s after it | yes | **yes** |
| `/slam_toolbox/graph_visualization` | every node's current position, every 10 s | "now", not the scan's | no (spheres) | only to notice nodes moving |
| `serialize_map` service | the whole posegraph, about 5 MB, in 0.02 s | the scan's | yes | only through `posegraph_reader`'s byte search, which is fragile: it failed on the replay's file until repeats were allowed |

- **`/pose` matches the final posegraph exactly:** 46 key scans, 46
  messages at the same stamps, positions and yaw equal (the one mismatch is
  the reader misreading the first scan). A key scan about every 3.8 s, or
  0.27 m of travel.
- **On `sun01` slam never moved a node after adding it:** eleven snapshots
  of the posegraph, 30 s apart, agree with the final one to the millimetre.
  No loop closure happened.

### Where the offline error came from

The robot's position in `map` as published while driving (`map → odom`
times odometry) against the final corrected path:

| Drive | Median | 90% | Max |
|---|---|---|---|
| `disc1` | 0.026 m | 0.142 m | 0.248 m |
| `disc3` | 0.023 m | 0.105 m | 0.271 m |
| `sun01` | 0.036 m | 0.143 m | 0.243 m |

Since the key scans themselves did not move on `sun01`, this error is not
slam revising the past. It is the stretch between key scans: `map → odom`
holds the last scan's correction while odometry drifts until the next one.
The offline fix spread each correction between two key scans.

### Decisions (approved by the user, 2026-12-20)

1. **Placement: wait for the next key scan, then place.** Each sighting is
   kept relative to the robot with its stamp. When `/pose` gives the next
   key scan, every sighting between it and the previous one is placed by
   spreading the two scans' corrections over odometry, as
   `corrected_odom_track` does offline. Delay: one key scan, about 4 s or
   0.27 m of driving. Sightings after the last key scan of a stop wait
   until the robot moves on.
   - **Loop closures** move old nodes; none happened on the three drives
     checked here. When one does, the graph markers show nodes moving; the
     sightings near those nodes are then placed again from the moved nodes.
     How to read the moved yaw (markers have none) is left to TF39.4; until
     then a closure is logged, not handled.
2. **Output:** a new `DiscoveredObject` / `DiscoveredObjectArray` in
   `dome_semantic_msgs` on `/semantic/discovered`, with RViz markers. Each
   object: id, centre in `map`, size, height, sightings, viewpoints, seen
   and see-through counts, on-a-wall, first and last seen.
   `SemanticTarget` is not reused.
3. **Cost, timed on the Pi** (229 `sun01` frames, one core, load about 1.5
   from other work):
   - proposer: **51 ms a frame**, 2 candidates a frame;
   - H1 against 43 objects: **3 ms a frame**, about 5 objects in view.
   - At one frame in five (2 a second), about 10% of one core of four.
     Every frame (10 a second) would take half a core. **Start at one in
     five**, as offline.

### Caveats

- A replay is not a live run: slam ran alone on the Pi, without vision and
  Nav2, so `/pose` may come later under load. TF39.6 checks it live.
- Three drives, none with a loop closure. A longer drive that comes back
  on itself is needed to see one; the hard-case recording (TF39.10) can be
  made to.

## TF39.2 — The pure chain, ported (2026-12-20)

`dome_semantic/discovery/`: `proposer`, `placement`, `objects`,
`structure`, `see_through`; numpy and scipy only (the wall test now uses
scipy in place of OpenCV, and takes an occupancy grid, not a `.pgm`).
Placement is the approved one: a sighting is held until a later key scan.

`prototype-new/check_port.py` feeds each stage the same input in both
versions. On `disc3`:

| Stage | Result |
|---|---|
| proposer | same: 4288 candidates over 1009 frames |
| placement | same, to 0.0 m: 2781 placed; 1507 after the last key scan held back |
| association | same: 114 objects, 55 promoted |
| walls | same: 24 of the 55 on a wall |
| see-through | same: 13 of the 55 dropped |

### Found: a robot that stops gets no key scans

slam adds a key scan only after 0.3 m of travel (dome_nav's
`minimum_travel_distance`; `minimum_travel_heading` is 0). So while the
robot stands or turns in place, sightings wait:

| Drive | Longest gap between key scans | After the last key scan |
|---|---|---|
| `disc1` | 33 s | 60 s; robot moved 0.04 m, turned 6° |
| `disc3` | 82 s | 111 s; moved 0.26 m, turned 4° |
| `sun01` | 26 s | 44 s; moved 0.01 m |

On `disc3` that is 1507 of 4288 candidates never placed. Offline, the
correction is held after the last key scan, which is exact for a robot
that has not moved: the correction only absorbs drift while driving.

## TF39.3 — H1 votes as frames arrive (2026-12-20)

**Built: approach A.** A depth frame waits for the next key scan like a
sighting (`placement.HeldView`, `place_ready_views`). At each key scan the
placed sightings join the catalogue, it is settled, and then each placed
frame votes once on every object as it stands (`see_through.add_votes`).
Each object keeps `hit_frames` and `miss_frames`; joined objects add
theirs. Dropped when misses outnumber hits.

**Names:** a frame is a *hit* for an object when the camera saw it there,
a *miss* when it saw through the object's place (formerly *seen* and
*through*; the user's choice).

**A removed object can come back.** Removal is worked out from the counts,
not a deletion: the object keeps its sightings, so its noise does not start
a new object, and it returns if hits catch up.

### Check: `prototype-new/replay_h1.py`

Feeds a recording in time order through the package, against offline H1
(every frame against each object's final place). Objects matched within
0.15 m.

| Approach | `sun01` (offline removes 5) | `disc3` (offline removes 14) |
|---|---|---|
| **A, votes add up** (built) | **5, all 5 shared** | 11, all shared |
| A, settled only at the end | 5, 4 shared | 12, 11 shared |
| **B, frames kept, objects judged again** | 5, all 5 shared | 14, 12 shared |

No listed object is removed by any of them. Placing the sightings held
after `disc3`'s last key scan changes nothing.

### Why A falls short of offline on `disc3`

- **An object that forms late misses earlier frames.** (-0.24, 0.14) is
  born at 374 s: live 15 hits, 5 misses; offline 16 hits, 79 misses.
- **Joining double counts.** Two pieces of one thing in one frame both
  vote; the sums count that frame twice.
- **Association differs live.** Settling at every key scan gives 117
  objects, 53 promoted, against 114 and 55 settled once; B's remaining
  differences come from this, so it belongs to TF39.4.

### Approach B, kept as a possibility

Keep the placed depth frames; for each object cache its verdicts and
recompute them when it moves or grows by more than about 2 cm, or is
joined. Same judgement as offline, and a false object is removed as soon
as it is promoted. Cost: a frame is 461 kB (360 x 640), about 3.3 GB an
hour at 2 frames a second, so it needs a cap (last N minutes, compressed,
or half size, untested). About 100 to 150 lines. Both approaches leave the
same counts on each object, so switching touches only `see_through.py` and
the node's loop. Revisit after the robot runs (TF39.5, TF39.6).

### How quickly objects are promoted, live

Seconds from the start of the recording; the replay above.

| Recording | Object | First sighted | On the map | Promoted |
|---|---|---|---|---|
| `sun01` | fresca can | 2 | 48 | 53 |
| | diet coke can | 65 | 77 | 85 |
| | big box | 122 | 132 | 132 |
| | tape measure | 165 | 167 | 175 |
| | little box | 95 | 96 | 123 |
| | photo box | 72 | 77 | 221 |
| `disc3` | red block | 141 | 146 | 162 |
| | fresca can A | 1 | 18 | 100 |
| | photo box | 203 | 416 | 416 |
| | little box, fresca can B, diet coke can | | | never |

- On the map a few seconds after the first sighting, except while the
  robot stands still (the fresca can waited 46 s for slam's first key scan).
- Promotion waits for a second viewpoint: within about 10 s for half the
  objects, up to 2.5 minutes for the rest.
- **Three `disc3` objects are never promoted live:** the robot stood for
  the last 111 s, so their sightings were never placed (TF39.2's open
  point). Offline found all six.

## TF39.4 first cut — the node on the robot (2026-12-20)

`dome_semantic/discovery_node.py` feeds `discovery/live_chain.py`
(proposer, placement, association, H1 approach A) from `/oak/depth`,
`/oak/depth_small/camera_info`, slam's `/pose` and TF, and publishes
`/semantic/discovered/markers`: grey sighted, green promoted, red removed,
the number in black at 1.2 m over green and red ones. Frames before slam's
first key scan are skipped. **Standing still:** after 10 s without a key
scan the last correction is held to the newest frame and what waits is
placed (`CorrectionTrack.hold`).

**Replays, `LiveChain` in time order:** `sun01` all 6 listed found, 8
removed (a stray copy beside the diet coke can among them); `disc3` all 6
found with the 10 s rule, the little box missed without it. Per frame 50
ms median; up to 1.7 s when a long stop is placed at once.

**Fixed while running it:**
- `/oak/depth` is best effort: subscribe with sensor-data QoS.
- TF on its own node and thread, as `semantic_map_node`: with
  `spin_thread=True` a callback waiting for a transform blocked TF, and
  about 1 frame in 6 was skipped. Afterwards none in the first minute;
  depth arrives 150 ms after its stamp, odometry 28 ms.
- Marker ids clashed with the DELETEALL marker: namespaces `objects`,
  `labels`.
- Labels: black text vanished over dark map cells, so parts of `9 3/60`
  went missing; white plates were rejected; now the number only.
- **The pad stuttered with the node running** (16 zero commands in 15 s,
  gaps to 2.4 s on `/cmd_vel_pad`; `/cmd_vel` copies it exactly). Gone
  with the node stopped: its load delayed `rosbridge`. The node now sets
  nice 10 and one OpenBLAS thread itself (`threadpoolctl`); the user felt
  no stutter at nice 10, not measured.

## TF39.5 — `sun01` replayed through the node (2026-12-21)

**How:** a copy of `sun01` with only `/scan`, `/odom`, `/tf` (slam's
`map → odom` removed), `/tf_static`, `/oak/depth` and
`/oak/depth_small/camera_info`; played at its own speed into a fresh
`async_slam_toolbox_node` (dome_nav's `mapper_params_online_async.yaml`)
and `discovery_node`, both in sim time, on its own local ROS domain beside
the robot's running base stack. The last `DiscoveredObjectArray` was
scored. Scripts were throwaway (session scratchpad), not kept.

**The sheet's frame.** `sessions/sun01_truth_rotated.csv` is not in slam's
`map` frame: it turns the sheet by 162° but reads the sheet's y as the
map's x. In `map` the sheet is forward = x, right = −y, then turned by
the start heading of 162°. A fit of the turn to the node's objects gives
164° to 168° (mean 0.13 m an object), and 162° is used. The offline
scripts work in their own frame, so they were right with the old file.

**Result: all six placed objects found and kept (promoted, not ruled out).**

| Object | # | Off by | Sightings | Viewpoints | Hits/misses |
|---|---|---|---|---|---|
| fresca can | 0 | 0.19 m | 244 | 6 | 236/10 |
| little box | 36 | 0.12 m | 83 | 5 | 91/32 |
| big box | 53 | 0.14 m | 30 | 4 | 49/1 |
| diet coke can | 25 | 0.13 m | 32 | 4 | 31/4 |
| photo box | 16 | 0.16 m | 41 | 5 | 50/14 |
| tape measure | 52 | 0.10 m | 43 | 5 | 45/18 |

| | Offline (H1 after gate) | Node |
|---|---|---|
| Objects | 92 | 88 |
| Ever promoted | 43 | 41 |
| Ruled out: wall / unknown | 16 / — | 16 / 19 |
| Dropped by H1 | 5 | 28 (of all objects, promoted or not) |
| Kept, not on the sheet | 16 | **10** |

The offline column has no unknown-space rule, which came later
(`live1221b`); the two rules together leave 10 extra objects, against 16.
The fresca can's nearest object is a 3-sighting dropped fragment 0.04 m
away; the can itself is #0, as offline (256 sightings, 0.19 m off).

**Time on the Pi** (base stack running beside it): 3391 frames in, 678
used (one in five). Per used frame 50 to 68 ms mean, 92 ms at worst.
Placement at key scans stayed 35 to 270 ms a batch mean as objects grew
to 88. **Placement at a standing-still hold still grows:** about 60 ms at
3 objects, 300 ms at 54, 670 ms at 76, and **about 900 ms at 88**, each
time the 10 s rule fired at the end of the recording. `d928c81` fixed the
key-scan case, not this one. Not yet looked into.

## TF39.7 — The Mac's model server, checked on the Pi (2026-12-21)

**Not the H0 measurement:** that needs the Mac. This run only shows that
the whole path works: `mac_models` on the Pi's CPU (`--device cpu`, a 4 by
4 grid, the `f38-models` venv), `time_h0.py` reading `disc3` over
localhost, two frames.

| Endpoint | Model's time, two frames |
|---|---|
| `/segment` | 17.9 s and 18.4 s (2 and 3 outlines) |
| `/describe` | 5.6 s and 3.0 s (2 and 3 crops) |
| `/nearest_word` | 8.6 s the first time (15 words embedded), then under 1 ms |

- **The round trip adds under 10 ms** on localhost.
- **`/name` without `--vlm`** answers 500 and the client keeps the server
  counted as present.
- The `mlx-vlm` path is untested: it runs only on macOS.

## TF39.7 — on the Mac's Ubuntu VM, CPU only (2026-12-21)

The server on the VM (VMware on the M4 Mac mini, 8 CPUs, PyTorch CPU
build, `--device cpu`, the default 16 by 16 grid), `time_h0.py` on the Pi
over the LAN, the first `disc3` frames (512 by 512 JPEG).

| Endpoint (median, 3 frames) | VM, network on | VM, `HF_HUB_OFFLINE=1` | Pi, direct, same grid |
|---|---|---|---|
| `/segment`, whole frame | 57 s | **52 s** (18 to 21 outlines) | 148 s |
| `/describe`, 8 crops | 52 s | **4.9 s** (about 0.6 s a crop) | 9.5 s |
| `/nearest_word` | 160 s | **under 0.01 s**; 2.9 s the first time | 3.7 s the first time |

- **Online, each SigLIP call waited on huggingface.co** with the CPU
  idle. Offline is now the server's default (`HF_HUB_OFFLINE`, set before
  transformers is imported); the first start needs `HF_HUB_OFFLINE=0`.
- **Whole frames fail H0 on a CPU** by about 50 times (52 s against about
  1 s). Outlining whole frames (H3) needs a GPU: the Mac natively, or an
  NVIDIA box.
- **Crops are cheap even on a CPU:** describing a crop around an object
  the existing pipeline found (the user's suggestion, 2026-12-21) costs
  about 0.6 s on the VM, once per new object.
- Next: the same on the Mac natively (the user wants it, for comparison),
  and crops around the listed `disc3` objects.

## TF39.7 — Roboflow's hosted API as a third host (2026-12-22)

The user's idea: Roboflow's Serverless Cloud API (`serverless.roboflow.com`)
beside the VM and the Mac. Called from the Pi with plain HTTPS and JSON,
no SDK, the key in `ROBOFLOW_API_KEY`. Scripts and outputs are local only,
in `prototypes/proto-4/` and `prototypes/proto-3/roboflow/`.

### What it covers

| Our endpoint | Roboflow | Covered |
|---|---|---|
| `/describe` | CLIP ViT-B/16, `/clip/embed_image`; the caller crops | yes, but CLIP, not SigLIP |
| `/nearest_word` | `/clip/embed_text`, the cosine taken on the Pi | yes |
| `/name` | Qwen3-VL 2B or Florence-2, `/infer/lmm` | yes |
| `/segment`, a boxed object | SAM 2, `/sam2/segment_image` | yes |
| `/segment`, a whole frame | none: SAM 2 and SAM 3 take prompts only | **no** |

### Timing, from the Pi

Round trip, on Roboflow's sample picture (`time_roboflow.py`, 10 warm calls).

| Call | Warm median | 90th percentile |
|---|---|---|
| 15 words, CLIP | 0.18 s | 0.29 s |
| 1 crop, CLIP | 0.13 s | 0.48 s |
| 8 crops, 8 parallel requests | 0.23 s | 0.29 s |
| 8 crops, one request | 0.67 s | 1.06 s |
| Outline a boxed object, SAM 2 tiny | 0.61 s | 0.65 s |
| Name, Qwen3-VL 2B | 0.12 s | 0.20 s |
| Caption, Florence-2 base | 0.36 s | 0.52 s |

- **Every warm call is inside the client's 2 s timeout** and the 1 s rule.
- **CLIP goes cold:** its first call took 7.7 s, 6.7 s, and 8.4 s after 14
  minutes idle. After the same idle, SAM 2, Qwen3-VL and Florence-2
  answered in 0.35 to 0.7 s (one trial). A warm-up CLIP call at startup
  and after a quiet spell is needed, or the first call times out.
- **Repeated requests are not cached:** eight different crops gave the
  same times and different answers.

### Naming the `disc3` objects

`name_disc3.py`: for each of run_h1's objects (the 6 listed, 14 dropped),
one crop from a frame that sighted it, sent to Qwen3-VL, Florence-2 and
CLIP. The user agreed to send `disc3` crops to Roboflow (2026-12-22).

| Listed object | Qwen3-VL | CLIP's nearest word |
|---|---|---|
| Fresca can A | "A can of soda" | can 0.32 |
| Little box | "A box" | box 0.30 |
| Red block | "A brick wall." (it has a brick pattern) | box 0.30 |
| Diet Coke can | "A can." | can 0.32 |
| Photo box | "A box" | bag 0.28, floor 0.28, box 0.28 |
| Fresca can B | "can" | can 0.30 |

- **Five of six named rightly, the sixth fairly,** at 0.10 to 0.21 s a
  name.
- **The crop decides the result.** The first run cropped from any frame,
  through the tracked position, and half the crops missed the object.
  Using only frames that sighted the object, and each sighting's own
  position, fixed all but Fresca can B. Its crop came from a stray flat
  sighting (5 cm tall, at the picture's left edge) grouped with the can;
  leaving out sightings whose height disagrees with the object's fixed it.
  Its sightings all lie within 0.26 m of its centre: association is sound.
- **On bare floor it invents a name** ("A basketball court."). Asked to
  answer "nothing" when nothing is there, it said so on every empty crop
  and "can" on the clear cans, but also "nothing" for both boxes.
- **CLIP words need a phrase:** bare words scored 0.22 to 0.29 for
  everything; "a photo of a {word}" put the right word first, by 0.02 to
  0.04.
- **The measured size in the prompt changed little,** and three times
  brought a paragraph, not a name.
- **Florence-2 answered "unanswerable"** on about half the first run's
  crops.
- **Some dropped objects are real things:** two clear Fresca cans (10,
  12), a can far off (2, 8), a chair wheel (3). Not checked whether the
  cans are the listed ones placed a little off.

### Cost and conditions

- **Credits:** the user's account has 50 a month (user, 2026-12-22). Roboflow's price list:
  CLIP 0.125 credits per 1,000 images, SAM 2 0.3 to 0.5 per 1,000, a
  vision-language model 500 seconds per credit. Today's runs used well
  under one.
- **It needs the internet during a run,** and the crops leave the house.
- **Terms of Service (2026-12-11), sections 4 to 6:** pictures sent for
  inference are Content. Roboflow may store them to run the service; if the
  workspace's data use setting is on, or the Content is public, it may also
  train on them. Research workspaces hold only public projects. Not stated:
  how long such pictures are kept, and whether ones sent outside a project
  count as public. The user is asking, and has decided to use Roboflow.
- **Whole-frame outlining (TF39.8) still needs the Mac.**

### Through the model server

`roboflow_models` on the Pi, called by the robot's client on localhost, on
crops of Roboflow's sample picture:

| Call | Round trip |
|---|---|
| `/describe`, 8 crops | 0.66 s, then 0.33 s |
| `/nearest_word`, 6 new words | 0.41 s |
| `/name`, 4 crops | 0.30 to 0.32 s |

- **All four crops named rightly** (dog, backpack, shorts, floor), and
  CLIP's nearest word agreed on each.
- **The Mac's prompt misleads this model:** it mentions a robot, and a man
  carrying a dog was named "robot". The prompt used here does not.
- **On `disc3` crops:** see TF39.9, below.

## TF39.9 — Naming (2026-12-22)

Colour and depth frames carry the same stamp
and the colour one arrives first (`disc3`, `sun01`), so each candidate is
cut out of its own frame's colour picture, placed by its own position in
that frame; the map plays no part (`discovery/crops.py`). The square is tight around the
box measured for the candidate. An object's best crop is the sharpest, inside
that box, of those whose height and width are within 30% of the object's
usual ones (`discovery/naming.py`). Each promoted object is asked about
once, on a worker thread, and keeps its name for the run.

**The first version's crops were poor (the user, 2026-12-22).** A cylinder
as wide as the object's largest side, plus slack and a 40% margin, made a can
a fifth of its picture; sharpness over the whole square favoured busy
backgrounds; and slivers of big things were chosen. The three changes above
fix those.

**`disc3` through the package, as live** (`prototypes/proto-4/replay_crops.py`,
local only; one frame in five, the standing-still rule on, the saved map
judging the objects), before the wall fix below: 15 objects promoted at the
end, 12 with a crop to send. Five of the six listed objects are among them and plain to see: Fresca can A,
little box, red block, Diet Coke can, photo box. **Fresca can B is not among
the 15**: ruled out as a wall (below). The rest are furniture and wall. Cropping takes
5 ms a frame (median), 13 ms at worst; 2,097 crops, 22 MB, were held at the end.
Pictures, from after the fix: `process/07-runs/disc3-crops/crops.png`.

**The node, against a fake camera and a fake model server** on a ROS domain
of its own: one box, one promoted object, one request, and the name on
`/semantic/discovered` 1.5 s after promotion. It found one bug the unit tests
had missed (rclpy refuses a built-in as a callback), now fixed and tested.

**Why Fresca can B was lost.** It was found (object 63: 119 sightings, 149
hits, 2 misses) and then ruled out as "wall". It stood about 0.2 m from the
end of the standing record covers, and association joined the two: 55
sightings are the can's height, the other 64 mostly the covers (median 0.32 m
tall). They pulled the centre to 0.13 m from the covers' cells, inside the
0.15 m reach; the can's own sightings centre 0.19 m away.

**Fixed:** the map judges an object where the sightings whose height is
within 30% of the object's are centred, if there are at least 5 of them
(`TrackedObject.usual_height_xy_m`); otherwise at its centre, as before. The
merge itself stays, and so does the published position. Both recordings
replayed as above, old rule against new, over promoted objects not dropped:

| | Objects | Verdicts changed |
|---|---|---|
| `disc3` | 42 | 4: can B (63) kept; 28, a stretch by a wall, now kept; 38, not a listed object, now ruled out; 18 "unknown" to "wall", out either way |
| `sun01` | 36 | none |

`disc3` ends with 16 objects, 14 with a crop, all six listed ones among them.
Judging 118 objects takes 11 ms.

**Real names, one photo an object** (the 12 from before the fix; the user
agreed to send them): 0.21 to 0.29 s each.

| # | What it is | Name |
|---|---|---|
| 0 | Fresca can A | can |
| 41 | Diet Coke can | can |
| 57 | photo box | box |
| 25 | little box | block |
| 40 | red block, brick pattern | **wall** |
| 132 | pile on a shelf | box |
| 47, 105, 45, 90 | furniture, background | desk, shoji screen, shelves, cables |
| 33 | edge of a black box, chair behind | chair; the description adds a person who is not there |
| 8 | dark corner | **tool**, invented |

The model always names something, so a name is no evidence of an object.

**Cold start.** On the first try the first photo passed the client's 2 s
limit, and the 30 s absence window then refused the other 11; seconds later
all 12 were answered. `RoboflowModels.wake` now calls the naming model too,
with a blank picture, before serving. Run for real, CLIP took 12.2 s and the
naming model 0.8 s, so this time it was not cold: how long a cold one takes
is still not measured.

## TF39.12 — Measuring accuracy (2026-12-23)

**Built:**

- `discovery/run_record.py`: with the node's `run_folder` param (launch:
  `--run_folder`), the run's folder gets `objects.json` at every report
  (10 s), and each crop sent with its answer (`crops/`, `names.jsonl`).
- `discovery/scoring.py`: an object list against a sheet. Per sheet row:
  kept, or what removed it; duplicates; the name's verdict. Then the kept
  objects that match no row.
- `prototypes/proto-5/replay_run.py` (local only): a recording through
  `LiveChain` as live, one frame in five, the saved map judging, written as
  a run folder. 1 to 2 minutes a recording on the Pi.

**Checked** on a made-up list of five objects and four rows, worked out by
hand: a duplicate, a wall, a missing one, an acceptable name and a false
object all came out as expected. Its test is for TF39.11.

### Baseline: today's code on the three runs with a sheet

    python3 -m dome_semantic.discovery.scoring process/07-runs/<run> \
        process/07-runs/<run>/sheet.csv [--start_heading_deg 162]   # sun01 only

`room2` takes the start pose too (`--start_right_m`, `--start_forward_m`);
its command is in `process/07-runs/room2/results.md`.

| Run | Listed | Kept | Missed | Duplicates | Kept, on no row |
|---|---|---|---|---|---|
| `disc3-baseline` (replay) | 6 | 6 | 0 | 0 | 10 |
| `sun01-baseline` (replay) | 6 | 5 | big box: "wall" | diet coke can (28, 19) | 10 |
| `name01` (live, its own list) | 5 | 4 | big box: "wall" | 0 | not scored |

- **The big box is lost to the wall rule in two runs of three.** On `sun01`
  the node's replay (TF39.5) kept it against slam's live map; against the
  saved map it is ruled out.
- **"On no row" is not yet "false":** these sheets list only the placed
  objects, so furniture counts too. The new recording's sheet lists the
  fixed things; `name01` has none, so that column is not scored for it.
- **Names:** `name01` 3 right, 1 acceptable ("block" for the little box).
  The two replays sent nothing.
- **`disc3`'s objects lie 0.13 to 0.24 m from their sheet spots,** close to
  the 0.25 m match radius. The spots are grid points the objects were set
  near by hand, so the sheet is the likelier source than the map.

### The second room, `room2` (2026-12-23)

Carpet, four free-standing objects not used before, no hard cases. All in
`process/07-runs/room2/results.md`.

| Run | Listed | Kept | Names of the kept | Kept, on no row |
|---|---|---|---|---|
| `room2` (live) | 4 | 4 | 1 right, 1 acceptable, 2 wrong | 14 |
| `room2` (replay) | 4 | 4 | none sent | 15 |

- **Of the 14, five are not objects** (the user, crop by crop): three
  pieces of furniture, a rug's edge and bare carpet. Five are furniture
  legs, which the user counts as real things.
- **A post is a thing, by its footprint** (the user). The sheet's post was
  wrongly ruled "unknown": TF39.14.
- **Qwen3.5 2B on the same crops:** 3 right of 4. Now the server's model.
- **Asking for a name later saves little** on three live logs: not built.

## TF39.14 — Posts and the unknown-space rule (2026-12-23)

**The rule.** Unknown cells that touch by a side form patches. A patch that
does not reach the grid's edge and is no larger than a square of
`min_structure_m` (0.16 m²) rules nothing out. The limit is the wall rule's
own length, so no number was added.

**What it rests on.** The never-seen patch under every object ruled
"unknown", on the four recordings: the post's is closed and 0.01 m²; spots
behind walls lie in patches of 9 m² and more that reach the edge.

**The four recordings replayed, before and after:**

| Recording | Listed kept | Objects whose status changed |
|---|---|---|
| `hard01` | 6 of 10, as before | #62, the room's column: unknown to kept |
| `room2` | 4 of 4, as before | #55, the post: unknown to kept |
| `disc3` | 6 of 6, as before | #38: unknown to kept; taken to be the same column, not checked |
| `sun01` | 5 of 6, as before | #10, #81: unknown to wall, so still not kept |

Tests: a hollow square the size of a post keeps an object at its centre; a
hollow outline 0.8 m across still rules one out.

## TF39.15 — Footprints (2026-12-23)

Measured on `room2`, by a script in the scratchpad: for each object, the
median of its sightings' width across the view and depth along it.

| What the user judged | Width across the view | Height |
|---|---|---|
| not objects: folding legs, wicker piece, chair | 0.12, 0.22, 0.14 m | 0.46, 0.45, 0.53 m |
| legs, real things (five) | 0.12 to 0.28 m | 0.25 to 0.51 m |
| the two posts | 0.11, 0.12 m | 0.30, 0.35 m |
| listed objects (four) | 0.05 to 0.11 m | 0.07 to 0.17 m |

- **Furniture and legs measure the same.** Discovery sees what stands on the
  floor, and of a chair that is its legs. The verdict "not an object" came
  from the crop, which shows the whole chair.
- **Nothing was added to the package.** A footprint field would not carry
  the rule it was wanted for.
- Depth along the view is 0.02 to 0.05 m for nearly everything: only the
  near side is seen.

## TF39.16 — Joining copies (2026-12-23)

**Distance and height do not work.** On `hard01` the roll of tape's copies
lie 0.24 and 0.33 m from it; the tape dispenser, a different thing of the
same height, lies 0.36 m from it.

**Frames that saw both** (a scratchpad script: for each pair of kept
objects under 0.6 m apart, the depth frames with a sighting of each):

| Pair on `hard01` | Apart | Frames with both |
|---|---|---|
| dispenser #4 and roll #17: two things | 0.36 m | 12 |
| roll #17 and #51: one thing | 0.24 m | 1 |
| dispenser #4 and #51 | 0.25 m | 1 |
| roll #17 and #13, called a copy in `hard01/results.md` | 0.33 m | 8 |

- **Two things are seen together; a copy is not.** That holds for the one
  pair known to be a copy.
- **Not built.** #51 lies between the dispenser and the roll and is never
  seen with either, so joining it would join those two. And #13, seen with
  the roll in 8 frames, is then not a copy but something else beside it.
- **Needed:** a recording where the copies are known.

## TF39.13 — Which crop, and two views (2026-12-23)

Qwen3.5 2B, the usual prompt, on the kept objects of `hard01` and `room2`
replayed with colour; crops chosen at the end of the recording. Three ways:

- **today:** the sharpest usable crop;
- **by size:** the crop showing the object largest, among those at least
  half as sharp as the sharpest;
- **two views:** the by-size crop and the largest sharp crop taken from at
  least 0.5 m away, side by side in one picture, the prompt saying both
  show the same object.

| Object | Today | By size | Two views |
|---|---|---|---|
| `room2` nesting doll | matryoshka doll | matryoshka doll | matryoshka doll |
| `room2` roll of tape | cable | white ceramic bowl | **tape** |
| `room2` white box | sink | concrete block | white block |
| `room2` squishy doll | statue | statue | **small Buddha figurine** |
| `hard01` Fresca can | beer can | can | beer can |
| `hard01` small box | box | wooden tea box | box |
| `hard01` photo box | box | box | box |
| `hard01` tape dispenser | tape dispenser | **baseboard** | tape dispenser |
| `hard01` Diet Coke can | Diet Coke can | Diet Coke can | no second view |
| `hard01` roll of tape | tape | tape | no second view |

- **The sharpest crop is the smallest view.** In 24 of 29 kept objects a
  larger sharp crop exists; the tape's sharpest is 43 pixels across, and
  shows a cable.
- **By size names no better:** one name better (can), one worse
  (baseboard). Not built; the change was written and taken back.
- **Two views:** better on 3 of 7, worse on none. The tape was named from a
  pair whose second picture shows the cable.
- **Two views is built** (the user's go, 2026-12-23). At promotion an
  object often has no second view 0.5 m away (3 of the 10 above had none
  even at the end), so an object named from one crop is asked about once
  more when it has two: at most two requests an object.
- Ten objects, one judge (Claude), crops chosen with the whole recording
  in hand: a live run would choose earlier and worse.

### Two views, built and replayed (2026-12-23)

`room2` and `hard01` replayed through the model server with the new code,
names asked at the end of the recording:

| Recording | Requests | With two views | Errors | Listed objects kept and named |
|---|---|---|---|---|
| `room2` | 15 | 7 | 0 | matryoshka doll, tape, white block, small Buddha figurine |
| `hard01` | 14 | 4 | 0 | box, box, tape dispenser, tape, Diet Coke can, beer can (the Fresca can) |

- **The names are those of the trial above,** so the pieces fit together:
  the pair choice, the second picture through client and server, the
  side-by-side prompt.
- **The scorer counts four of these as wrong** ("white block", "small
  Buddha figurine", "Diet Coke can", "beer can"): it matches a sheet's
  names exactly. The sheets have not been widened for them.
- **Not shown:** a live run, where the first name comes at promotion and
  the second request follows; and how often a live object gets two views.

## TF39.17 — At most 1,500 readings a window (2026-12-29)

`sun01` replayed through the package on the Pi, one frame in five, no
filter and no names, the base stack running beside it; once with
`max_readings` at 1,500 and once with no cap.

| Measure | No cap | 1,500 |
|---|---|---|
| Placement batches | 62 | 62 |
| Mean time a batch | 133 ms | 65 ms |
| Slowest batch | 429 ms | 166 ms |
| Placement, whole run | 8.2 s | 4.0 s |
| Objects at the end | 90 | 90 |

- **No object's status changes:** 36 promoted, 28 candidates, 26 dropped,
  both ways.
- **6 of 90 objects differ by one vote** (a hit more and a miss fewer, or
  the reverse); none is near its verdict's line.
- The slowest batches placed 21 frames on 73 to 89 objects.
- **Not measured:** the 900 ms hold at 88 objects of TF39.5 was on the
  node, which this replay does not run; no live run with the cap yet.

## TF39.12 — The hard cases in the second room: `room2hard` (2026-12-29)

Live with `dm discover`, 12 minutes, the object filter, the choice of
views and the reading cap on; then the bag replayed through the package
with the filter, no names. 12 listed things, given by the user by voice;
the room's other things were not listed. Local write-up:
`process/07-runs/room2hard/results.md`.

| Measure | Live | Replayed |
|---|---|---|
| Listed kept, of 12 | 6 | 8 |
| Sharing an object | 1 | 1 |
| Dropped | 2 | 0 |
| Candidate only | 1 | 0 |
| Nothing there | 2 | 3 |
| Promoted on no row | 2 | 1 |

- **Missed both ways:** a glass paperweight, a book leaning against a
  wall, a little statue.
- **Kept on the replay only:** a wooden box about 7 cm high, a tape
  dispenser. Not looked into.
- **A can touching a brick is one object,** named "brick"; the user wants
  two. The brick was taken away half way and the object stayed, since
  the can did.
- **Names of the 6 kept live:** 2 right, 1 acceptable, 3 wrong
  ("wheelchair" for a tape measure, "toy" for a box with a toy behind
  it, "brick").
- **No named promoted object is a wall, a leg or empty floor.** One
  promoted object live has no crop and is not identified.
- The robot started on a mark; the things in line ahead read 0.12 m to
  the right of the sheet.


## TF39.12 — Why `room2hard` live kept fewer than its replay (2026-12-30)

**The frames used, and nothing else.** The node uses one depth image in
five. Live used images mostly 0.1 s later than the replay did. The bag
replayed on the frames live used gives the live result exactly: the same
6 kept, 2 dropped, 1 candidate and 2 promoted on no row, with the same
object numbers.

| Replay | Listed kept, of 12 |
|---|---|
| Every fifth frame from the bag's start (2026-12-29) | 8 |
| Without the 52 s before the live node started | 8 |
| No colour image where live had none | 8 |
| slam's poses as believed at the time (the bag's TF) | 8 |
| The frames live used | 6 |
| All four | 6 |
| Live | 6 |

### One frame in five, at each of the five offsets

| Listed thing | 0 | 1 | 2 | 3 | 4 | Kept, of 5 |
|---|---|---|---|---|---|---|
| Photo box | kept | kept | kept | kept | kept | 5 |
| Squishy doll | kept | kept | kept | kept | kept | 5 |
| Nesting wooden dolls | kept | kept | kept | kept | kept | 5 |
| Tape measure | kept | kept | kept | kept | kept | 5 |
| Can by the chair | kept | candidate | kept | kept | kept | 4 |
| Tape dispenser | kept | candidate | kept | kept | candidate | 3 |
| Can next to the brick | kept | kept | wall | candidate | wall | 2 |
| Little wooden box | kept | dropped | kept | dropped | dropped | 2 |
| Red brick | shared | shared | wall | wall | wall | 0 |
| Yellow glass thing | none | dropped | none | dropped | none | 0 |
| Book against the wall | none | none | none | wall | none | 0 |
| Little statue | none | none | none | wall | none | 0 |
| **Kept** | **8** | **5** | **7** | **6** | **5** | |
| Promoted on no row | 1 | 2 | 1 | 1 | 3 | |

- **One score on this recording is good to about 2 of 12.** A change is
  to be scored at all five offsets.
- The wooden box is seen through about as often as it is seen (29 hits
  to 20 misses at offset 0; 19 to 24 live). The tape dispenser sits at
  the two-viewpoint line.

### One frame in three, at each of the three offsets

| Measure | 0 | 1 | 2 | One in five, range |
|---|---|---|---|---|
| Listed kept, of 12 | 7 | 8 | 7 | 5 to 8 |
| Promoted on no row | 2 | 3 | 3 | 1 to 3 |
| Frames used | 2,535 | 2,535 | 2,534 | 1,521 |

- **Steadier and a little higher** (mean 7.3 against 6.2). The tape
  dispenser and the can by the chair are kept at all three; the wooden
  box at two (32 hits to 34 misses where dropped); the can with the
  brick is still a wall at one.
- **More promoted on no row** (mean 2.7 against 1.6): the white box and
  the unknown thing at (1.4, 0.5) more often, and a second object beside
  the tape dispenser at two offsets.
- **Cost:** the time is the frame's, about the same each (the classifier
  and its tiles); placement is under 1% of it. Live, alone, a frame took
  170 to 200 ms mean and up to 500 ms. At one in five that is about 40%
  of a core; at one in three about 65%, with the slowest frames longer
  than the 300 ms between them.
- Not timed live at one in three. The replays ran four at once, so their
  own times (285 ms a frame) are not the node's.
- Script: `prototypes/proto-6/replay_variants.py` (local, gitignored).

## TF39.11 — The tests, audited against the steps (2026-12-30)

Each step's named test, and what stands for it in `test/`.

| Step | Test the step names | In `test/` |
|---|---|---|
| TF39.2 | The ported pipeline equals the prototypes on `disc3` | A check on a recording (`check_port.py`), not a test. Its parts: see the gaps below |
| TF39.3 | Fed `sun01`, the five removed offline are removed | A replay, not a test. **No test drops or restores an object** |
| TF39.4 | One box before a fake robot gives one object at the box | `test_label_free_discovery_pipeline.py`, through the pipeline, not ROS; the node's switches and shutdown in two more files |
| TF39.7 | The client against a fake server: requests, timeouts, carrying on | `test_model_service.py` (14), `test_roboflow_models.py` (11) |
| TF39.9, TF39.13 | Names; two views | `test_discovery_naming.py` (19). Voting and the CLIP check are not built, so no test is owed |
| TF39.12 | The scorer on a made-up list and sheet | `test_discovery_scoring.py` (14, D49); the run record (6) |
| TF39.14 | A hollow square the size of a post keeps its object | `test_discovery_parts.py` |
| TF39.17 | A window over the cap is sampled; verdicts unchanged | `test_see_through.py` |

**Four behaviours have no test of their own.** Each is reached only
through the one-box test, which cannot fail on them:

- **Dropping and restoring (TF39.3):** an object is dropped when the
  frames that see past it outnumber those that see it, and restored when
  they catch up. This is also the demo's last line, an object taken away
  disappearing.
- **Placement (TF39.1, TF39.2):** a sighting is placed with the
  correction of the key scans round it, and after `idle_s` with none, as
  when the robot stands still.
- **Joining and keeping apart:** two sightings of one thing become one
  object and two things apart stay two; two objects that grow together
  are joined.
- **The proposer's cuts:** the floor cut, the range band and the
  smallest size, each on a made-up depth image.

**Written (2026-12-30, D76):** `test_discovery_catalogue.py` (13:
placement, joining, the gate, when an object is dropped) and 12 more in
`test_label_free_discovery_pipeline.py` (a box taken away is dropped and
restored when seen again; a standing robot places what it holds after
`idle_s`; each cut of the proposer). Each of seven faults put into the
code one at a time (the drop rule, the miss count, the correction's time,
the joined votes, the gate's width, the idle wait, the left band) failed
a test. Not covered: the proposer's right and top edge cuts, and a
cluster that does not reach the floor.
