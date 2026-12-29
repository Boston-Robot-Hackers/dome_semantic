# Current status

See `process/02-doc/history.md` for completed work and
`process/02-doc/notes.md` for hardware state, the robot run procedure,
commands and gotchas.

## Open

### Status when we left off (2026-12-23)

- **Built this session, none of it run live:** the unknown-space rule
  spares a post (TF39.14); naming with Qwen3.5 2B; two views of an object
  in one naming request, at most two requests an object (TF39.13 in
  part); the scorer takes the start pose. Rebuild `dome_semantic` before
  the next run. Numbers: `TF39-results.md`.
- **`room2` scored:** 4 of 4 free-standing objects kept, live and
  replayed; 14 others kept, of which the user judged 5 not objects, 5
  table legs, 2 one black thing, 1 a post. Local write-up:
  `process/07-runs/room2/results.md`.
- **Tried, not built:** footprints (TF39.15), joining copies (TF39.16;
  waits on a recording with known copies), asking for names later, the
  largest crop alone.
- **F42 closed, not kept (2026-12-28):** clarity scores from a ring round
  each candidate do not tell placed objects from legs and chairs. What it
  found for F39: at furniture the proposer's candidates are mostly
  fragments, and the kept object is a mix of them. `TF42-results.md`.
- **The user's view (2026-12-23):** a table is not an object, a table leg
  could be; a post is like a leg, and the footprint is what tells both
  from a wall.
- **`process/07-runs/` and `prototypes/` are gitignored,** local only.
- **Explainers (F44, 2026-12-29):** four, one per `discovery/` subpackage,
  plus the overview. Their `checked` commit is still to be filled in.
- **Questions for the user:** is "statue", "white block" or "small Buddha
  figurine" acceptable on the `room2` sheet; "beer can" for the Fresca
  can; is the black thing one object or two, and what; is "table"
  acceptable for a table leg; the `room2` start pose is my fit (heading
  14.5°, right −0.35 m, forward −0.24 m), not confirmed.
- **Waiting on the user:** revoke the Roboflow key pasted in chat on
  2026-12-22 (it starts `ljyghv`); the one in `~/.bashrc` is the one in
  use.
- **Standing-still slowdown: diagnosed, fix waiting on the user's go:**
  `max_readings` in `SeeThroughTuning`, sampling at most 1,500 pixels a
  patch (290 to 112 ms a batch on `sun01`, statuses unchanged).
- **Run, until dome2 F26 (`dm discover`):** `bl dome2 explore.launch.py
  --map_name <new> --explorer False --goals person`; `bl dome_vision_ros
  robot.launch.py --detection false`; check slam is active; `python3 -m
  dome_semantic.model_service.roboflow_models`; `bl dome_semantic
  robot.launch.py --unit discovery --model_server_url
  http://127.0.0.1:8765`. One pipeline per run: discovery or can/cup.
  A live run may send its photos to Roboflow (user, 2026-12-22).
- **Commands for the user:** each alone on a line, with `# pi` or `# vm`.

### Next

**Approved to start: TF39.12 only** (user, 2026-12-23). Left in it: the
hard cases recorded in the second room, the robot starting on a mark; then
a live run with the rules above. Voting on names and the CLIP check
(TF39.13) are proposed, not approved. TF39.8 (whole frames) is on hold.
The order across DOME packages is dome2's `stack/backlog-rank.md`; `make
-C ~/ros2_ws/src/dome2 backlog`.

**F44 (package layout), approved and built 2026-12-29:** the code is in
subpackages and the explainers are four. Left: **TF44.7**, the full suite
on a machine with ROS (8 test files cannot be imported on the Mac), then
close. Rebuild `dome_semantic` before the next run: the entry points
moved to `dome_semantic.ros`.

**Ready, not approved**

- **TF33.8** Parts B and C, **TF33.9** (Pi
  CPU), **TF33.10** (docs).

**Waiting on something**

- **dome2 F26** `dm discover`: TF39.4's launch unit now exists; F26 can go
  ahead in dome2.
- **TF33.7** (fake detection producer): deferred; only if hardware stays
  unavailable. Its design was never committed.

### Decisions pending

- **TF39.9 (from TF39.7):** the 2 s timeout and 30 s absence window; the broad `except
  Exception` in `server.py` (the style guide forbids it).
- **Can/cup detection is deprecated (user, 2026-12-28):** no new work on
  it. The code stays (`dm semantic`, the detector, F33's tracker); no
  removal feature. F33's open steps are not to be taken up.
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
- Literate docs are deprecated (user, 2026-12-23); the explainers in
  `process/06-algorithms/` replace them. See `notes.md`.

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
