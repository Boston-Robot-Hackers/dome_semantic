# TF40 Discovery improvements to try (F40)

**Date Created:** 2026-12-21

## Status

| Step | Title | Status |
|---|---|---|
| TF40.0 | A recording with an object taken away | not done |
| TF40.1 | E1: a bounded score for H1 | not done |
| TF40.2 | E1: a position that follows the object | not done |
| TF40.3 | E1: decide | not done |
| TF40.4 | E2: measure the depth error, and set H1's slack from it | not done |
| TF40.5 | E2: decide | not done |
| TF40.6 | E3: a pass that joins large neighbours | not done |
| TF40.7 | E3: decide | not done |
| TF40.8 | Measure the cost of a long run | not done |
| TF40.9 | Write the tests | not done |

Steps for further elements are added as F40 gains them.

## TF40.0 — A recording with an object taken away

**Description**: None of `disc1`, `disc3` and `sun01` has an object that
leaves or moves during the run, so none can show what E1 is for. Record
one drive: objects placed and on a sheet, one kept in view for some
minutes and then taken away, one nudged about 0.3 m, and the robot driven
to look at both places again. The sheet gives the times.

**Needs:** the scored replay of TF39.5, so that this recording and the
older ones run through the chain the same way.

**Test**: none; it is a recording, made with the robot.

## TF40.1 — E1: a bounded score for H1

**Description**: Beside the lifetime counts, which stay as the baseline,
give each object a score that a hit raises and a miss lowers, held between
a floor and a ceiling; dropped below a threshold, restored above it. Try
the window over the last N votes as well. Report, for each form and a few
limits: frames from the first see-through frame to the drop on TF40.0's
recording, and the objects kept and dropped on `disc3` and `sun01` against
today's.

**Test**: an object with 600 hits is dropped after the stated number of
misses; a dropped one is restored after the stated number of hits; a
single miss among hits changes nothing.

## TF40.2 — E1: a position that follows the object

**Description**: Take the object's centre from its recent sightings, not
all of them. Try a window and a fading weight. Report where the nudged
object of TF40.0 ends up against the sheet, and the position error of the
listed objects on `disc3` and `sun01` against today's. Check that the
gate and the joining pass still give one object for each listed one.

**Test**: sightings at one place followed by sightings 0.3 m away leave
the centre at the second place, within a stated distance, after a stated
number of sightings.

## TF40.3 — E1: decide

**Description**: Set the results of TF40.1 and TF40.2 beside the baseline
and the rule in F40 (*Kept if*). Present them to the user, who decides
whether E1 is kept, in which form and with which limits. If kept, the
spec's *Discover* line on removal is changed.

**Test**: none; it is a decision.

## TF40.4 — E2: measure the depth error, and set H1's slack from it

**Description**: On the recordings, for the listed objects (whose places
are on the sheets), measure how far the depth readings on each object lie
from its place, by range, from 0.3 to 2 m. Set H1's slack from that
spread in place of `tolerance_steps = 2`. Run H1 with it beside the
baseline on `disc1`, `disc3` and `sun01`, and on `live1221c`'s frames if
they were recorded: report which objects each drops and keeps, and what
happens to object 30. If listed objects seen only from far are lost,
report that; weighting votes by range is the next thing to try, not part
of this step.

**Test**: a reading 0.2 m behind an object's place, seen from 2 m, is not
"present"; a reading on the object, off by the measured error at that
range, is.

## TF40.5 — E2: decide

**Description**: Set TF40.4's result beside the baseline and the rule in
F40 (*Kept if*). The user decides whether the new slack is kept.

**Test**: none; it is a decision.

## TF40.6 — E3: a pass that joins large neighbours

**Description**: After `ObjectCatalogue.settle`'s joining pass, add one
that joins two objects when both are at least a stated size and their
centres are within a stated distance. First measure, on `live1221c` and
the recordings, the sizes and spacings of the pieces of things known to
be one (52 and 69, 50 and 68, the chair on `disc1`) and of listed objects
that stand near each other, and choose the two numbers from that. Report
the objects with and without the pass on `disc1`, `disc3` and `sun01`,
and on `live1221c`'s frames if they were recorded.

**Test**: two 0.5 m objects 0.6 m apart become one; a 0.1 m object 0.3 m
from a 0.5 m one stays its own object; two 0.1 m objects stay two.

## TF40.7 — E3: decide

**Description**: Set TF40.6's result beside the baseline and the rule in
F40 (*Kept if*). The user decides whether the pass is kept.

**Test**: none; it is a decision.

## TF40.8 — Measure the cost of a long run

**Description**: After E1 and E3 are decided, replay the longest
recording, and a live run of ten minutes or more, and report the time to
place a batch and to vote against the number of objects and of sightings
held, from the node's own telemetry (`place_ms`). State whether it levels
off. If it does not, propose an element to F40; none is built in this
step.

Report also what pruning would do, without building it: how many objects
at the end are dropped and had no sighting in the last 1, 2 and 5
minutes, and whether any object that was deleted under each rule would
later have been restored or seen again.

**Test**: none; a measurement.

## TF40.9 — Write the tests

**Description**: Once the behaviour has settled, write the tests named in
the steps above, and run both suites.

**Test**: the suites pass.
