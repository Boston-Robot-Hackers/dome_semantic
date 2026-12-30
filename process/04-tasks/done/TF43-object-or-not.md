# TF43 Tell an object from a fragment in one image (F43)

**Date Created:** 2026-12-28

## Status

| Step | Title | Status |
|---|---|---|
| TF43.0 | Pretrained features on the 83 tiles | done (2026-12-28): the smallest network finds 14 of the user's 18 with 2 false alarms of 65, masked; it misses a kind it was not shown. Waiting on the user's decision. `TF43-results.md` |
| TF43.1 | The user judges a third of the tiles again | closed (2026-12-30): 37 tiles judged twice the same day, 37 the same. The test over days waived by the user (2026-12-30) |
| TF43.2 | The labelling page, and about 500 tiles | done (2026-12-28): 650 tiles of four recordings labelled, 83 objects. `process/07-runs/tf43-labels/answers.json` |
| TF43.3 | Train, and test on a room held back | done (2026-12-28): trained, each recording held out, 65 of 83 found and 31 of 567 let through; `room2` 8 of 12 and 3 of 113. Some labels look inconsistent; a second look proposed. Waiting on the user's decision. `TF43-results.md` |
| TF43.4 | Replay with the filter, score, and name from the best views | done (2026-12-29): strict filter before association: `room2` 4 of 4 placed kept and 0 on no row (15 without); `hard01` 4 of 10 and 2 (6 and 9 without). Naming: 43 targets, all placed things. Waiting on the user's decision. `TF43-results.md` **Decided by the user 2026-12-29 (D1): strict filter and the choice of views; a post or column is not an object (D3). Two checks on `hard01` done: one of its two false objects is the Diet Coke can, 0.28 m from its sheet position; loosening promotion adds only copies. Promotion stays at 5 sightings from 2 viewpoints with the filter on (user, D15).** |
| TF43.5 | Decide where it runs | done (2026-12-29): the user decided, on the Pi beside the proposer, with no further measurement (D16). The camera is not looked into. Known cost from TF43.4: about 160 ms a processed frame, 31% of one core at one frame in five |
| TF43.6 | The filter in the package | built (2026-12-29): the filter, the choice of views, records, switches, and the classifier on ONNX Runtime with its file in the package (D22, D23). `room2` replayed through the package: with the held-out classifier the prototype's numbers; with the shipped file 4 of 4 kept, 0 false. The node built and run live with the filter and the choice of views: `disc4` and `room2hard` (2026-12-29). `TF43-results.md`, `TF39-results.md` |
| TF43.7 | Update the spec and the explainers | written (2026-12-29), checked against `4ab224a`: the spec's Discover section; new explainers *Judging Candidates* and *Scoring a Run*; *Naming Objects*, the four other Subsystem docs and the overview (now *Label-Free Discovery: Overview*) brought up to date. The rest waived by the user (2026-12-30: explainers are updated only on explicit request): PDFs not built (no Node.js on the Pi), figures of *Naming Objects* not regenerated, not read by the user |
| TF43.8 | Write the tests | done (2026-12-29): 54 new tests (tiles, filter, shipped ONNX file, pipeline, choice of views, run record, node switches); 266 passed, 0 failed. Not run then: the two semantic map node files and 3 node-starting tests of `test_discovery_node.py`. The whole suite since, on its own ROS domain with the robot stack running: 407 passed (2026-12-30) |

- **TF43.0 to TF43.4 are checks, outside the package** (scratch, in
  `prototypes/`). Each ends with the user's decision to go on or stop.
- **TF43.5 to TF43.8 wait on TF43.4.** If the idea is not kept at any
  check, the later steps are struck and the feature closes with the
  result.

Results go in `process/04-tasks/results/TF43-results.md`.

## TF43.0 — Pretrained features on the 83 tiles

**Description**: No new labels. Pass each tile of
`process/07-runs/tf42-field/` through a network trained on ordinary
photographs (from `torchvision`, on the robot; its weights are fetched
once from the public download). Fit a linear classifier on the features,
each object held out in turn, as the measurements were tested.

- Two or three networks of different sizes, the smallest one small enough
  to think of running on the Pi.
- The tile as the user saw it, and the same candidate as a plain crop
  with nothing blanked.
- Report: found of the user's 18, false alarms of 65, beside the
  measurements (12 to 14, and 4 to 10) and the user (18, and 0). Which
  tiles it gets wrong, with their pictures.

**The settings are fixed before the answers are read beside them**, as in
TF42.1.

**The user decides** whether more labelling is worth it.

**Test**: none; a measurement and a decision.

## TF43.1 — The user judges a third of the tiles again

**Description**: About 28 of the 83, reshuffled and renumbered, shown some
days after the first sorting, with nothing to say which they were. Compare
with the first answers: how many changed, and what kind of tile.

**Test**: none; a measurement.

## TF43.2 — The labelling page, and about 500 tiles

**Description**: Tiles from `disc3`, `sun01`, `hard01` and `room2`, picked
by a fixed rule (not by eye, and not by any score): every object with 5
or more sightings, views spread over the time it was seen and over its
range.

- A page on which the user clicks the tiles that show an object, and that
  saves the answers. Its layout is agreed first from a prototype of one
  sheet (`process.md`, *agree the output before building it*).
- Each label is the user's, by eye, for that tile. None is copied from an
  object's verdict: tracks mix sightings of different things.
- **A post and a column are not objects** (the user, 2026-12-28, before
  labelling).

**Test**: none; a page for one labelling.

## TF43.3 — Train, and test on a room held back

**Description**: Train on the tiles of `disc3`, `sun01` and `hard01`;
test on `room2`. The pretrained features with a linear classifier first;
a small network trained further only if that falls short.

- Found and false alarms on `room2`, whole and by range (to 1 m, 1 to
  1.5 m, beyond).
- The other way round too (train on `room2`, test on the first room), as
  a check that the result is not one room's.
- The time one tile takes on the Pi.

**The user decides** whether to try it on the catalogue.

**Test**: none; a measurement and a decision.

## TF43.4 — Replay with the filter, score, and name from the best views

**Description**: Replay `room2` and `hard01` through the package as live,
leaving out every candidate the classifier rejects; candidates the colour
picture does not show are kept as they are. Score each against its sheet
with `dome_semantic.discovery.scoring`, beside the scores without the
filter.

- Placed objects kept, of 4 and of 10.
- Kept things on no row, against 14 and 16.
- What each lost placed object looked like to the classifier.

**Names from the classifier's best views** (the user's second use,
2026-12-28): for each kept object, send the two views the classifier
scores highest, in place of the two chosen by sharpness and size, and
compare the names with those got before on the same objects (right,
acceptable, wrong, against the sheets). This sends crops to Roboflow:
about two requests an object.

**The user decides:** keep the filter, keep only the choice of views, or
drop both.

**Test**: none; a measurement and a decision.

## TF43.5 — Decide where it runs

**Description**: The Pi beside the proposer, or the camera. Measure the
classifier's time a frame on the Pi with the stack up. For the camera,
find out from the manufacturer's documentation what the OAK-D Lite can
run and how fast, and what a whole-frame version would need in labelled
data. Put both before the user.

**Test**: none; a measurement and a decision.

## TF43.6 — The filter in the package

**Description**: A step between the proposer and placement in
`dome_semantic/discovery/`: each candidate the colour picture shows is
judged, and one judged *not* is not placed. **Strict (the user, D1,
2026-12-29): a candidate the colour image does not show is not placed
either;** the lenient form was no better than no filter. Promotion is
unchanged, 5 sightings from 2 viewpoints (D15). The classifier runs on the
Pi (D16). The verdict and its score are
written to the run record and telemetry, and the score is kept with the
sighting's crop so that naming can choose an object's views by it
(`naming.py`). A switch turns the filter off; the choice of views has its
own.

**Test**: on made-up candidates with a stand-in judge: one judged *not*
is not placed; one judged *object* is; one the colour image does not
show is not placed; with the switch off, all are placed. Of three
crops of one object with known scores, the two sent are the highest; an
object with one crop still sends it.

## TF43.7 — Update the spec and the explainers

**Description**: `spec.md`'s Discover section says proposals come "from
the depth image alone"; rewrite it for what was kept. Update the
explainers in `process/06-algorithms/` that cover proposing.

**Test**: none; documents.

## TF43.8 — Write the tests

**Description**: Once the behaviour has settled, write the tests named in
TF43.6 and run the suite.

**Test**: the suite passes.
