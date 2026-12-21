# F40 — Discovery improvements to try

**Priority**: not set (only the user ranks; `stack/backlog-rank.md` is untouched)

**Date Created:** 2026-12-21

**Done:** no

**Tasks File Created:** yes

**Tests Written:** no

**Test Passing:** no

**Description**: Changes to the label-free discovery chain (F39) that came
out of the review of its code on 2026-12-21. Each is an *element*: one
idea, tried on recordings beside the chain as it is, and kept only if it
does better. Elements are added here as the user and Claude talk the
review through; so far there are three.

## Elements

### E1 — Bounded evidence

**The hole.** Evidence is counted over an object's whole life in the
catalogue, and never expires:

- **H1** drops an object when its lifetime misses pass its lifetime hits
  (`see_through.is_dropped`). A can watched for five minutes at 2 frames a
  second has about 600 hits; taken away, it needs about 600 see-through
  frames before it is dropped.
- **Position** is the mean of every sighting ever made
  (`TrackedObject.xy_m`), so an object that is nudged ends up between its
  old place and its new one.

**The idea.** Give each object a score with a floor and a ceiling, as an
occupancy grid does for each cell. A hit raises it, a miss lowers it, and
it stops at the limits. An object seen for ten minutes sits at the
ceiling, not at 1200, so a fixed number of see-through frames brings it
down, however long it was watched. The same in the other direction: a
dropped object comes back after a fixed number of hits.

- **The other form:** a window over the last N votes; older ones fall off.
- **The cost:** a tighter limit reacts sooner and is fooled sooner, for
  example by a person walking past.
- **Position:** from the recent sightings only, in the same spirit. Which
  form (a window, or a weight that fades) is decided in the task.

**Kept if** an object taken away mid-run is dropped within a stated number
of frames of the robot looking at its place, and no placed object is lost
on `disc3` or `sun01` that the chain keeps today.

### E2 — H1's depth slack follows the camera's real error

**The hole.** A frame is a hit when a tenth of the object's window is
"present", and "present" allows two depth steps of slack
(`SeeThroughTuning.tolerance_steps`). A step grows with the square of the
range: the slack is about 0.06 m at 1 m and 0.23 m at 2 m. Seen from 2 m,
anything standing within about 0.34 m of a can's centre counts as seeing
the can. A far glance gives a hit as easily as a near look, and so keeps
a false object alive. Object 30 of `live1221c` (nothing there; 27 hits, 0
misses) may be this; not checked.

**The idea.** Make the slack what the camera's depth error is at each
range, measured on the recordings, in place of a flat two steps. One
number changes; no new rule; far frames still vote.

**Considered and left out (user, 2026-12-21):**

- **A range cap on votes:** the robot would have to drive close to every
  object.
- **Far views propose, only near views confirm:** too complicated.
- **Weighting votes by range:** held back; tried only if the tighter
  slack turns out too strict at range.

**Kept if** false objects that survive today are dropped (30 in
`live1221c` among them, if this is its cause), and no placed object is
lost on `disc3` or `sun01` that the chain keeps today.

### E3 — Join large neighbours

**The hole.** The gate is a circle round the object's centre, its radius
the object's size held between 0.20 and 0.40 m (`objects.gate_for`). A
sighting is the centre of the face the camera sees, so on anything larger
than about 0.4 m the sightings from its ends and sides fall outside the
circle and start objects of their own. In `live1221c`, 52 and 69, and 50
and 68, look like one thing each in two pieces.

**The idea.** Leave the gate alone. After the joining pass, one more
pass joins two neighbouring objects **only when both are large**; small
ones never take part, so a can beside a box or a wall stays its own
object. What "large" and "neighbouring" mean in metres is set in the
task, from the recordings.

**Considered and left out (user, 2026-12-21):**

- **Raising the 0.40 m limit:** large objects and wall pieces then
  swallow a can beside them (F38: a can joined the wall end 0.3 m behind
  it), and a long thing such as a couch still splits.
- **Distance to the object's footprint, not its centre:** right in
  principle, but it changes the gate, the joining pass and the wall test;
  too pervasive.

**Kept if** the split pairs of `live1221c` come out as one object each,
and every listed object on `disc1`, `disc3` and `sun01` is still one
object of its own.

## To measure, after E1 and E3

**The cost of a long run (user, 2026-12-21: note it, measure later).**
The catalogue had 84 objects after 4 minutes of `live1221c`, and every
sighting is kept. Each placed frame votes on every object, and each
sighting is compared with every object.

- **E3 makes it smaller:** joined pieces become one object.
- **E1 does not:** a dropped object is a status, not a deletion. It stays
  in the catalogue with its sightings, on purpose, so that its noise does
  not start a new object.

So after E1 and E3, measure the time to place a batch against the number
of objects and the length of the run. Only if it still rises too far is
an element added.

**The first thing to try then: prune the long dropped (user,
2026-12-21).** Delete an object that is dropped and has had no sighting
for a long time. A real room holds 20 or 30 objects, so the catalogue
should stay near that.

- **Not a fixed limit on the number of objects:** once full, something
  must be thrown out, and a real object could lose its place to noise.
- **Only the old ones:** a dropped object is kept so that its noise joins
  it and does not start a new object; one whose noise has stopped is safe
  to delete.
- **Also possible:** a limited number of sightings kept for each object.

## Left out of F40

- **Placing sightings again after a loop closure (user, 2026-12-21):**
  skipped. `Sighting` keeps only map positions and nothing listens for a
  closure, so after one, old objects stay put and duplicates form beside
  them. No closure has happened on any drive so far.

- **The lidar as a second proposer (user, 2026-12-21).** It scans above
  the things on the floor that discovery is for, so it can neither find
  them nor rule them out; it would only add taller things.

## The spec

The spec's *Discover* says an object is removed "when more frames see past
its place than see it". If E1 is kept, that line changes with it.

## Out of scope

- The chain's other stages, until an element for them is added here.
- Ranking: only the user changes the rank file.

## How to Demo

**Setup**: the robot on the floor with a few objects placed; slam and
discovery running, as in F39's demo.

**Steps**:
1. Drive round the objects until each is promoted, and keep one in view
   for a few minutes.
2. Take that object away.
3. Drive so the camera looks at its place.

**Expected output**: the object is dropped within a few seconds of the
camera seeing its place empty, however long it had been watched; the
others stay.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
