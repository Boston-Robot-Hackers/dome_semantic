---
system: "Depth images and the robot's path go in; a list of objects on the map comes out"
checked: "2026-12-18"
touches:
  - prototypes/proposer.py
  - prototypes/bag_reader.py
  - prototypes/posegraph_reader.py
  - prototypes/associate.py
  - prototypes/structure_map.py
  - prototypes/score_objects.py
---

# Depth images and the robot's path go in; a list of objects on the map comes out

## The problem

The robot should be able to say what stands on the floor of a room without
being told what kinds of things to look for. Nothing in the camera's
picture says "object". There are only distances, one per pixel, and the
robot's belief about where it was when it took each picture.

Both are wrong in their own way. The distances are noisy, missing in
places, and smeared at the edges of things. The robot's belief about where
it was drifts, and is only put right later, when the robot recognises a
place it has seen before.

The tracker that runs on the robot today shows what happens if the second
problem is ignored. A single can, seen over a few minutes, became three
separate targets on the map, because the robot's idea of its own position
shifted between sightings. This system is built to avoid that, and to do it
for any object, not only cans and cups.

It runs offline today, on a recording, in prototypes. Everything below is
measured on one recording, `disc1`: 282 seconds of driving around one room
with five objects placed on the floor and their positions written on a
sheet.

## The chain

```mermaid
flowchart LR
  D[depth image] --> P[1 proposer]
  P -->|candidates, in the robot's frame| A[3 anchoring]
  G[saved posegraph + odometry] --> C[2 corrected path]
  C -->|where the robot really was| A
  A -->|sightings on the map| S[4 association]
  S -->|objects| R[5 promotion]
  R -->|promoted objects| W[6 structure check]
  M[saved occupancy map] --> W
  W --> O[objects, each marked free-standing or wall]
```

| Stage | Takes in | Hands on | Assumes about what it receives |
|---|---|---|---|
| 1 Proposer | one depth image | candidates: boxes standing on the floor, in the robot's frame | the floor is flat and at a known height below the camera; the depth is right to a few centimetres within 2 m |
| 2 Corrected path | the posegraph slam saves at the end, and the odometry | the robot's corrected pose at any moment | slam's final answer is the truth; the correction changes slowly between the poses slam kept |
| 3 Anchoring | candidates, and a pose for each moment | sightings: a point on the map plus where the robot stood | each candidate's centre is the object's centre |
| 4 Association | every sighting of the run | objects: groups of sightings | the world does not change during the run; a sighting of one object lands within about the object's own size of its other sightings |
| 5 Promotion | objects | the objects that count | noise repeats from one spot, real things are seen from more than one |
| 6 Structure check | promoted objects, and the saved occupancy map | each object marked as on a wall or not | walls and long fixed things are long pieces on the map; free-standing objects are short ones |

The assumptions in the last column are where the interesting failures come
from. Most of the faults found so far start in one stage because the stage
before it broke one of these.

## Vocabulary

| Term | Meaning |
|---|---|
| **Robot's frame** | Coordinates fixed to the robot at one moment: x ahead, y to the left, z up, the origin on the floor under the robot's centre. Metres. |
| **Map frame** | Coordinates fixed to the room, as slam lays it out: the origin and x axis are where the robot started and was facing. Metres. The sheet uses a different layout: map (x, y) is sheet (−y, x), so the Diet Coke can at sheet (1.5, −1) is at map (−1.0, −1.5). |
| **Odometry** | Where the wheels say the robot is. Smooth, but drifts without limit. |
| **Pose** | Position on the floor and heading: (x, y, angle). |
| **Key scan** | A moment slam kept for its map, about one each 0.3 m of driving. `disc1` has 25. |
| **Corrected path** | The robot's pose over time as slam believes it at the end of the run, after every correction. |
| **Recorded path** | The robot's pose over time as slam believed it at each moment while driving. |
| **Candidate** | One thing the proposer found in one depth image: a box on the floor with a centre, width, depth and height. |
| **Sighting** | A candidate placed on the map, with the robot's position at that moment and the candidate's size. |
| **Object** | A group of sightings taken to be one thing. Its centre is the mean of its sightings. |
| **Gate** | How far from an object's centre a new sighting may land and still join it. Metres. |
| **Viewpoint** | A distinct place the robot saw an object from. |
| **Promoted** | Seen well enough to count: enough sightings from enough viewpoints. |

## The example: the Diet Coke can

The can stands at sheet (1.5, −1), map (−1.0, −1.5). It is 12 cm tall.

The robot saw it on and off from 31 s to 170 s into the run, from 0.31 m to
1.75 m away. The numbers below were produced by running the prototype code
on `disc1`, one frame in five (two a second), with the code as it stands.
Where a number comes from the results file instead, it says so.

## Stage 1: the proposer

**The idea.** Turn every pixel with a distance into a point in the robot's
frame. Throw away the points that are floor (lower than 4 cm), too high, too
near or too far. Look at what is left from above, on a grid of 3 cm cells.
Cells with points in them that touch each other form a cluster. A cluster
is a candidate if it is big enough, small enough, stands on the floor, and
is wholly in view.

Looking from above is the key decision. In the picture a can stands in
front of the wall behind it, and the two touch. From above, the gap between
them is visible.

**The example at this stage.** One frame, 43.8 s into the run, with the
robot about 1.1 m from the can. The can is the white patch at the right.

![The can in one depth frame](img/can-depth-frame.png)

| Step | What is left |
|---|---|
| Pixels in the image | 230,400 (640 × 360) |
| With a distance reading | 178,969 |
| After dropping pixels on depth borders | 139,563 |
| Points that are floor (under 4 cm) | 85,305, dropped |
| Points above 1 m | 3,156, dropped |
| Points kept, after the range limits too | 13,586 |
| Clusters on the grid | 24 |
| Dropped: fewer than 40 points | 15 |
| Dropped: in the left band or on an edge | 5 |
| Dropped: does not reach the floor | 3 |
| Kept | **1: the can** |

The candidate: 0.985 m ahead and 0.423 m to the right, 1.07 m away;
8.5 cm wide, 9.1 cm deep, 11.8 cm tall; 1,772 points.

Two steps need explaining.

- **Depth borders.** Along the outline of a near thing, the camera reports
  distances part-way between it and what is behind. Those points hang in
  the air and, from above, bridge the gap to the wall. A pixel is dropped
  when its 3 × 3 neighbourhood spans more than 5 cm of depth.
- **Wholly in view.** A cluster that touches the top, left or right of the
  image is cut off, so its size is unknown; a wall is the usual case. The
  left side of the depth image is also poor much further in, probably
  because only one of the camera's two lenses sees it *(inferred)*: the
  first 60 of 640 columns have
  a reading in under two thirds of their pixels, against over four fifths
  in the middle. A cluster that reaches into those 60 columns is dropped
  too. The bottom edge is not tested, so a near object cut off at the
  bottom is still proposed.

**What it depends on.** Floor cut 4 cm; ceiling 1 m; range 0.3 to 2.0 m;
depth-border step 5 cm; grid cell 3 cm, a cell counting with 3 points; 40
points a cluster; lowest point within 10 cm of the floor; size 5 cm to
1.5 m; edge margin 3 pixels, left band 60.

**What it gets wrong on its own.**

- **Low things.** Anything under 4 cm is floor. A 6 cm ball keeps only
  its top 2 cm, which looks much like a strip of floor noise.
- **Things close in front of other things.** A can 10 cm in front of a wall
  end merges with it in most frames: the gap is one or two grid cells,
  about the depth error at 1.5 m.
- **Big things near the robot.** Anything that fills the view touches an
  edge and is dropped whole. Two record sleeves 0.65 m from the robot were
  dropped this way, and only slivers of what stood behind them got through.
- **Strips of floor.** A thin band of floor at the very bottom of the
  image, or along the line where the floor meets the wall, sometimes reads
  4 to 7 cm high and becomes a candidate.
- **The centre is biased toward the robot.** Only the near face is seen, so
  the box's centre is nearer the robot than the object's, by up to half the
  object's depth. *Inferred from the geometry; not measured.*

## Stage 2: the corrected path

**The idea.** While driving, slam publishes where it believes the robot is.
When it recognises a place, it corrects its whole past path, but it never
publishes the corrected past. The corrected path exists only in the
posegraph file slam saves with its map.

That file is a binary archive with no documented reader. The reader finds
what it needs by value: for each key scan it looks for the odometry pose
the bag recorded at that scan's time, and the corrected pose is stored
right after it. Each key scan then gives a *correction*: the transform that
moves the odometry pose onto the corrected pose. Between key scans the
correction is interpolated in time.

**The example at this stage.** `disc1` has 25 key scans, from 25 s to
222 s. How far the recorded path is from the corrected one:

| Time | Recorded minus corrected |
|---|---|
| 25 s | 0.20 m, 3.2° |
| 48 s | 0.06 m, 1.0° |
| 77 to 131 s | about 0.01 m |
| 172 s | 0.05 m, 1.0° |
| 222 s | 0.16 m, 1.0° |

At 43.8 s, the can's frame, the robot's corrected position is map
(−0.54, −0.50), and the two paths are 1 cm apart.

**What it depends on.** No thresholds. It depends on the file layout of one
build of slam, and stops with an error if a key scan's pose is not found
exactly once.

**What it gets wrong on its own.**

- **Between key scans it is a guess.** The interpolation has not been
  checked against anything independent.
- **It only exists at the end.** The whole run must be over, and the map
  saved, before any sighting can be placed. On the robot, live, this
  stage would have to work differently.

## Stage 3: anchoring

**The idea.** A candidate is kept in the robot's own frame, with the time
it was seen. Only then is it put on the map, by multiplying it by the
robot's pose at that time. Because the candidate is stored relative to the
robot, it can be placed again with any version of the path: the recorded
one, or the corrected one.

```text
for each candidate (time t, point p in the robot's frame):
    robot_pose = correction(t) × odometry(t)
    sighting   = robot_pose × p          # a point on the map
    keep (sighting, robot_pose's position, size, height)
```

**The example at this stage.** The 43.8 s candidate lands 0.14 m from the
sheet position with the recorded path and 0.13 m with the corrected path.
That frame is in the quiet middle of the run. Across all 154 of the can's
sightings, the corrected path moves each one by:

| Seen | Sightings | Median move | Largest move |
|---|---|---|---|
| 31 to 60 s | 42 | 0.065 m | 0.14 m |
| 60 to 100 s | 15 | 0.045 m | 0.15 m |
| 100 to 140 s | 41 | 0.013 m | 0.07 m |
| 140 to 170 s | 56 | 0.147 m | 0.24 m |

The sightings late in the run move most, by up to 0.24 m: twice the can's
width.

![Sightings near the can and the box, placed with each path](img/anchoring-can-and-box.png)

The picture is drawn in the sheet's layout, x to the right and y up. Grey
dots are sightings, blue rings the sheet positions with a 0.25 m radius,
green rings the promoted objects with their sighting counts.

**What it depends on.** Nothing of its own: only on stages 1 and 2.

**What it gets wrong on its own.** It is only as good as the path and the
candidate's centre. The bias of stage 1 travels through unchanged.

## Stage 4: association

**The idea.** Take the sightings in time order. Each one joins the nearest
object whose centre is within that object's gate; if none is, it starts a
new object. An object's centre is the mean of its sightings so far.

The gate is the object's own size, held between 0.20 m and 0.40 m. A fixed
gate smaller than an object cannot hold it together: each side of a 0.3 m
box, seen from a different direction, lands more than 0.2 m from the last.
"Nearest" is measured in gates, not metres, so a small object beside a big
one is not outbid by distance alone.

When every sighting is placed, a joining pass merges any two objects whose
centres are closer than the *smaller* one's gate, until none are.

```text
for each sighting s, in time order:
    best = the object o with the smallest distance(o, s) / gate(o)
    if that ratio <= 1: add s to best
    else:               start a new object with s
repeat: join two objects closer than min(gate(a), gate(b))
until no pair is that close
gate(o) = clamp(size of o, 0.20 m, 0.40 m)
```

**The example at this stage.** With the corrected path, the can is one
object: 154 sightings, centre at map (−0.89, −1.57), 0.13 m from the sheet
position. Its sightings scatter 0.060 m around their centre (the root mean
square). Its size, the median of its sightings' sizes, is 0.12 m, so its
gate is the 0.20 m floor.

Of 2,174 candidates in the run, association makes 63 objects.

**What it depends on.** Smallest gate 0.20 m, largest 0.40 m; the object's
size is the median of its sightings' largest dimension.

**What it gets wrong on its own.**

- **One long thing is several objects.** A wall or a row of things longer
  than about 0.8 m comes out as two or three, because its pieces are
  further apart than the 0.40 m cap.
- **Moved things.** It assumes nothing moves. A can knocked over during
  the run became a second object 0.34 m from the first.
- **Order matters.** It is greedy and goes once through the sightings in
  time order; an early bad sighting can pull a centre and change what joins
  later. *Inferred from the method; not measured.*

## Stage 5: promotion

**The idea.** An object counts when it has at least 5 sightings from at
least 2 viewpoints. Two sightings are different viewpoints when the robot
stood at least 0.5 m apart, or when the directions from the object to the
robot differ by at least 30°. Noise and odd reflections tend to repeat when
the robot looks from one spot; a real thing is still there from another.

**The example at this stage.** The can has 5 viewpoints and is promoted.

Of the 63 objects, 25 are promoted. Four of the five on the sheet are among
them. The fifth, the blue ball, has 24 sightings from a single viewpoint:
the robot drove past it once, from 1.05 m down to 0.63 m, all in one
direction. It is correctly not promoted, since the rule cannot tell one
pass at a real ball from one pass at noise.

**What it depends on.** 5 sightings, 2 viewpoints, 0.5 m, 30°.

**What it gets wrong on its own.** It depends on the route, not only on
the object. Something the robot passes once is never promoted, however
clearly it was seen.

## Stage 6: the structure check

**The idea.** Many promoted objects are walls: the proposer sees the end of
a wall, or a short stretch of one, as a compact thing on the floor. The
lidar map already holds the walls. But a plain "is this spot occupied on
the map" test also removes real objects, because the lidar sees anything
tall enough, including the box.

What differs is length. Occupied cells of the map that touch are grouped
into pieces. An object is on a wall when the nearest occupied cell is
within 0.15 m and that cell's piece is at least 0.40 m long, measured as
the longer side of the piece's bounding box. A box is a short piece; a wall
is a long one.

**The example at this stage.** The map has 5 cm cells, 941 of them
occupied. The nearest occupied cell to the can is 0.48 m away, so the can
is free-standing. The box *is* on occupied cells, 0.03 m away, but its
piece is 0.25 m long, so it is free-standing too.

On the earlier count, before the left band was dropped, it set aside 10 of
the 11 promoted walls and none of the sheet objects *(results file)*.

**What it depends on.** Reach 0.15 m; a piece of 0.40 m or more is
structure. The map's own 5 cm cells.

**What it gets wrong on its own.**

- **A row of things is a wall.** Two record sleeves standing side by side
  make a piece 0.65 m long, and both their objects are marked as wall.
- **The map breaks walls into short pieces.** A wall sitting on a piece one
  cell long passes for an object.
- **It uses the map as saved at the end.** A thing moved during the run is
  wherever the lidar saw it last.

## Failures that cross stages

| Starts in | Shows up in | What happened | The case |
|---|---|---|---|
| Proposer: junk depth in the left band | Promotion | Three junk sightings landed beside the ball 170 s after it was seen, and gave it a false second viewpoint. It was promoted by luck. | The blue ball, before the left band was dropped |
| Proposer: a can merges with the wall behind | Association | Merged sightings are 0.29 m across, so the can's size, and with it its gate, is more than twice a can's. A bigger gate takes in more of what is nearby. | The Fresca can: size 0.29 m, against 0.12 m for the Diet Coke can |
| Corrected path, when not used | Association | With the recorded path, the can's sightings scatter further (0.103 m against 0.060 m) and the box comes out 0.25 m or more from where it is. | Recorded path: the box has no promoted object within 0.25 m of the sheet position; corrected: one, with 80 sightings |
| Corrected path, when not used | Hidden by association | Without the joining pass the recorded path splits the can into three objects (88, 73 and 5 sightings). The joining pass glues two of them together. Association can make a bad path look better than it is. | The can, recorded path, with and without the joining pass |
| Proposer: big things near the robot are dropped whole | Association, then structure check | The proposer rejects two record sleeves that fill the view; slivers of a dehumidifier behind them become an object in the wrong place. When the sleeves are proposed from further off, the structure check calls them a wall, because the lidar saw them as one long piece. | The sleeves and the dehumidifier near the robot's start |
| The route | Promotion | An object passed once has one viewpoint and is never promoted. | The blue ball, after the left band was dropped |
| The world: a can knocked over | Association, then promotion | A second object, real but not on the sheet, promoted with 37 sightings from 2 viewpoints. | The knocked-over can, 0.34 m from the Diet Coke can's sheet position |

## The numbers, system-wide

| Number | Stage | Value | Larger | Smaller | How chosen | Also affects |
|---|---|---|---|---|---|---|
| Floor cut | 1 | 4 cm | fewer floor strips; lose low objects | more floor noise | carpet roughness, from one run | promotion: low objects get fewer sightings |
| Ceiling | 1 | 1 m | more of furniture tops | lose tall things | a guess | — |
| Range | 1 | 0.3 to 2.0 m | more speckled far depth | fewer sightings | depth quality, from one run | promotion: viewpoints |
| Depth-border step | 1 | 5 cm | more objects merge with walls | holes in objects | best of 3, 5 and 10 cm on one run | association: merged sizes set gates |
| Grid cell | 1 | 3 cm | close things merge | objects break up | about the depth error at 2 m | — |
| Points a cell | 1 | 3 | gaps open | stray points bridge gaps | one run | — |
| Points a cluster | 1 | 40 | lose far, small things | more noise | a guess | — |
| Base height | 1 | 10 cm | shelves and seats get in | lose objects on uneven floor | one run | — |
| Size band | 1 | 5 cm to 1.5 m | — | — | the design | association: size sets the gate |
| Left band | 1 | 60 columns | lose objects at the left of view | junk depth gets in | measured on one run | promotion: junk viewpoints |
| Smallest gate | 4 | 0.20 m | neighbours merge | a path error splits an object | one run | **anchoring**: must cover the path error |
| Largest gate | 4 | 0.40 m | a long thing swallows its neighbours | big objects split | fitted to one run | **structure check**: see below |
| Sightings to promote | 5 | 5 | lose things seen briefly | more noise promoted | the design | — |
| Viewpoints to promote | 5 | 2 | lose things passed once | more noise promoted | the design | the route |
| Viewpoint distance | 5 | 0.5 m | fewer viewpoints | more | the design | — |
| Viewpoint angle | 5 | 30° | fewer viewpoints | more | the design | — |
| Structure reach | 6 | 0.15 m | objects near walls removed | walls missed | one run | — |
| Structure length | 6 | 0.40 m | short walls missed | boxes removed | between the box (0.25 m) and the shortest wall (0.45 m), one run | association's largest gate |

**Two numbers govern the same thing.** The largest gate (0.40 m) and the
structure length (0.40 m) both decide what a long object is. Anything
longer than about 0.4 m is broken into several objects by association, and
then each piece is set aside by the structure check if the lidar saw it as
one long piece. They were chosen separately, and that they are equal is a
coincidence, not a design.

**One number must cover another stage's error.** The smallest gate has to
be larger than the scatter the path leaves in an object's sightings. With
the recorded path it is not, for the box.

## What was tried and rejected

- **Clustering in the image instead of from above.** In the image a can
  touches the wall behind it; from above the gap shows.
- **A fixed 0.20 m gate.** The 0.3 m box came out as four objects and the
  Fresca can as two.
- **A gate of half or three quarters of the object's size.** The box stayed
  split, in four and in three.
- **A gate with no upper limit.** The middle box took in a neighbour and
  its centre moved from 0.05 m to 0.13 m off.
- **Joining on the larger object's gate.** The Fresca can joined the wall
  end 0.3 m behind it, and moved 0.15 m off.
- **A plain occupancy test for walls.** It removes the box, the column, the
  desk and a chair leg as well as the walls.
- **A right-hand band like the left.** It cost the box and the middle box
  sightings and removed nothing false.
- **Depth-border steps of 3 and 10 cm.** 3 cm is slightly better on this run
  but too close to the depth noise; 10 cm removes less.

## What is not known

- **Everything was fitted to one recording** of one room with five objects.
  Every "one run" in the table above needs a second recording.
- **Four false objects are left,** from strips of floor at the bottom and
  far end of the view. The filter that removes them also costs the ball
  sightings.
- **An object behind the box**, 0.3 m behind it on the same line of sight,
  is promoted with 25 sightings and is not explained.
- **The interpolation between key scans** has not been checked.
- **How large the stage-1 bias toward the robot is,** and whether averaging
  over viewpoints cancels it.
- **How this works live,** when the corrected path is not yet known and
  promotion cannot wait for the end of the run.

## Where it lives

All paths are under `prototypes/`.

| Stage | File | Functions |
|---|---|---|
| Reading the recording | `bag_reader.py` | `Session`, `Session.frames`, `PoseTrack` |
| 1 Proposer | `proposer.py` | `propose`, `drop_depth_steps`, `depth_to_points`, `cluster_labels`, `describe`, `ProposerTuning` |
| 2 Corrected path | `posegraph_reader.py` | `read_key_scans`, `corrected_odom_track` |
| 3 Anchoring | `score_objects.py` | `collect`, `place` |
| 4 Association | `associate.py` | `associate`, `gate_for`, `join_overlapping` |
| 5 Promotion | `associate.py` | `count_viewpoints`, the end of `associate`, `AssociationTuning` |
| 6 Structure check | `structure_map.py` | `StructureMap`, `StructureMap.is_structure`, `StructureTuning` |
| The whole run, scored | `score_objects.py` | `main`, `report` |
