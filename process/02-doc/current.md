# Current status

See `process/02-doc/history.md` for completed work and
`process/02-doc/notes.md` for hardware state, the robot run procedure,
commands and gotchas.

## Open

### Status when we left off (2026-12-30)

- **F39 (label-free discovery) and F43 (object or not) are closed.**
  Discovery runs live with names and the object-or-not network. Nothing
  is in progress.
- **F45, the hard cases F39 left open, is written, not approved and
  unranked.** `F45-discovery-hard-cases.md`, `TF45-discovery-hard-cases.md`.
- **Tests: 452 passed.** Run them as `uv run python3 -m pytest test` with
  ROS sourced, never plain `uv run pytest` (it tests the installed
  build). F39's audit found four behaviours untested; all four now have
  tests (D76). Still untested: the proposer's right and top edge cuts,
  and a cluster that does not reach the floor.
- **`room2hard`, the hard cases:** of 12 listed, 6 kept live and 8
  replayed, and the difference is only which depth images were used
  (one in five). At the five offsets: 8, 5, 7, 6, 5. **One score is good
  to about 2 of 12; score a change at all five**
  (`prototypes/proto-6/replay_variants.py`, about 12 minutes on the Pi).
  Never kept: a glass paperweight, a book against a wall, a little
  statue, the brick touching a can. `TF39-results.md`.
- **One depth image in three: measured, not adopted.** 7, 8, 7 kept, but
  more promoted on no row and about 65% of a core against 40%.
- **`disc4` (live, 2026-12-29):** 10 promoted for about 8 things; no
  sheet and no bag, so no score.
- **Rebuild `dome_semantic` before the next run** (`colcon build`): the
  installed build is from before 2026-12-30's changes to `server.py`,
  `pipeline.py` and `discovery_node.py`.
- **Everything is committed and pushed**, here and in the nine other
  DOME repos and `~/j3`. The decisions rule, the explainer rules and the
  `/algorithm` command are the kit's in all of them.
- **`process/07-runs/` and `prototypes/` are gitignored,** local only.

### Next

**Nothing is approved to start.** The one open feature is F45: two
touching things as two objects; the three things missed; the low box at
5 m; copies of one thing; voting on names and the CLIP check; appearance
as a second proposer (on hold); an object taken away disappearing, on
the robot. Its first step, TF45.0, is the baseline at five frame offsets
for `hard01` and `room2`.

**From `disc4`, not looked into, no feature:** 194 candidates with no
colour image (225 in `room2hard`; replayed without them, its score does
not change).

**Explainers (`process/06-algorithms/`) are updated only on the user's
explicit request** (user, 2026-12-30). Stale since F43: the PDFs are not
built (no Node.js on the Pi) and the figures of *Naming Objects* are not
regenerated.

The order across DOME packages is dome2's `stack/backlog-rank.md`; `make
-C ~/ros2_ws/src/dome2 backlog`. It prints a `CHECK`: F39 is ranked first
and closed. F43's block is deleted there, uncommitted (dome2 D22). Only
the user changes that file.

**Waiting on something**

- **dome2 F26** `dm discover`: can go ahead in dome2.

### Decisions

- **Every question for the user is in `process/02-doc/decisions.md`**
  (next id D79). None is open here. Open in dome2: D22 (commit the rank
  file), D24 (delete F39's block; whether to rank F45).
- **Can/cup detection is deprecated (user, 2026-12-28):** no new work.
  The code stays. F33, TF33 and I01 are in `deferred/` (D60).
- **`/checkpoint` here differs from the kit's** in its test command
  only (D77).

### Chores

- Make RViz markers visible at map zoom; rename `/targets/*` topics to
  `/semantic/*`. Both proposed in `process/04-tasks/chores.md`.
- Add `Date Created` to the done F33–F36 / TF33–TF36 files, dated from
  git history.
- `associate.py`'s comment on "nearest in gates" says the opposite of the
  code (the larger object wins a tie).
- Literate docs are deprecated (user, 2026-12-23); see `notes.md`.

### Open issues

None. I01 is deferred with can/cup detection.
