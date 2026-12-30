# TF45 Label-free discovery: the hard cases left open by F39 (F45)

**Date Created:** 2026-12-30

## Status

| Step | Title | Status |
|---|---|---|
| TF45.0 | The baseline at five offsets | not done |
| TF45.1 | Why the three things are missed | not done |
| TF45.2 | A low thing far away | not done |
| TF45.3 | Two touching things as two objects | not done |
| TF45.4 | Copies of one thing | not done; waits on a recording with known copies |
| TF45.5 | Better names: voting and the CLIP check | not done |
| TF45.6 | Appearance as a second proposer | on hold: needs whole frames outlined |
| TF45.7 | On the robot: an object taken away disappears | not done; needs the robot |
| TF45.8 | The final comparison | not done |
| TF45.9 | Write the tests | not done |

**Nothing is approved to start.** TF45.1 to TF45.3 begin as measurements;
each ends with a proposal for the user, and a rule is built only on the
user's go. Results go in `process/04-tasks/results/TF45-results.md`.

## TF45.0 — The baseline at five offsets

**Description**: The number every later step has to beat. `room2hard`
is done (`TF39-results.md`: 8, 5, 7, 6, 5 of 12). Replay `hard01` and
`room2` the same way, at each of the five one-in-five offsets, with the
object-or-not network on, and tabulate each listed thing's outcome.

**Test**: none; a measurement.

## TF45.1 — Why the three things are missed

**Description**: For the glass paperweight, the book leaning against a
wall and the little statue, find the stage that loses each: never
proposed from the depth image, rejected by the object-or-not network, not
shown in the colour image, not promoted, dropped by the see-through test,
or set aside by the wall or unknown-space rule. From the run's
`candidates.jsonl` and a replay that records each candidate near the
thing's place. No rule changes in this step.

**Test**: none; a measurement.

## TF45.2 — A low thing far away

**Description**: The 7 cm wooden box at 5 m gets 29 hits to 20 misses at
one offset and 19 to 24 at another. Measure how the see-through test's
verdict depends on the object's height and range, on the recordings in
hand, before proposing any change to it.

**Test**: if a rule is built, a made-up depth image of a low object far
away gives the verdict the rule intends, and the placed objects of
`sun01` keep their status.

## TF45.3 — Two touching things as two objects

**Description**: The can against the brick is one object, named "brick";
at three of five offsets the pair is set aside as a wall or stays a
candidate. Measure what tells them apart (height, the gap in the depth
image, the colour image), then propose.

**Test**: if a rule is built, two sightings groups of different heights
0.1 m apart stay two objects; one thing seen as two heights stays one.

## TF45.4 — Copies of one thing

**Description**: From TF39.16: one thing becomes several objects, and a
thing that moves during a run becomes two (`disc4`). Distance and height
cannot tell a copy from a neighbour; frames that saw both can, on one
case. Needs a recording with known copies first.

**Test**: two objects built from sightings of one thing are joined; two
seen together in the same frames are not.

## TF45.5 — Better names: voting and the CLIP check

**Description**: From TF39.13, proposed and not built: vote over three
views from different viewpoints; check the name with CLIP against
"floor", "wall" and the run's other names; publish an object as unsure
when the vote splits or CLIP disagrees. To decide first: how many
requests an object may cost, and whether "unsure" needs a field in
`DiscoveredObject`.

**Test**: with a fake server, an object's name follows the majority of
three and turns unsure when the answers disagree.

## TF45.6 — Appearance as a second proposer

**Description**: From TF39.8, on hold: outlines from a segmenter as a
second source of candidates, beside the depth image. Roboflow's hosted
segmenters take prompts only and do not outline a whole frame unasked.
Look again if TF45.1 shows things the depth image never proposes.

**Test**: none written; a measurement.

## TF45.7 — On the robot: an object taken away disappears

**Description**: F39's demo line, tested there with a made-up box and
never shown live: in `room2hard` the brick was taken away but the can
stayed in its place. One run with a free-standing thing taken away half
way, and its place driven past again.

**Test**: none; it needs the robot. The thing's object is dropped by the
end of the run.

## TF45.8 — The final comparison

**Description**: From TF39.10: the baseline of TF45.0 against the
pipeline as it stands after this feature, on the hard-case recordings, at
five offsets.

**Test**: none; a measurement against the sheets.

## TF45.9 — Write the tests

**Description**: Once the behaviour has settled, write the tests named in
the steps above, and run the whole suite.

**Test**: the suite passes.
