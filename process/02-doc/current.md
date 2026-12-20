# Current status

See `process/02-doc/history.md` for completed work and
`process/02-doc/notes.md` for hardware state, the robot run procedure,
commands and gotchas.

## Open

### Status when we left off (2026-12-20)

- **F39** (label-free discovery on the robot), ranked first. TF39.0 to
  TF39.3 done: placement after the next key scan, the pure chain ported to
  `dome_semantic/discovery/`, H1 votes live (approach A, *hit*/*miss*
  frames). Next: TF39.4, the node. Open: sightings while the robot stands
  still are never placed; approach B for H1 kept as a possibility.
  `TF39-results.md`.
- **Merged design experiments** (`prototype-new/results.md`): H1
  (seeing through) kept, H2 (footprint overlap) and H4 (subpixel) dropped.
  Held-out recording `sun01`: its sheet is in the robot's frame at the start
  of the bag, turned 162° from the map (`sun01_truth_rotated.csv`).
- **F38 closed** (2026-12-20), yes for geometry; its open points moved to
  F39. `history.md`.
- **Rebuild `dome_vision_ros`** if not yet done: its installed config still
  has the temporary subpixel setting (source already put back).

### Status 2026-12-18

- **F38, a second recording `disc3`:** six objects on a new layout, two of
  them boxes 5 to 6 cm tall. With `disc1`'s settings unchanged all six are
  one object each and promoted; errors 0.04 to 0.09 m once the start is
  corrected (the mark was at the robot's front, 0.17 m ahead of its
  centre). Of the five strongest unlisted objects, four are real (wire
  clutter, a column), one is nothing. A 2 cm piece of trash is under the
  4 cm floor cut. `TF38-results.md`.
- **The robot jerked under the pad** because the Pi had fallen to the
  eero's 2.4 GHz band (14 to 45% ping loss there, about 3% on 5 GHz).
  Filed dome_pad I02 and dome2 I05 (two programs bypass `twist_mux`). Fix,
  for the user at the robot: pin the 5 GHz access point's `bssid`
  (`f0:21:e0:5f:c2:86`) in netplan; buy the dongle only if 5 GHz then
  drops while driving.
- **Trial prompt for system explainers:** `.claude/algorithm.md`,
  `/algorithm`. Rewritten 2026-12-19 to the detail of a short conference
  paper, with data structures named as in the pseudocode. The first F38 doc
  was rejected and deleted; its replacement is
  `process/06-algorithms/general-object-identification.md`. Found while
  writing it: `associate.py`'s comment on "nearest in gates" says the
  opposite of what the code does (the larger object wins a tie).
- **Literate docs stale** (source changed since generated): `06`, `08`,
  `10`, `12`. Run `/literate` when wanted.

### Next

**Not in order.** The order across DOME packages is dome2's
`stack/backlog-rank.md`; `make -C ~/ros2_ws/src/dome2 backlog` prints it.

- **F38, open-ended object discovery** (filed 2026-12-18, not approved): the
  proofs of concept, in `prototypes/`, offline on one recording. No code
  outside `prototypes/`. Recorded (`disc1`), reader built, proposer finds all five
  objects (first pass). Anchoring works (TF38.7). Association gives all five as one
  object each (the ball only by a junk sighting: it has one real viewpoint), with a gate that grows with the object's size (TF38.8), tuned on
  this one recording, and held on a second (`disc3`, all six found). The saved
  map sets aside objects on walls; the depth image's poor left band is
  dropped. TF38.8 done; its SQLite store dropped (2026-12-19), the format left
  to the follow-on features. Next: the VM steps, TF38.5 and TF38.6. Design: dome2's
  `design-object-discovery.md`.
- **TF33.8** Parts B and C, **TF33.9** (Pi CPU), **TF33.10** (docs).
- **TF33.7** (fake detection producer): deferred; build only if hardware
  stays unavailable. Its design was never committed.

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

### Loose ends elsewhere

- **`dome_vision` F71 code landed** (`717a6d4`, old tracker deleted), but
  its feature file is still in `notdone/` with `Done: no`. Close it there.
