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
- **Questions for the user:** is "statue", "white block" or "small Buddha
  figurine" acceptable on the `room2` sheet; "beer can" for the Fresca
  can; is the black thing one object or two, and what; is "table"
  acceptable for a table leg; the `room2` start pose is my fit (heading
  14.5°, right −0.35 m, forward −0.24 m), not confirmed.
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

**F39, approved to start: TF39.12 only** (user, 2026-12-23). Its runs are
done: `hard01`, `room2` and `room2hard` scored, live and replayed. Open
from `room2hard`, none approved: two touching things as two objects; the
three things missed; the little wooden box, 7 cm high at 5 m, seen
through about as often as it is seen at any frame rate. Voting on
names and the CLIP check (TF39.13) are proposed, not approved. TF39.8
(whole frames) is on hold.

**From `disc4`, not looked into, no feature:** 194 candidates with no
colour image (225 in `room2hard`; replayed without them, its score does
not change); a thing that moves during a run becomes two objects.

**Explainers (`process/06-algorithms/`) are updated only on the user's
explicit request** (user, 2026-12-30). Stale since F43: the PDFs are not
built (no Node.js on the Pi) and the figures of *Naming Objects* are not
regenerated.

The order across DOME packages is dome2's `stack/backlog-rank.md`; `make
-C ~/ros2_ws/src/dome2 backlog`. It prints a `CHECK`: F43 is ranked
tenth and closed. Proposed to the user: delete its block. F39's "Now"
there is also out of date. Only the user changes that file.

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
