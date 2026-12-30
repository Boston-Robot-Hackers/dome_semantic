# F39 — Label-free object discovery on the robot: the merged design

**Priority**: not set (only the user ranks; `stack/backlog-rank.md` is untouched)

**Date Created:** 2026-12-20

**Done:** yes

**Tasks File Created:** yes

**Tests Written:** yes

**Test Passing:** yes

**Closed 2026-12-30 (user, D78).** The live pipeline, the model server and naming are built and scored; the hard cases and the proposals not built went to F45. Not shown on the robot: an object taken away disappearing (tested; TF45.7).

**Description**: Run the merged design's geometric chain live in
`dome_semantic`, as the spec's *Discover* behaviour: find the objects on the
floor from the depth image, with no list of classes, while the robot drives.
Then try the parts of the design that are still hypotheses: the Mac as a
model server (H0), appearance as a second proposer (H3), and naming (H5).
Follows F38, which showed the geometry works offline.

## Why

- **F38 answered yes, for geometry** on `disc1` and `disc3`: the proposer,
  the corrected path, the distance gate, promotion and the wall test find
  every placed object, one object each.
- **The merged design** (`process/02-doc/object-identification-merged-design.md`)
  set F38 beside a from-scratch proposal and tested the proposal's ideas on
  recordings (`prototype-new/results.md`):
  - **H1, seeing through, is kept.** It removes an object when more frames
    see past its place than see it. No placed object was lost on any of
    three recordings, the held-out `sun01` included; of 25 removals judged
    by eye, 23 were right.
  - **H2 (footprint overlap) and H4 (subpixel depth) are dropped.**
- **Everything so far runs offline,** over a whole recording, with the
  robot's path corrected afterwards from the saved posegraph. A robot that
  is to use the objects needs them while it drives.

## Scope

- **The live chain, in this package:** proposer, placement in `map`, the
  distance gate, promotion, H1 removal as frames arrive, the wall test. The
  pure parts are ported from `prototypes/` and `prototype-new/`, with the
  same numbers.
- **Placement that survives slam's corrections.** Sightings are kept
  relative to the robot, with their stamps, so they can be placed again when
  slam corrects its path; with the poses recorded while driving, one can
  became three objects (F38).
- **Its own output:** discovered objects on a topic of their own, and drawn
  in RViz. `SemanticTargetArray` and the labelled tracker are not changed.
- **H0, H3, H5 and the hard-case recording,** as measurements first, each
  with the pass rule the merged design gives.

## Out of scope

- Changing `SemanticTargetArray` or `dome_mission`'s go-to-label. That
  waits until objects have names (H5) and is a decision for then.
- H2 and H4, unless new evidence reopens them.
- Ranking: only the user changes the rank file.

## Later: showing it on the station (user, 2026-12-20)

- **Each kind can be turned on and off**: the real objects (promoted) and
  the ones that are not (candidates, and those dropped by H1), separately.
- **Each object's stats are shown with it**: for example sightings,
  viewpoints, hit and miss frames, size, when first and last seen.
- **So the TF39.4 message carries them**: the station reads
  `/semantic/discovered`, not the RViz markers, and needs the status and
  the counts for every object, not only the promoted ones.

## How to Demo

**Setup**: the robot on the floor with a few objects placed and written on a
sheet; `dm slam` running with discovery on.

**Steps**:
1. Drive the robot by hand round the objects.
2. Watch the discovered objects in RViz as it drives.
3. Walk an object away, or look at a false object from a new side.

**Expected output**: each placed object appears once, near its sheet
position, within a few seconds of being seen from two viewpoints; an object
that is taken away, or was never there, disappears once the camera has seen
past its place more often than it saw it.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
