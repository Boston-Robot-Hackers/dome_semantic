# TF41 Discovery from an evidence grid, tried offline (F41)

**Date Created:** 2026-12-21

## Status

| Step | Title | Status |
|---|---|---|
| TF41.0 | Depth error by range | not done |
| TF41.1 | The grid, filled from a recording | first try done (2026-12-21): `prototype3/`, pictures in `prototype3/results/` |
| TF41.2 | Objects from the grid, scored beside the chain | first try done (2026-12-21): **does not pass**; found 6/6, 5/6, 3/5 against the chain's 6/6, 6/6, 4/5, and more false objects |
| TF41.3 | The hard cases: smear, close pairs, a wall, an object taken away | partly (2026-12-21): smear behind an object joins 2 of 16 to a neighbour; the can by the wall no better than the proposer; made-up objects clear in 10 to 12 frames |
| TF41.4 | Cost on the Pi | measured (2026-12-21): 65 ms a frame against the proposer's 55 ms; not rising |
| TF41.5 | Decide: the grid, the chain, or both | not done |
| TF41.6 | Write the tests | not done |

Results: `prototype3/results/results.md`. The prototype is in `prototype3/`
(asked for by the user, 2026-12-21).

All of it is offline, in a prototype folder; nothing in
`dome_semantic/discovery/` changes. Steps to build the grid into the
package are written only after TF41.5, if the answer is the grid.

## TF41.0 — Depth error by range

**Description**: The weight of a reading is one over the depth error at
its range. Measure that error on the recordings, from 0.3 to 2 m: the
spread of the readings on the listed objects about their places, and of
floor readings about zero height. This is the same measurement as F40's
TF40.4; whichever feature runs first does it, and the other uses it.

**Test**: none; a measurement.

## TF41.1 — The grid, filled from a recording

**Description**: A prototype that reads a recording through
`bag_reader` and the corrected path, and fills the grid as F41's *What
one depth frame does*: floor readings count against a cell, standing
readings for it, both weighted by range, the score held within limits.
The limits and the cell size are stated before the run and not fitted to
a recording. Output: a picture of the grid for `disc3` and `sun01`, with
the listed objects and the lidar map's walls drawn on it.

**Test**: a made-up box in front of a made-up camera fills the cells
under its face and no others; the same frames followed by frames of bare
floor empty them again within the stated number of frames.

## TF41.2 — Objects from the grid, scored beside the chain

**Description**: Mask the wall and unseen cells, label the blobs, and
give each its centre, size, height and directions seen from; promote at
two directions. Write them out in the form `score_objects.py` reads, and
score `disc1`, `disc3` and `sun01` beside the chain with H1 and the wall
rule: listed objects found, as one object each; false objects left;
position error.

**Passes when** every listed object the chain finds is found as one
blob, and no more false objects are left than the chain leaves.

**Test**: two boxes 0.3 m apart give two objects; one 0.8 m box seen
from both ends gives one.

## TF41.3 — The hard cases: smear, close pairs, a wall, an object taken away

**Description**: The cases the merged design and the review name:

- the can 10 cm from a wall at 1.5 m (`wall1a`);
- the two record sleeves side by side, and the chair, on `disc1`;
- the split pairs of `live1221c` (52 and 69, 50 and 68), if its frames
  were recorded;
- an object taken away and one nudged (F40's TF40.0 recording, if made).

Report each as a picture of the grid there and what objects came out. If
smear joins neighbours, say at what range and how far apart; that is the
result that would end F41.

**Test**: none; measurements judged against the sheets and by eye.

## TF41.4 — Cost on the Pi

**Description**: Time the grid on the Pi over `sun01`, one core, as
TF39.1 timed the proposer: a frame's update, and a key scan's masking
and labelling. Report both against the grid's size, and the memory held.
State how the cost changes from the start of a recording to its end.

**Passes when** a frame costs no more than the proposer's 51 ms and the
cost does not rise through the recording.

**Test**: none; a measurement.

## TF41.5 — Decide: the grid, the chain, or both

**Description**: Set the results of TF41.2 to TF41.4 beside the chain's,
and beside what F40 has shown by then. The user decides: build the grid
into the package in place of association and H1; keep the chain and take
single ideas from the grid (for example bare floor counting against);
or drop it. The steps that follow are written then.

**Test**: none; it is a decision.

## TF41.6 — Write the tests

**Description**: If the grid is kept, write the tests named in the steps
above for the code that goes into the package, and run both suites. If
it is dropped, there is nothing to test and this step is closed with the
feature.

**Test**: the suites pass.
