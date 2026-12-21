# Current status

See `process/02-doc/history.md` for completed work and
`process/02-doc/notes.md` for hardware state, the robot run procedure,
commands and gotchas.

## Open

### Status when we left off (2026-12-20, evening)

- **F39 TF39.4 first cut, committed at this checkpoint:** `discovery_node`
  with markers, stable object ids (labels `id hits/misses`), and telemetry
  in its log: a 10 s summary (frames used and why the rest were not, key
  scans, placements, decisions, timings, catalogue) and one line per
  decision (new, joined, promoted, dropped, restored). Replay of `sun01`:
  98 new, 8 joined, 44 promoted, 36 dropped, 9 restored.
- **Why the last live run showed nothing:** my hand commands left out
  `--low_obstacles True`, so nothing read `/oak/depth_small` and
  dome_vision sent no `/oak/depth_small/camera_info`; every frame was
  skipped silently. Fixed in dome_vision (TF74.4). Not yet rerun.
- **Next:** rerun live with the commands below, read the node's log
  (`~/.ros/log/python3_<pid>_*.log`), then TF39.4 proper: the message
  (every object with status and counts, for the station: F39 *Later*),
  wall test, launch unit, tests.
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
