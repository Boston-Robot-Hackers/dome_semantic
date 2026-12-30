# Current status

See `process/02-doc/history.md` for completed work and
`process/02-doc/notes.md` for hardware state, the robot run procedure,
commands and gotchas.

## Open

### Status when we left off (2026-12-30)

- **F43 (object or not) closed (2026-12-30).** A small network on the
  Pi judges each candidate from a picture of it before placement; strict
  filter, and naming's two views chosen by its score (D1, D15, D16).
  Replayed: `room2` 4 of 4 kept and 0 false (15 without); `hard01` 4 of
  10 and 2 (6 and 9 without). `TF43-results.md`.
- **First live run with the filter, `disc4` (2026-12-29):** 10 promoted
  and named for about 8 things on the floor; none a wall, leg or empty
  floor. The two extra: a second object on one box, and a figure the
  robot knocked over and pushed. One wrong name ("ottoman"). No answer
  sheet and no bag, so no score and no replay.
- **`room2hard`, the hard cases, scored (2026-12-29):** of 12 listed, 6
  kept live and 8 replayed. Missed both ways: a glass paperweight, a book
  against a wall, a little statue. A can touching a brick is one object;
  the user wants two. `TF39-results.md`.
- **Why live kept 6 and the replay 8 (2026-12-30): the frames used,
  nothing else.** The node uses one depth image in five; live's were
  mostly 0.1 s later than the replay's. Replayed on live's frames, the
  bag gives the live result exactly, so a replay stands in for a live
  run. At the five offsets the score is 8, 5, 7, 6, 5: **one score is
  good to about 2 of 12; score a change at all five**
  (`prototypes/proto-6/replay_variants.py`, about 12 minutes on the Pi).
  Kept at every offset: 4 things; never: 4; sometimes: the tape
  dispenser, the little wooden box, the can by the chair, the can with
  the brick.
- **One depth image in three, measured, not adopted (2026-12-30):** 7, 8,
  7 kept, but more promoted on no row (mean 2.7 against 1.6) and about
  65% of a core against 40%. Nearly all of a frame's time (170 to 200 ms
  live) is F43's object-or-not network and cutting its pictures;
  placement is under 1%.
- **Also live for the first time in `disc4`, unscored:** the post rule
  (TF39.14), Qwen3.5 2B and two-view naming (TF39.13).
- **F44 closed (2026-12-29):** one subpackage per Subsystem, four
  explainers and the overview, checked against `11a16f9`. Full suite on
  the Pi: 20 files, 401 passed. Entry points are in `dome_semantic.ros`:
  rebuild `dome_semantic` before the next run.
- **F42 closed, not kept (2026-12-28).** `TF42-results.md`.
- **Tried, not built:** footprints (TF39.15), joining copies (TF39.16;
  waits on a recording with known copies), asking for names later, the
  largest crop alone.
- **The user's view:** a table is not an object, a table leg could be
  (2026-12-23); a post or column is not an object (D3, 2026-12-28).
- **`process/07-runs/` and `prototypes/` are gitignored,** local only.
- **Names the user accepts (2026-12-30, D66, D67):** for the squishy
  doll "buddha figurine", "statue" or "squishy toy", not "white block";
  for a can "can" or "soda can", not "beer can". In the sheets. "Table"
  for a table leg is wrong (D69).
- **The black thing in `room2` is two furniture risers** under a rack's
  legs (user, D68, 2026-12-30); on the sheet as fixed.
- **The `room2` start pose stays a fit** (heading 14.5°, right −0.35 m,
  forward −0.24 m): the user does not remember the start (D70,
  2026-12-30). Its "found" and "named" hold; its distances do not.
- **The scorer has tests** (D49, 2026-12-30): 14, in
  `test_discovery_scoring.py`.
- **Roboflow key:** the one pasted in chat on 2026-12-22 is revoked (user,
  2026-12-29); the one in `~/.bashrc` is the one in use.
- **Placement slowdown fixed (TF39.17, 2026-12-29):** the see-through
  test uses at most 1,500 readings a window. `sun01`: 133 to 65 ms a
  batch, statuses unchanged. On in `room2hard` live: placement 13 to 28
  ms mean, 106 ms at worst, in the two report lines read.
- **Run:** `dm discover MAP=<new>` (dome2; its F26 is still open there).
  One pipeline per run: discovery or can/cup. A live run may send its
  photos to Roboflow (user, 2026-12-22).
- **Commands for the user:** each alone on a line, with `# pi` or `# vm`.

### Next

**Nothing is approved to start.** The one open feature is **F45, the
hard cases F39 left open** (written 2026-12-30, not approved, unranked):
two touching things as two objects; the three things missed; the low box
at 5 m; copies; voting on names and the CLIP check; an object taken away
disappearing, on the robot. Its first step, TF45.0, is the baseline at
five frame offsets.

**F39 closed (2026-12-30, D78).**

**From `disc4`, not looked into, no feature:** 194 candidates with no
colour image (225 in `room2hard`; replayed without them, its score does
not change); a thing that moves during a run becomes two objects.

**Explainers (`process/06-algorithms/`) are updated only on the user's
explicit request** (user, 2026-12-30). Stale since F43: the PDFs are not
built (no Node.js on the Pi) and the figures of *Naming Objects* are not
regenerated.

The order across DOME packages is dome2's `stack/backlog-rank.md`; `make
-C ~/ros2_ws/src/dome2 backlog`. It prints a `CHECK`: F39 is ranked first
and closed (dome2 D24). F43's block was deleted on the user's word
(2026-12-30), uncommitted in dome2. Only the user changes that file.

**Waiting on something**

- **dome2 F26** `dm discover`: TF39.4's launch unit now exists; F26 can go
  ahead in dome2.

### Decisions

- **Every question for the user is in `process/02-doc/decisions.md`**
  (the rule, 2026-12-30; next id D79). None is open here. dome2 D24:
  delete F39's block from the rank file, and whether to rank F45.
- **F39's tests are audited and filled in (TF39.11, D61, D76):** 452
  passed. **Run them as `uv run python3 -m pytest test`** (or `python3
  -m pytest test`): plain `uv run pytest` imports the installed build,
  which is stale until `colcon build`.
- **Decided 2026-12-30:** the model client's 2 s timeout and 30 s
  absence window stay (D64); `server.py` answers 500 only for a model's
  own failure (D65); no naming crops are cut when nothing names (D56);
  the `disc2` bag and map are deleted (D71); photographs of the user's
  rooms may be in the public repository (D54); `uv` is installed on the
  Pi, 0.14.0 (D72).
- **Can/cup detection is deprecated (user, 2026-12-28):** no new work on
  it. The code stays (`dm semantic`, the detector, F33's tracker). **F33,
  TF33 and issue I01 are in `deferred/`** (D60, 2026-12-30).
- **The system-explainer prompt** (`.claude/algorithm.md`): accepted for
  now (2026-12-19), kept local to this repo; not proposed for the j3 kit.

### Chores

- Make RViz markers visible at map zoom; rename `/targets/*` topics to
  `/semantic/*`. Both proposed in `process/04-tasks/chores.md`.
- Add `Date Created` to the done F33–F36 / TF33–TF36 files (kit rule:
  header changes apply retroactively), dated from git history.
- `associate.py`'s comment on "nearest in gates" says the opposite of the
  code (the larger object wins a tie).
- Literate docs are deprecated (user, 2026-12-23); the explainers in
  `process/06-algorithms/` replace them. See `notes.md`.

### Open issues

None. I01 (duplicate can targets along one line of sight) is deferred
with can/cup detection.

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
