# Current status

See `process/02-doc/history.md` for completed work and
`process/02-doc/notes.md` for hardware state, the robot run procedure,
commands and gotchas.

## Open

### Status when we left off (2026-12-22)

- **Not pushed:** the 2026-12-22 commits, here and in `dome_semantic_msgs`.
- **Roboflow is the host for naming (user, 2026-12-22); TF39.7.** The
  server does describe, nearest word and name on the robot's localhost, the
  client unchanged; about 0.3 s a call on Roboflow's sample picture. Start
  it with `python3 -m dome_semantic.model_service.roboflow_models`; the key
  is `ROBOFLOW_API_KEY`, set in `~/.bashrc`. Whole frames are
  not offered. Numbers and terms: `TF39-results.md`.
- **TF39.9 works on `disc3`:** 12 photos named by Roboflow, about 0.3 s
  each; four of the five listed objects among them well enough. One photo
  an object for now (user, 2026-12-22); several, taken from different
  directions and voted on, is the idea for later. Off unless `--unit
  discovery --model_server_url http://127.0.0.1:8765`, with
  `roboflow_models` started first. **Left:** a live run with names.
- **A live run may send its photos to Roboflow** (user, 2026-12-22). The
  plan is Research; the data use setting's state is not known.
- **Waiting on the user:** revoke the key pasted in chat on 2026-12-22, if
  still active.
- **Standing-still slowdown: diagnosed, fix waiting on the user's go.** 75
  to 90% of a placement is H1's votes, each turning an object's whole pixel
  patch into points. Sampling at most 1,500 pixels a patch (offline,
  `sun01`) left every final status identical and took a batch at 81 objects
  from 290 to 112 ms. **The change:** `max_readings` in `SeeThroughTuning`,
  sampling in `see_through.pixel_points_in_map`, a regression test, a node
  replay of `sun01`. Then `settle`/`catalogue.add` (about 60 ms) is left.
- **Roboflow only, not the Mac (user, 2026-12-22, "going to try").** TF39.7
  is done; TF39.8 (whole frames) is on hold, unless TF39.10 shows geometry
  missing objects. `mac_models.py` is kept, unused, for now.
- **Run, until dome2 F26 (`dm discover`):** `bl dome2 explore.launch.py
  --map_name <new> --explorer False --goals person`; `bl dome_vision_ros
  robot.launch.py --detection false`; check slam is active; `bl
  dome_semantic robot.launch.py --unit discovery`. Rebuild
  `dome_vision_ros dome_semantic` first. One chain per run: discovery or
  can/cup, never both.
- **Commands for the user:** each alone on a line, with `# pi` or `# vm`.

### Next

**Approved to start: TF39.12 only** (user, 2026-12-23). Built and scored on
`disc3`, `sun01` and `name01`; the hard-case run `hard01` is recorded and
scored (6 of 10 listed kept; `process/07-runs/hard01/results.md`, conclusions
and next steps). Left: a second room, recorded and scored the same way,
before any rule is changed (the user, on overfitting to this room). TF39.13 (better
names) is proposed, not approved. TF39.9's live run with names was `name01`;
the user found its accuracy not acceptable (2026-12-23). The order across
DOME packages is dome2's `stack/backlog-rank.md`; `make -C
~/ros2_ws/src/dome2 backlog`.

**Waiting on the user:** reading the explainers in `process/06-algorithms/`.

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
