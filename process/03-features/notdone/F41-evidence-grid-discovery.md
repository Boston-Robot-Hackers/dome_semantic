# F41 — Discovery from an evidence grid: a different core, tried offline

**Priority**: not set (only the user ranks; `stack/backlog-rank.md` is untouched)

**Date Created:** 2026-12-21

**Done:** no

**Tasks File Created:** yes

**Tests Written:** no

**Test Passing:** no

**Description**: Try a different core for label-free discovery, offline,
beside the chain of F39. Today's chain keeps a *list of objects* and
decides, for each sighting, which object it belongs to. The alternative
keeps a *grid of the floor*: each cell holds a bounded score for
"something stands here", every depth reading moves the score of the cell
it ends in, and objects are read off the grid as blobs of high cells.
Asked for by the user on 2026-12-21, as a possible large step in cost and
quality; a first design is below. Nothing is built into the package until
the offline comparison says it is better.

## Why it might be a large step

One structure answers several holes found in the review of 2026-12-21,
each of which F40 patches one at a time:

| Hole in today's chain | In the grid |
|---|---|
| Evidence counted for the whole run (F40 E1) | The score is bounded; a fixed number of readings overturns it |
| A moved object ends between two places (F40 E1) | Old cells empty, new cells fill |
| Anything over 0.4 m breaks up (F40 E3) | A couch is a long blob; there is no gate |
| Cost rises with the run (F40, to measure) | Cost follows the floor's area, not the run's length |
| A real object against a wall is ruled out | The wall's cells are masked; the object's cells beyond them stay |
| H1 votes only on objects that already exist | Every reading of bare floor counts, from the first frame |

## What stands against it

**The merged design chose against this**
(`object-identification-merged-design.md`, stage 3). The proposal's "cells
on the map that vote" was set aside, untested, because it "would smear
exactly as the old tracker did"; and H2 measured that a can's footprint
smears over about half a metre, so that joined footprints swallow
neighbours.

**Why it may still work, as a hypothesis:**

- **H2 joined footprints and never took anything away.** A grid with
  evidence *against* erases smear: the cells behind a can fill from far
  frames and empty again when a nearer frame sees floor there.
- **The pose error is already dealt with.** F39 places each frame after
  the next key scan; the grid uses the same placed frames.
- **Readings are weighted by range.** Depth error grows with the square
  of the range, so a far reading counts for little (the same measurement
  as F40 E2).

**By the merged design's own rules** this is an untested idea, so it is a
hypothesis: it goes beside the chain, is scored by `score_objects.py` on
the same recordings, and must not need a number fitted to one recording.

## First design

### The grid

- **Cells:** 3 cm, the proposer's own cell, in `map`. A 10 by 10 m floor
  is about 110 000 cells.
- **Each cell holds:**
  - a score, held between a floor and a ceiling;
  - the greatest height seen standing there;
  - which of 8 directions it has been seen from (one bit each), for the
    viewpoint rule.

### What one depth frame does

Only frames already placed by a key scan are used, as today.

```
update_grid(grid, depth_mm, camera_in_map)
  In:  grid           the cells, in map
       depth_mm       one depth picture, millimetres, 0 = no reading
       camera_in_map  where the camera was, after placement
  Out: grid, changed in place

  points = every reading as a point in map      (as the proposer does)
  drop readings on depth borders, in the left band, outside 0.3 to 2 m
  weight = 1 / (depth error at that range)      (far readings count less)
  for each point:
      cell = the cell under it
      if height < 0.04 m:                        floor was seen here
          cell.score -= weight
      else if height <= 1.0 m:                   something stands here
          cell.score += weight
          cell.height = max(cell.height, height)
          cell.seen_from |= direction from cell to camera
  hold every score within its limits
```

**The point of the design is the first branch:** a reading that lands on
the floor is direct evidence that nothing stands in that cell. Today's H1
must first have an object, then project a cylinder and count pixels
through it. Here bare floor simply counts against, everywhere, with no
object needed.

**Later, if needed:** a ray that passes *through* a cell lower than the
height recorded there, and ends further on, also counts against. That
catches an object taken away from in front of a wall, where no floor is
seen. It costs a walk along each ray, so it is left out of the first try.

### Objects from the grid

At each key scan, as today:

1. **Mask** the cells within reach of a long wall of slam's map, and the
   cells slam has not seen (the two rules of `structure.py`, applied to
   cells, not to an object's centre).
2. **Blobs:** cells above a threshold that touch form one object
   (`scipy.ndimage.label`, as the proposer already does on each frame).
3. **Each object** has its cells, so a true footprint and centre; its
   height; and its viewpoints, the directions seen over all its cells.
4. **Promoted** when it has stood above the threshold from at least two
   directions.
5. **Identity:** a blob takes the id of the earlier blob it overlaps most;
   a new id if none. Splits and joins are the part most likely to need
   care.

The message (`DiscoveredObjectArray`) need not change: status, centre,
size, height, viewpoints. Hits and misses become the score.

### Cost

- **A frame:** the proposer today turns the picture into points, grids
  them and labels them (51 ms on the Pi). The grid update is the first two
  of those and no labelling.
- **A key scan:** one labelling of the whole grid, a few milliseconds.
- **Gone:** the comparison of each sighting with each object, the joining
  pass, and each frame's vote on each object, which are what grow with
  the run today.

### Loop closure (not in the first try)

Keep each key scan's evidence as a small list of cells in that scan's own
frame; the grid is their sum at slam's current poses, and is summed again
when slam moves old scans. This is the answer to the review's item 3,
which the list of objects cannot give without the same bookkeeping.

## Where it may fail

- **Smear after all.** If evidence against does not clear the cells
  behind a can, blobs join their neighbours as H2's footprints did. The
  can 10 cm from a wall (`wall1a`) and the close pairs are the test.
- **Small things.** A can is two cells across. The threshold that keeps
  it may also keep noise.
- **Floor at range.** At 2 m the floor is seen at a flat angle and its
  depth is rough; floor readings may land above the cut, and standing
  readings below it.
- **Identity.** A blob that splits and joins from one key scan to the
  next gives ids that do not hold.

## Scope

- **Offline, in a prototype folder,** on `disc1`, `disc3`, `sun01` and
  `wall1a`, and on F40's recording of an object taken away if it exists
  by then. The corrected path and the scorers are the ones F38 and F39
  used.
- **The decision** between the grid and the chain is the user's, on the
  numbers.

## Out of scope

- Any change to `dome_semantic/discovery/`, the node or the message,
  until that decision.
- Loop closure, and rays passing through cells: designed above, not
  built in the first try.
- Naming (H3, H5): unchanged by this; a blob's cells give a better crop
  than a cylinder, which is noted, not built.

## F40

If the grid passes, F40's E1, E3 and its cost measurement are not needed;
E2's measurement of depth error by range is used by both. **So the
offline try here is worth doing before E1 and E3 are built.** That is a
proposal on order, not a ranking.

## How to Demo

**Setup**: the recordings and their answer sheets; the prototype.

**Steps**:
1. Run the grid over `disc3` and `sun01`.
2. Open the picture of each grid, with the listed objects marked.
3. Read the score table: the chain and the grid side by side.

**Expected output**: each listed object is one blob near its place; the
table shows no more false objects than the chain leaves after H1 and the
wall rule; the time for a frame on the Pi is no more than the proposer's.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
