# TF42 Rank candidates by how clearly they stand out (F42)

**Date Created:** 2026-12-26

## Status

| Step | Title | Status |
|---|---|---|
| TF42.0 | Check that depth and colour line up | done (2026-12-28): they do, within a few pixels. `TF42-results.md` |
| TF42.1 | Compute the scores, outside the package | done (2026-12-28): `prototypes/proto-6/`, settings fixed beforehand |
| TF42.2 | Score the objects already judged, and decide whether to go on | done (2026-12-28): *top free* by the clearest views separates nothing, on `room2` and `hard01`. **The user decided not to go on** ("I don't think this idea works"). `TF42-results.md` |
| TF42.3 | Pick about 30 objects, two views each | struck (2026-12-28): the idea was not kept at TF42.2 |
| TF42.4 | The sorting sheet, and the user sorts | struck (2026-12-28): the idea was not kept at TF42.2 |
| TF42.5 | Compare, and decide | struck (2026-12-28): the idea was not kept at TF42.2 |
| TF42.6 | The scores in the package | struck (2026-12-28): the idea was not kept at TF42.2 |
| TF42.7 | Rank the kept objects | struck (2026-12-28): the idea was not kept at TF42.2 |
| TF42.8 | Naming takes the clearest crops | struck (2026-12-28): the idea was not kept at TF42.2 |
| TF42.9 | Clear candidates are promoted sooner | struck (2026-12-28): the idea was not kept at TF42.2 |
| TF42.10 | Update the spec and the explainers | struck (2026-12-28): the idea was not kept at TF42.2 |
| TF42.11 | Write the tests | struck (2026-12-28): the idea was not kept at TF42.2 |

- **Closed 2026-12-28 at TF42.2:** the idea was not kept, so TF42.3 to
  TF42.11 are struck and no code entered the package.
- **TF42.3 to TF42.5 wait on the decision in TF42.2.**
- **TF42.6 to TF42.11 wait on the decision in TF42.5.**
- If the idea is not kept at either point, the later steps are struck and
  the feature closes with the result.

Results go in `process/04-tasks/results/TF42-results.md`.

**Needs, for TF42.0 to TF42.5:** the recordings `disc3`, `hard01` and
`room2` and their sheets. All are on the robot (`~/.dome/bags/`,
`process/07-runs/`), not on the Mac.

## TF42.0 — Check that depth and colour line up

**Description**: Colour contrast and ring calm read the colour picture at
the pixels the depth image says are object and ring. `crops.py` projects
a candidate into the colour picture through one camera pose, which
suggests the two share a frame; confirm it.

- On a few frames of one recording, draw the outline of a cluster's depth
  pixels over the colour picture and look.
- If they are off, measure by how much, and say whether a fixed shift or
  a projection through the 3-D points corrects it.

**Test**: none; a check by eye on recordings.

## TF42.1 — Compute the scores, outside the package

**Description**: A script outside the package (scratch, not committed to
`dome_semantic/`) that replays a recording through the proposer and
gives each candidate its scores.

- **The outline.** Keep the cluster's own depth pixels, which `propose()`
  has and `describe()` discards. The ring is a band just outside them.
- **The ring's width** in metres, turned into pixels at the object's
  range, with a floor of a few pixels.
- **Raw depth for the ring**: the border filter blanks these pixels in
  the filtered image.
- **Each ring pixel** is floor, farther, same depth, nearer or no
  reading. "Clearly farther" is a margin that grows with range.
- **Four sides**: top, left, right, bottom, each with its own shares.
- **Depth gap**: the share of floor or farther among pixels with a
  reading, by side and over the whole ring; and the share that had a
  reading.
- **Colour contrast**: the difference between the colours inside the
  outline and in the ring, as two distributions, not two means.
- **Ring calm**: edges in the ring, counted only where the ring is not
  floor.
- A ring cut off by the picture's edge is scored on what is in the
  picture.

**The settings are fixed and written down before any judgement is read
beside them.** A change made after is reported as such in the results.

**Test**: none yet; the calculation is tested in TF42.11 if it is kept.

## TF42.2 — Score the objects already judged, and decide whether to go on

**Description**: The user has judged the kept objects of `room2` crop by
crop (4 placed objects, 5 not objects, 5 table legs, 2 one black thing,
1 a post) and those of `hard01`. Score every sighting of each, and take
each object's clearest views.

In the results file:

- One row an object: what the user judged it, and each side's depth gap.
- Whether *top free* separates the placed objects from the legs, the
  post and the non-objects, and what else does or does not.
- The objects it gets wrong, each with its picture.

**The numbers are small** (under 40 objects), so this can show the idea
failing more surely than it can show it working.

**The user decides** whether the blind sort is worth their time.

**Test**: none; a measurement and a decision.

## TF42.3 — Pick about 30 objects, two views each

**Description**: About 30 objects from `disc3`, `hard01` and `room2`,
with two views of each from different places: 60 views. By object, since
60 frames of a few objects are not 60 separate cases.

- Pick by a fixed rule, **not by eye**, so the sample is not chosen to
  suit the scores. Include objects that were never promoted.
- Then add the weak spots by hand if the rule missed them, marked as
  added: a patterned rug, a white object on a white floor, something
  close to a wall.
- For each object, record from the sheets whether it was judged real,
  and whether its name was right. Those never judged are marked so, and
  the user judges them in TF42.4.

**Test**: none; a selection made once from recordings.

## TF42.4 — The sorting sheet, and the user sorts

**Description**: One page the user sorts from: each view's crop with some
of the picture around it, numbered, in shuffled order, with **no score
and no verdict shown**. The user marks each *clear* or *cluttered*, and
*real* or *not* where the sheets do not already say.

- The page is something a person reads, so its layout is agreed first
  from a hand-made prototype of a few views (`process.md`, *agree the
  output before building it*).
- How much of the surroundings to show is part of that: too tight and
  the clutter cannot be seen, too wide and the frame is judged, not the
  candidate.

**Test**: none; a page for one sorting.

## TF42.5 — Compare, and decide

**Description**: Put the user's sorting beside the scores, in the results
file:

- Each score alone: how well it separates the user's *clear* from
  *cluttered*.
- The share of real objects among clear views and among cluttered ones,
  by the user's sorting and by depth gap.
- Colour contrast and ring calm against **whether the name was right**,
  not against whether the object is real.
- The weak spots one by one: what each score said of the rug, the white
  object and the thing by the wall.
- Where depth and colour disagree, and on which views.

**The user decides:** keep, keep some scores only, or drop.

**Test**: none; a measurement and a decision.

## TF42.6 — The scores in the package

**Description**: `propose()` keeps each cluster's pixels. A pure module
in `dome_semantic/discovery/` takes them with the raw depth image and the
colour picture and returns the scores that were kept, each on its own.
The live chain attaches them to each sighting and writes them to the run
record and telemetry. An object's score is that of its clearest
sightings. Nothing acts on the scores yet.

Measure the time a frame on the Pi, with and without.

**Test**: on made-up images. An outline before a flat far background
scores a full depth gap on every side; with something at its depth above
it, the top scores low and the sides do not; with something beside it,
that side scores low; an object the colour of its ring scores low on
contrast; edges on floor pixels do not lower calm, edges elsewhere do; a
ring off the picture's edge, and a ring with no readings, raise no
error.

## TF42.7 — Rank the kept objects

**Description**: The discovery output carries each object's scores, and
an object with something above it at its own depth is marked so. What
the output and the RViz markers show is agreed with the user from a
prototype first. Nothing is removed.

**Test**: an object whose clearest view has a free top is not marked; one
with no such view is; the number of objects published does not change
with the scores.

## TF42.8 — Naming takes the clearest crops

**Description**: Naming sends one crop or two views, chosen by sharpness
and size (`naming.py`). Add the scores that TF42.5 found to go with a
right name, and compare the names on `room2` and `hard01` with those got
before.

**Test**: of three usable crops of one object with known scores, the ones
sent are the clearest; an object with one crop still sends it.

## TF42.9 — Clear candidates are promoted sooner

**Description**: Let clear sightings count for more towards promotion, so
that a clear object is promoted after fewer than 5 sightings. Tried
beside the chain as it is, on the three recordings:

- every object kept before is still kept;
- how much sooner the clear ones are promoted;
- whether anything not real is now promoted that was not before.

**Little is expected:** the two viewpoints are what takes the time. If
the gain is small, this step is dropped and the results say so.

**An unclear candidate is never refused:** it is promoted at the present
5 sightings from 2 viewpoints. The number of viewpoints is not lowered
without the user's say.

**Test**: a run of clear sightings is promoted at the lower count; the
same run unclear, at 5; no sighting is dropped for its score.

## TF42.10 — Update the spec and the explainers

**Description**: Rewrite `spec.md`'s Discover section for what was kept:
it says proposals come "from the depth image alone" and that promotion is
"at 5 sightings from 2 viewpoints". Update the explainers in
`process/06-algorithms/` that cover proposing, promotion and naming.

**Test**: none; documents.

## TF42.11 — Write the tests

**Description**: Once the behaviour has settled, write the tests named in
TF42.6 to TF42.9, and run the suite.

**Test**: the suite passes.
