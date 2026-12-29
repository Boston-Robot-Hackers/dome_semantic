# F42 — Rank candidates by how clearly they stand out

**Closed 2026-12-28, not kept.** Tested on what the user had judged on
`room2` and `hard01` (TF42.2): *top free* does not separate placed objects
from legs, chairs and non-objects, because the proposer's outline at
furniture is usually a fragment, not the leg. The user: "I don't think
this idea works." No code entered the package. Result:
`process/04-tasks/results/TF42-results.md`.

**Priority**: Medium

**Date Created:** 2026-12-26

**Done:** yes

**Tasks File Created:** yes

**Tests Written:** no (no code entered the package)

**Test Passing:** no (no code entered the package)

**Description**: An object clearly surrounded by background deserves more
trust than one in a cluttered view with no visible separation (the user's
idea, 2026-12-26). The proposer (`discovery/proposer.py`) does not make
this distinction today: every candidate that passes its tests counts the
same towards promotion, and naming picks its crop by sharpness and size
alone.

This feature gives each candidate *clarity* scores, **tests the idea on
recordings before anything is built**, and only then uses the scores in
the live chain.

## The idea

- **Score each candidate, not the whole image.** One frame can hold a
  clear can and a messy desk.
- **Compare the object with a ring around it.**
- **Rank, do not reject.** The scores never remove a candidate.

## How it is to work

### What the ring is

The *ring* is the thin strip of picture that runs all the way around the
object, just outside its edge.

Picture a can in the camera image. Trace its outline, then trace a second
outline a little farther out. The strip between the two lines is the
ring. It holds none of the can, only what is right next to it in the
picture: floor below, wall or furniture behind, perhaps another object
beside it.

The ring is what the object is compared against:

- **If the ring is floor and things farther away,** the object stands
  apart from its surroundings.
- **If part of the ring is at the object's own distance,** something
  touches or adjoins it there, such as the table top above a table leg.

### How the ring is drawn

- **It follows the object's outline.** The proposer knows which depth
  pixels belong to each cluster and discards them in `describe()`.
  **Keep them**: they are the first outline. A band around the projected
  box would not do, since the box overhangs the object and would mix
  object and background.
- **Its width is a real distance**, about 5 cm as a starting guess (to be
  settled in TF42.1), turned into pixels at the object's range. A near
  object gets a wide strip in pixels and a far one a narrow strip, and
  both cover the same distance around the object, so a score means the
  same at 0.5 m and at 2 m.
- **It is read from the raw depth image**: the proposer's border filter
  (`drop_depth_steps`) blanks exactly these pixels.

### Each ring pixel is one of five things

*Floor*, *farther* than the object, at the *same depth*, *nearer*, or *no
reading*.

- "Clearly farther" is a margin that grows with range, as the stereo
  error does.
- Pixels with no reading are left out, and the share that had a reading
  is kept beside the score, so a score from a thin ring can be told from
  a full one.

### The ring has four sides

The strip is cut into top, left, right and bottom, each scored on its
own, because a table leg and a can differ mainly in what is above them.
**This is the part expected to matter most.**

- A free-standing object has floor below it and farther things above and
  beside it.
- A table leg or a post has free sides and something at its own depth
  above it.
- On `room2`, of the 14 objects kept beyond the four placed ones, the
  user judged 5 table legs and 1 a post. *Is the top free* is aimed at
  those.

### Three scores, each with its own job

| Score | What it is | What it is for |
|---|---|---|
| **Depth gap** | The share of the ring that is floor or farther, by side | How far to trust the object |
| **Colour contrast** | How different the object's colours are from the ring's | Which crop to send for naming |
| **Ring calm** | How few edges the ring has, counted only where the ring is not floor | Which crop to send for naming |

- **They stay separate.** They fail in different places, and one number
  would hide which one spoke.
- Colour and calm are not expected to say whether an object is real: a
  white object on a white floor is real, only hard to name.

### An object is scored by its best view

A can beside a chair is clear from one side; a leg is clear from none. An
object's score is that of its clearest sightings, not the mean. *Never
seen clear* is then what says another angle is needed.

## What the scores are used for

- **Ranking the kept objects**, and marking those with something above
  them at their own depth.
- **Choosing the crops for naming.**
- **Promotion after fewer sightings** is tried, with low expectations:
  5 sightings is about 2.5 s at 2 frames a second, and the two viewpoints
  are what takes the time.

## Known weak spots

- **A patterned rug** looks like clutter by its edges. Depth says it is
  floor, so calm does not count edges there.
- **A white object on a white floor** has no colour contrast. Depth gap
  does not depend on colour.
- **A can against a wall.** If it touches the wall the proposer has
  already joined the two and there is no candidate to score; if it is
  proposed, there was a gap, and its top is still free.
- **Depth and colour pictures** are assumed to line up; not yet checked.

The tests must include cases of each, so the result says what they cost.

## Test before building

Two tests, the cheap one first.

1. **On what the user has already judged.** Score every sighting of the
   objects judged on `room2` and `hard01`. If *top free* does not
   separate the real objects from the legs and the non-objects, the idea
   is in trouble, and the user has spent no time.
2. **The blind sort.** About 30 objects, two views each, from `disc3`,
   `hard01` and `room2`. The user sorts the 60 views by eye into *clear*
   and *cluttered*, **without seeing the scores**.

**Keep the idea if** the scores match the user's sorting, and clear
candidates are real objects more often than cluttered ones. Colour and
calm are judged against whether the name came out right, not against
whether the object is real.

If it fails, the feature stops there and is closed with the result; no
code enters the package.

## The spec

`spec.md` says Discover proposes "from the depth image alone" and
promotes "at 5 sightings from 2 viewpoints". The tests change neither. If
the idea is kept, a task step rewrites those lines for what was kept.

## Out of scope

- Rejecting candidates by clarity.
- Steering the robot to a better angle for an unclear candidate (a
  `dome_mission` matter).
- Scoring the whole frame.

## How to Demo

**Setup**: the three recordings `disc3`, `hard01` and `room2` and their
scored sheets on the machine the test runs on. For the live part,
`dome_semantic` rebuilt and the discovery unit running as in
`current.md`.

**Steps**:
1. Open `process/04-tasks/results/TF42-results.md`.
2. Read the table of the judged objects of `room2` and `hard01` against
   their scores, side by side.
3. Read the table of the user's sorting against each score, and the share
   of real objects among clear and among cluttered views.
4. If the idea was kept: replay `room2` with clarity on and off, and
   compare the two scored sheets.
5. Open the naming crops of one object and see that the ones sent were
   the clearest.

**Expected output**: the real objects score a free top and the legs and
the post do not; the scores agree with the user's sorting. With clarity
on, the replay keeps every object the chain kept before, ranks the
free-standing ones first, and sends the clearest crops for naming.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
