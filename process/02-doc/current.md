# Current status

See `process/02-doc/history.md` for completed work and
`process/02-doc/notes.md` for hardware state, the robot run procedure,
commands and gotchas.

## Open

### Status when we left off (2026-12-21, evening)

- **Standing-still slowdown, diagnosed, not fixed.** Not a separate
  path: a standing-still batch just holds 21 frames (10 s). 75 to 90% of a
  placement is H1's votes; an object in view costs 1.1 ms a frame because
  its whole pixel patch (median 5,400, up to 133,000 pixels) is turned into
  points. Sampling each patch to at most 1,500 pixels (offline, `sun01`):
  every object's final status identical, 35 of 4,434 votes differ, votes
  6.0 s to 1.3 s, a batch at 81 objects 290 to 112 ms. **Proposed, waiting
  on the user's go:** `max_readings` in `SeeThroughTuning`, sampling in
  `see_through.pixel_points_in_map`, a regression test, a node replay of
  `sun01`. Then `settle`/`catalogue.add` (about 60 ms a batch) is left.
- **TF39.7 in progress, on branch `worktree-agent-a0e7e7fae46f4c3bc`**
  (pushed, not merged): server, client, tests, `time_h0.py`, built by a
  teammate. On the VM (CPU, `HF_HUB_OFFLINE=1`): whole frame 52 s, 8 crops
  4.9 s; H0 (about 1 s a whole frame) fails on a CPU. The VM was first slowed
  by huggingface.co lookups on every SigLIP call; offline is now the
  server's default. **Next:** the same on the Mac natively (the user wants
  it), and crops around the listed `disc3` objects (the user's idea: name
  what the existing pipeline finds, not whole frames). The server is
  installed on the VM in `~/h0`, venv `~/venvs/model-server`.
- **Decisions open on TF39.7:** the `/name` model (Qwen2.5-VL 3B 4-bit
  suggested); the 2 s timeout and 30 s absence window; the broad `except
  Exception` in `server.py` (the style guide forbids it); a non-Mac (CUDA)
  runtime for naming, if the Mac is not always there.
- **TF39.5 done** (`sun01` through the node: all six found and kept).
- **TF39.4 is done.** `discovery_node` runs live with markers, telemetry,
  the wall rule and the unknown-space rule; it publishes
  `DiscoveredObjectArray` on `/semantic/discovered` (every object with its
  status and counts); `robot.launch.py --unit discovery` starts it. On the
  robot the message and the markers agreed on all 28 objects. The node was
  split (`discovery_messages`, `discovery.telemetry`), and tests cover the
  chain through `LiveChain`, not yet through ROS.
- **Three live runs, written up in `process/07-runs/`:**
  - `live1221`: the first that worked; not judged against the floor.
  - `live1221b`: before the map rules. 19 promoted: the three real
    objects, a pillar, and walls. The wall test, run offline on its map,
    removed the walls but kept 31, 32, 39 just behind the wall line; that
    gave the unknown-space rule.
  - `live1221c`: both rules on, about 4 minutes. 84 objects, 9 kept.
    Every placed object was kept; also kept: the pillar, two that may be a
    heater, and #30, which is nothing yet strong (19 sightings, 3
    viewpoints, 0 misses), not explained.
- **Placement slowing as objects pile up: fixed** (`d928c81`, after
  `live1221c`, where a batch reached 1.2 s at 84 objects). Not yet
  measured live since the fix.
- **A dropped object may be promoted (user, 2026-12-21).** The code
  already allowed it: the status shows the map's verdict, then dropped,
  then promoted. Recorded in TF39.4.
- **Nav2's `controller_server` lost its heartbeat** and Nav2 shut down
  again at 10:57:18 (second time; after discovery had stopped). Not filed.
- **Explainers (`process/06-algorithms/`)**: regenerated under
  `.claude/algorithm.md`; the user has not read them yet. A can/cup-tracker
  explainer was proposed and put off.
- **Commands for the user:** each alone on a line, with `# pi` or `# vm`.
- **Run, until dome2 F26 (`dm discover`):** `bl dome2 explore.launch.py
  --map_name <new> --explorer False --goals person`; `bl dome_vision_ros
  robot.launch.py --detection false`; check slam is active; `bl
  dome_semantic robot.launch.py --unit discovery`. Rebuild
  `dome_vision_ros dome_semantic` first.
- **One chain per run (user, 2026-12-20):** discovery or can/cup, never
  both.
- **The pad stutter is not discovery:** the pad's brief releases jerk the
  robot (`7988c11`, dome_pad I02).

### Next

**Approved: TF39.7 (the user asked for it).** The order across DOME packages is
dome2's `stack/backlog-rank.md`; `make -C ~/ros2_ws/src/dome2 backlog`.

**Done today:** TF39.5, `sun01` replayed through the node: all six placed
objects found and kept, 10 others kept (16 offline), 50 to 68 ms a used
frame (`TF39-results.md`). Found: the standing-still placement still grows
to about 900 ms at 88 objects; `sun01_truth_rotated.csv` is not in
slam's `map` frame.

**Waiting on the user:** pruning `prototype-new/` as TF39.5 says.

**Ready, not approved**

- **TF39.6** (the live demo), **TF33.8** Parts B and C, **TF33.9** (Pi
  CPU), **TF33.10** (docs).

**Waiting on something**

- **dome2 F26** `dm discover`: TF39.4's launch unit now exists; F26 can go
  ahead in dome2.
- **TF33.7** (fake detection producer): deferred; only if hardware stays
  unavailable. Its design was never committed.

### Decisions pending

- **Can/cup chain vs open-ended (2026-12-20, user):** likely go with
  open-ended (F39) if it works, the can/cup recognizer being too limited.
  Both kept for now; F33's open steps get little effort unless they serve
  F39.
- **The system-explainer prompt** (`.claude/algorithm.md`): accepted for
  now (2026-12-19), kept local to this repo; not proposed for the j3 kit.
- **Delete the abandoned `disc2` bag and map**, or keep them.

- **`dome_vision` F70** (image world IDs from the semantic map): drafted,
  not approved.

### Chores

- Make RViz markers visible at map zoom; rename `/targets/*` topics to
  `/semantic/*`. Both proposed in `process/04-tasks/chores.md`.
- Add `Date Created` to the done F33–F36 / TF33–TF36 files (kit rule:
  header changes apply retroactively), dated from git history.
- Adapt the kit's `uv`-based hook and `/checkpoint` to this repo, or
  install `uv` (not yet decided).
- `associate.py`'s comment on "nearest in gates" says the opposite of the
  code (the larger object wins a tie).
- Literate docs stale: `06`, `08`, `10`, `12`; `/literate` when wanted.

### Open issues

- **I01**: range noise makes duplicate targets along one line of sight
  (2026-11-17, two cans at ~5 m became five targets). Waits on
  `dome_vision` I04.

### Open issues, in other packages

- **`dome_vision`** I04 (depth error on small objects at ~2 m, recurred at
  ~5 m on 2026-11-17), I05
  (can/cup double label, steady false cups).
- **`dome_nav`** I13 (real params not migrated to Kilted: `/cmd_vel` type
  mismatch, `bt_navigator` crash). **Nav2 navigation is down** until fixed;
  teleop works. The issue file is still uncommitted there.
- **`dome2`** I01 (odometry drift), I02 (10 s EKF stall; Wi-Fi band),
  I05 (`docking_server` and a keyboard teleop publish straight to
  `/cmd_vel`, bypassing `twist_mux`).
- **`dome_pad`** I02 (pad commands arrive late on 2.4 GHz, robot jerks).
  Fix for the user at the robot: pin the 5 GHz access point's `bssid`
  (`f0:21:e0:5f:c2:86`) in netplan.
- **`dome_nav`**: Nav2's controller_server lost its heartbeat (4 s) and
  Nav2 shut down: 20:44 on 2026-12-20 and 10:57 on 2026-12-21. Not filed.

### Loose ends elsewhere

- **`dome_vision` F71 code landed** (`717a6d4`, old tracker deleted), but
  its feature file is still in `notdone/` with `Done: no`. Close it there.
