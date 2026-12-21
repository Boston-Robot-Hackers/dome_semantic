# Current status

See `process/02-doc/history.md` for completed work and
`process/02-doc/notes.md` for hardware state, the robot run procedure,
commands and gotchas.

## Open

### Status when we left off (2026-12-21, late morning, at the robot)

- **F39 TF39.4, first live run that worked** (`live1221`, about 100 s):
  frames 20 in 100 used at 50 to 60 ms, 25 objects, 4 promoted, 6
  dropped. The node's log is on the pi,
  `~/.ros/log/python3_20975_1797867451208.log`. Not yet judged against
  what stood on the floor: the user could not tell which cylinder had
  which number.
- **In hand:** markers made paler and more see-through (`c870232`,
  pushed). On the pi: pull, `colcon build --packages-select
  dome_semantic`, restart only `discovery_node` (slam and the camera stay
  up), drive again, and say what is on the floor so the log can be read
  against it.
- **Three findings from the log, none acted on:**
  - Only 5 key scans came; the 10 s standing-still rule did most of the
    placing. If the robot was turning or creeping then, those sightings
    were placed with an old correction.
  - Placement time grew from about 120 ms to 789 ms a batch as objects
    accumulated. Guess, not measured: `size_m` is a median over all
    sightings, recomputed on every comparison.
  - Object #16 was promoted while dropped (2 hits, 30 misses). Whether a
    dropped object may be promoted needs a rule.
- **The first try failed for want of odometry:** gendrv (the ESP32) was
  not up, so there was no `odom` frame, slam published no `map`, and
  Nav2's planner failed to activate. Restarting `dome-base`, or pulsing
  the ESP32's reset line over `/dev/esp32` with the base stopped, brought
  it back (which of the two, not recorded).
- **Then TF39.4 proper**, unchanged: the wall test in the live chain, the
  message (every object with status and counts), the launch unit, tests.
- **Explainers (`process/06-algorithms/`)**: the guide
  (`.claude/algorithm.md`) took the user's feedback: defined terms
  capitalized, American spelling, every data structure a table with each
  field's kind, code font for code names, "Tunable constants", every
  stated reason checked with a worked example. All four docs regenerated
  under it and checked against `0ad70bb`; the user has not read them yet.
  A can/cup-tracker explainer was proposed and put off.
- **Commands for the user:** each alone on a line, with `# pi` or `# vm`.
- **Run, until dome2 F26 (`dm discover`):** `bl dome2 explore.launch.py
  --map_name <new> --explorer False --goals person`; `bl dome_vision_ros
  robot.launch.py --detection false`; check slam is active; `ros2 run
  dome_semantic discovery_node`. Rebuild `dome_vision_ros dome_semantic`
  first.
- **One chain per run (user, 2026-12-20):** discovery or can/cup, never
  both. Filed dome_vision F74 (detection off switch, built) and dome2 F26
  (`dm discover`, not built).
- **The pad stutter is not discovery:** `/joy` dropouts were logged at
  20:30 before discovery started (dome_pad I02).

### Next

**Approved to start: TF39.4 only.** The order across DOME packages is
dome2's `stack/backlog-rank.md`; `make -C ~/ros2_ws/src/dome2 backlog`.

**Approved**

- **TF39.4**, in progress: see the status above.

**Ready, not approved**

- **TF33.8** Parts B and C, **TF33.9** (Pi CPU), **TF33.10** (docs).

**Waiting on something**

- **dome2 F26** `dm discover`: waits on TF39.4's launch unit.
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
- **`dome_nav`**: Nav2's controller_server lost its heartbeat (4 s) at
  20:44 on 2026-12-20 and Nav2 shut down; seen once, not filed.

### Loose ends elsewhere

- **`dome_vision` F71 code landed** (`717a6d4`, old tracker deleted), but
  its feature file is still in `notdone/` with `Done: no`. Close it there.
