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
