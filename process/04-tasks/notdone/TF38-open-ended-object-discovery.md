# TF38 Open-ended object discovery: the proofs of concept, for Feature F38

**Not approved. Written 2026-12-18; no code until the user gives a go.**

**Date Created:** 2026-12-18

Feature: `process/03-features/notdone/F38-open-ended-object-discovery.md`.

Design: `dome2/process/02-doc/design-object-discovery.md`. Results longer than a
few lines go in `process/04-tasks/results/TF38-results.md`.

## Status

| Step | Title | Status |
|---|---|---|
| TF38.0 | Settle the decisions | done (2026-12-18), but for the user's word on the depth topic |
| TF38.1 | Bring the recording checklist up to date and dry-run it | done (2026-12-18); two dry runs, results file |
| TF38.2 | The recording session | done (2026-12-18): bag `disc1`, results file |
| TF38.3 | `prototypes/` and a reader for the recording | done but for its test (2026-12-18): `prototypes/bag_reader.py` |
| TF38.4 | Geometric proposer | first pass 2026-12-18: all five found. Depth-border filter added. Open: a can 10 cm in front of a wall still merges with it in most frames; the noise count |
| TF38.5 | Model timing on the VM | not done |
| TF38.6 | Late labelling against the can/cup detector | not done |
| TF38.7 | Anchoring through the posegraph | done but for its test (2026-12-18): one can is one object with the corrected path, three without |
| TF38.8 | Association and promotion | second pass 2026-12-18: all 5 are one object each with a gate that grows with the object's size; of 25 unlisted objects 19 are real (12 things, mostly walls) and 6 are nothing; the saved map sets aside 10 of the 11 walls, and wrongly a row of two record sleeves. The 6 nothings come from the proposer (left band of the depth image, strips of floor); the ball was promoted by a junk sighting. Proposer now drops the left 60 columns: 4 nothings left, the ball not promoted (one viewpoint). SQLite store not started |
| TF38.9 | Test-writing pass | not done |
| TF38.10 | The decision, and the follow-on features | not done |

**Every step that runs on the robot reports power:** watts, 5 V typical and
minimum, the `throttled` flag and undervoltage events. A setting that brings
undervoltage events fails, whatever else it measures.

## TF38.0 — Settle the decisions

**Description**: The user answers the five decisions in F38 (the first was
answered on 2026-12-18). Write the
answers into F38 and the design note. **Nothing else starts before this.**

**2026-12-18:** `prototypes/` in this repo; the rail is fixed; `dm slam` and
`dm bag` replace the hand-typed commands; the objects have moved, so they
are placed and measured again.

**No code outside `prototypes/`** (the user, 2026-12-18).

**Changed later the same day,** after the dry run: `dm bag` is not used.
`dm slam` starts the stack and `prototypes/record_session.sh` records one
bag with both depths and every topic the proofs need.

**Test**: none; it is a decision.

## TF38.1 — Bring the recording checklist up to date and dry-run it

**Description**: Section 11 of the design note was written on 2026-12-08.
Since then the depth topic changed (`dome_vision` F73) and `dm slam` and
`dm bag` exist. Rewrite the *What to run* part, then
record 30 seconds with the robot standing still.

- The recording command is `prototypes/record_session.sh` (written
  2026-12-18, not yet run).
- Read the recording back: do the depth and the RGB images decode?
- Measure the size per minute and the 5 V rail, and replace the dry-run
  table.
- Record how the RGB crop and the depth image relate, since
  `/oak/camera_info` describes only one of them.

**Test**: none; checked by reading the recording back.

## TF38.2 — The recording session

**Description**: The user drives the route of the design note, section 11,
on battery. **The objects are placed again and the ground-truth sheet is
filled in first;** the placing of 2026-12-08 is gone. Keep the bag, the
saved map, the posegraph and the power log. This is also `dome_nav` TF51.1.

**Question:** is the data complete, and did the 5 V rail hold?

**Test**: not feasible, it is a drive. Checked by reading every chunk back
and by the power log.

## TF38.3 — `prototypes/` and a reader for the recording

**Description**: Create `prototypes/` at the repo root, with its own
requirements file for the model dependencies. `setup.py` must not install
it, and `package.xml` gains no dependency. One module reads the
bag and gives, per frame, the depth image, the RGB image, the camera
geometry and the robot pose from recorded TF. Plain Python, no ROS node.

**Test will check**: a frame's pose and image time agree with the bag's own
messages, on a short bag cut from the recording.

## TF38.4 — Geometric proposer

**Description**: Depth points above the floor, within the size band,
clustered into candidates with a position and an extent. Starting numbers
are in the design note, section 8. If `dome_nav` already has a usable
floor-and-obstacle step (F37, F51), use it and say so.

**Question:** how many of the placed objects does it find between 0.5 and
2 m, and how many false candidates per frame? Pale tape and printed
patterns are known hazards (`dome_vision` F72).

**Test will check**: on synthetic depth, a box on a flat floor gives one
candidate at the right place and size, and a bare floor gives none.

## TF38.5 — Model timing on the VM

**Description**: Load a small segmenter and a small embedding model from
their open releases. Check their licences.

**Question:** seconds per crop, crops per minute with the explorer running
beside it, and does it run with the network unplugged?

**Test**: none; it is a measurement, recorded in the results file.

## TF38.6 — Late labelling against the can/cup detector

**Description**: On the same frames, rank the proposer's crops for "a soda
can" and "a cup", and compare with what the Roboflow detector found.

**Question:** do the right crops rank first, as often as the detector finds
them? **This is the cutover test.**

**Test will check**: the scoring function, on a hand-made set of ranks and
truths.

## TF38.7 — Anchoring through the posegraph

**Description**: Project every sighting twice: through recorded TF, and
through the final posegraph. The trajectory source is an open question of
the design note, shared with `dome_nav` TF51.2.

**Question:** does one can become one cluster after the loop closes? This
re-runs the failed `dome_semantic` TF33.0 case offline.

**Test will check**: a sighting stored relative to a pose moves with that
pose when the pose is corrected.

## TF38.8 — Association and promotion

**Description**: Join sightings into objects on geometry, then appearance,
and promote after sightings from two viewpoints. Store observations and
objects in SQLite.

**Question:** does the object count on the whole recording match the
ground-truth sheet, and are close pairs kept apart?

**Test will check**: two objects 0.3 m apart stay two; one object seen from
two viewpoints becomes one and is promoted; one seen from a single
viewpoint is not.

## TF38.9 — Test-writing pass

**Description**: Write the tests named in TF38.3, TF38.4 and TF38.6 to
TF38.8, once the numbers have settled. They cover the pure functions that
would be carried into DOME. Throwaway scripts and the timing runs get none.

## TF38.10 — The decision, and the follow-on features

**Description**: Write the result of each proof into the results file and
put the yes or no to the user.

- **On a yes:** file the features that build it, in `dome_vision`,
  this repo, `dome_semantic_msgs` and `dome_mission`; say where the
  shared proposer lives; add the new chain to this spec and to dome2's package table;
  propose their place in the rank file.
- **On a no:** record which proof failed and why, and whether the fallback
  of the design note (a native process on the Mac for the embedding) is
  worth a try.
- Either way, the design note is revised to what was learned.

**Test**: none; it is a decision.
