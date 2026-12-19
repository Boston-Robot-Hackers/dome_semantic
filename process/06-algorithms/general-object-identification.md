---
system: "Depth images and the robot's corrected path go in; a catalogue of the objects on the floor comes out, with no fixed list of classes"
checked: "b88ffa9"
touches:
  - prototypes/proposer.py
  - prototypes/bag_reader.py
  - prototypes/posegraph_reader.py
  - prototypes/score_objects.py
  - prototypes/associate.py
  - prototypes/structure_map.py
---

# General object identification: depth images and the robot's corrected path in, a catalogue of floor objects out

## Abstract

Anything compact that rises from the floor is a candidate, whatever it is.
Each sighting is placed on the map through the robot's path as corrected
after the run, joined with other sightings of the same thing, promoted once
seen from two places, and set aside if it sits on a wall of the lidar map.
On two recordings, 10 of 11 placed objects became one promoted object each;
the eleventh was seen from one place only. Naming objects by text query is
designed but not built: this is an unfinished, offline prototype.

## The problem

The present detector is a trained network with two classes, a can and a
cup. Anything else cannot enter the map: of the six objects placed for the
recording `disc3`, the two boxes and the red block could never be reported
(inferred from the classes, not run). The label also decides which
sightings are one target, so the fix is a new chain, not a new model:
propose without classes, join on position, name last.

## The chain

```mermaid
flowchart LR
  D[depth image] --> P[1 propose]
  P -->|candidates, robot frame| A[2 anchor]
  G[corrected path] --> A
  A -->|sightings on the map| S[3 associate and promote]
  S -->|objects| W[4 structure check]
  M[saved lidar map] --> W
  W -->|free-standing objects| E[5 describe: not built]
  E -->|embeddings| L[6 label by query: not built]
```

| Stage | Takes in | Hands on | Assumes about what it receives |
|---|---|---|---|
| 1 Propose | One depth image; the camera's height and tilt | Candidates: centre on the floor, width, depth, height | The floor is flat and at the height the camera mounting says |
| 2 Anchor | Candidates with their time; the corrected path | Sightings: position on the map, and where the robot stood | The candidate is right relative to the robot at that instant |
| 3 Associate and promote | All sightings of the run | Objects, promoted or not | Pose error is smaller than the gate; one candidate is one thing |
| 4 Structure check | Promoted objects; the saved map | Each object marked free-standing or on a wall | Walls show on the map as long connected runs of occupied cells |
| 5 Describe | An object's best colour crops | A mask and an image embedding | The crops show one thing, and the same thing |
| 6 Label | A text query | Objects ranked by similarity | Text and images are embedded in one space |

## Stage 1: the geometric proposer

**The idea.** Turn every depth pixel into a point relative to the robot,
keep the points that stand above the floor and are near enough to trust,
and cluster them as seen from above, not in the image: seen from above, two
things that stand apart are apart, even when one hides the other in the
picture.

**The data structures.**

- **`depth`**: the depth image, a grid of 360 rows by 640 columns, one
  number per `pixel`: how far away the surface seen through that pixel is,
  along the camera's axis, in millimetres. 0 means no reading: the surface
  was too dark, shiny or plain, or only one of the camera's two lenses saw
  it.
- **`camera`**: the focal length (458 pixels) and the pixel where the
  camera's axis meets the image, which together turn a pixel and its depth
  into a point; and the camera's fixed place on the robot, 0.145 m above the
  floor.
- **`points`**: one point `p` = (`p.x`, `p.y`, `p.z`) per pixel with a
  reading, in metres relative to the robot: x ahead, y to the left, z up
  from the floor. Each keeps its pixel, so a cluster knows where it lies in
  the image.
- **`grid`**: the floor around the robot cut into 3 cm cells, each holding
  how many points lie above it, at any height. A cell with 3 or more is
  occupied.
- **`cluster`**: occupied cells of `grid` that touch, corners included, and
  the points in them. It carries `n_points`, `lowest_z`,
  `largest_dimension` and `at_image_edge` (below).
- **`Candidate`**: the output, one cluster's box: `centre` on the floor,
  `width` (across the view), `depth_m` (along it), `height`, `size` (the
  largest of the three) and `n_points`. The camera sees only the near face,
  so the centre lies nearer the robot than the object's true centre, by up to
  half its depth.

Here they are for the Fresca can in the picture below, from the recording:

```
depth, row 206, columns 226 to 233 (mm):
      0     0     0     0   503   503   503   503
      └── no reading ───┘   └──── the can ────┘

pixel (row 206, column 260), depth 482 mm
      → p: x 0.61 m ahead, y 0.06 m left, z 0.08 m up

grid around the can, points per 3 cm cell
(ahead is up, left is left; the robot is below):
      0     1     0     0     0     0       ← 1 point: under 3, empty
      0     6     3     0     0     0
      0   331   100   385     4     0
      0   241  2163  1570    14     0
      0     0    48   133     0     0
      0     0     0    42     0     0
      → cluster: n_points 5,040
      → Candidate: centre 0.62 m ahead, 0.07 m left;
        width 0.09 m, depth_m 0.12 m, height 0.14 m, size 0.14 m
```

**The algorithm.**

```python
depth = drop_border_pixels(depth, max_spread=0.05)  # 0 where a pixel's 3×3 neighbours span > 5 cm
points = [to_robot(pixel, depth[pixel], camera) for pixel in depth if depth[pixel] > 0]
points = [p for p in points if 0.04 <= p.z <= 1.0 and 0.3 <= hypot(p.x, p.y) <= 2.0]
grid = count_points_per_cell(points, cell=0.03)
for cluster in touching_cells(grid, min_count=3):
    if cluster.n_points >= 40 and not cluster.at_image_edge and cluster.lowest_z <= 0.10 \
       and 0.05 <= cluster.largest_dimension <= 1.5: yield Candidate(cluster)
```

Along the outline of a near thing, stereo depth reports distances between
the thing and what is behind it, and from above those points bridge the
gap. `drop_border_pixels` removes them.

`at_image_edge` drops a thing that runs out of the picture, since only part
of it is seen and its size is unknown; a wall always does. The test uses
the top and right sides of the depth image, and a wide band down the left,
the leftmost 60 of 640 columns, because there the two lenses barely overlap
and depth is missing or wrong. The bottom is not tested: things close to the
robot are cut off there and still count.

![The proposer on one colour picture from disc3](img/proposer-on-photo.png)

*One frame of `disc3`, as the camera saw it, with each cluster's depth
pixels shaded where they fall in the picture (the two images line up within
about 20 pixels). Green: kept, with its largest dimension: the Fresca can
(0.14 m), the red block (0.31 m), and the monitor and desk (0.74 m), which are
real things on the floor too. Orange: clusters of 40 points or more that were
dropped, each reason labelled once. The white tape on the floor is under the
4 cm cut and is not proposed.*

**What it depends on.**

| Threshold | Value | How chosen |
|---|---|---|
| Floor cut | 4 cm | A guess with margin: the floor reads within 6 mm out to 1 m |
| Range band | 0.3 to 2 m | Seen on `disc1`: beyond 2 m, furniture breaks into fragments |
| Grid cell | 3 cm | About the depth error at 2 m |
| Border spread | 5 cm | Best of 3, 5 and 10 cm, fitted to `disc1` |
| Left band | 60 of 640 columns | Measured on `disc1`: depth fill under two thirds there |
| Size band | 5 cm to 1.5 m | A guess, from the design |
| Lowest point | 10 cm | A guess |

**What it gets wrong.**

- **A can 10 cm in front of a wall** merges with it in most frames: the gap
  is one or two cells, about the depth error at 1.5 m.
- **Anything under 4 cm** is floor to it: a pen, a 2 cm piece of trash.
- **Strips of floor** at the bottom of the image and along the far floor line
  read 5 to 6 cm high, and make false candidates.
- **It finds a placed object in about half or more of the frames** that
  show it (46 to 96% on `disc1`, measured before the last two filters);
  some misses are hidden objects.

## Stage 2: anchoring

**The idea.** When slam recognises a place it has seen, it corrects the
robot's whole past path, but the poses it published while driving are never
revised. A sighting placed with those stays where the old pose put it. So
each candidate is kept relative to the robot, with its time, and placed on
the map only at the end, through the corrected path.

**The data structures.**

- **`candidates`**: every `Candidate` of the run, each with the `time` of
  its depth image. Its `centre` is relative to the robot at that time.
- **`pose`**: where the robot is on the floor and which way it faces: x, y
  in metres and a heading. `pose @ point` moves a point given relative to
  the robot onto the map; `pose.position` is the robot's own x, y.
- **`odometry(t)`**: the wheels' own estimate of the pose at time t, recorded
  many times a second. Smooth, but it drifts, and it is never corrected.
- **`key_scans`**: the moments slam kept, about one per 0.3 m driven, read
  from the saved graph. Each `scan` holds its `time`, its `odometry_pose` and
  its `corrected_pose`.
- **`correction`**: for each key scan's time, the shift that moves the
  odometry pose onto the corrected one; zero at the start.
  `interpolate(correction, t)` gives it between key scans.
- **`Sighting`**: the output: `time`, `position` on the map,
  `robot_position` (where the robot stood), `size` and `height`.

```
time          start       key_scans[0]                      key_scans[1]   ...
odometry(t)   known at every moment, drifting
correction    0           corrected_pose · odometry_pose⁻¹  (same)
                          └──── interpolate(correction, t) between ────┘
c in candidates, at c.time, c.centre relative to the robot
      → pose = interpolate(correction, c.time) · odometry(c.time)
      → Sighting.position = pose · c.centre
```

**The algorithm.**

```python
for scan in key_scans:
    correction[scan.time] = scan.corrected_pose @ inverse(scan.odometry_pose)
for c in candidates:
    pose = interpolate(correction, c.time) @ odometry(c.time)
    yield Sighting(time=c.time, position=pose @ c.centre,
                   robot_position=pose.position, size=c.size, height=c.height)
```

The saved graph has no documented format; each key scan's poses are found
in it by searching for its odometry pose by value, which must occur exactly
once.

![One can on disc1, placed with the path as recorded and the corrected path](img/anchoring-diet-coke-can.png)

*The Diet Coke can on `disc1`, 1.2 m around its place on the sheet (black
circle). Dots: sightings, one colour per promoted object; crosses: their
centres. Black: occupied map cells. Recorded path: two objects, of 161 and 5
sightings. Corrected: one, of 154, 0.13 m from the sheet.*

**What it depends on.** Nothing tuned. The path as recorded was up to
0.20 m off the corrected one on `disc1`.

**What it gets wrong.** It can only fix the robot's pose; a candidate wrong
relative to the robot stays wrong. The reader depends on the file layout of
one slam build. The interpolation between key scans has not been checked
against anything independent.

## Stage 3: association and promotion

**The idea.** Take the sightings in time order. Each joins the nearest
object within that object's *gate*, or starts a new one. The gate grows with
the object: a fixed gate smaller than a box cannot hold it together, since
each face, seen from a new side, lands more than 0.2 m from the last. When
all are placed, overlapping objects are joined. An object seen enough times
from enough places is *promoted*.

**The data structures.**

`sightings` is every `Sighting` from stage 2; `s` is one of them.
`objects` is the list being built; `o` is one `Object`:

```
Object
├── sightings     every Sighting joined to it, in time order (154 for the Diet Coke can)
├── centre        mean of their s.position
├── size          median of their s.size
├── gate          size, held between 0.20 and 0.40 m
├── viewpoints    the s.robot_position values that count as different places
│                 (5 for the can): a new one is ≥ 0.5 m from every earlier
│                 one, or seen from a direction ≥ 30° away
└── promoted      True when ≥ 5 sightings and ≥ 2 viewpoints
```

**The algorithm.**

```python
for s in sorted(sightings, key=lambda s: s.time):
    best = min(objects, key=lambda o: dist(o.centre, s.position) / o.gate, default=None)
    if best and dist(best.centre, s.position) <= best.gate: best.add(s)
    else: objects.append(Object([s]))
while pair := first_pair_closer_than_smaller_gate(objects): merge(pair)
for o in objects:
    o.promoted = len(o.sightings) >= 5 and len(o.viewpoints) >= 2
```

"Nearest" is distance divided by the object's gate, so between two objects
at equal distance, the larger one wins the sighting.

**What it depends on.** The gate's limits, 0.20 and 0.40 m, were fitted to
`disc1` and held unchanged on `disc3`; without the upper limit a box absorbs
its neighbour, and merging on the larger gate merges a can with the wall
behind it. The promotion and viewpoint numbers are guesses from the design.

**What it gets wrong.** Geometry only: two things closer than the gate are
one object. A wall or a row of objects comes out as several, since its
pieces are further apart than 0.40 m. Promotion depends on the route: on
`disc1` the 6 cm ball was seen in one pass, from one viewpoint, and is not
promoted. Appearance would help with all three once stage 5 exists.

## Stage 4: the structure check

**The idea.** The proposer reports walls too, and the lidar map already
holds them. But the lidar also sees any object tall enough, so "is the spot
occupied" removes boxes too. What differs is length.

**The data structures.**

- **`saved_map`**: the room as the lidar mapped it, a grid of 5 cm cells,
  each free, occupied or never seen (`disc3`: 135 by 240 cells).
- **`pieces`**: the occupied cells of `saved_map` grouped so that cells that
  touch, corners included, are one `piece`. `piece.length` is the longer side
  of the box around it.
- **`cell`**: one cell of `saved_map`, here the occupied one nearest an
  object.
- **`objects`**: from stage 3; only the promoted ones are checked, and only
  their `centre` is used. The output is `o.on_wall`.

```
schematic, one character per 5 cm cell:
  # # # # # # # # # # # #      one piece, 0.60 m long: a wall
  . . . . . . . . . . . .
  . . . . # # . . . . . .      one piece, 0.10 m long: a box the lidar saw
  . . . . . . . . . . . .
```

**The algorithm.**

```python
pieces = touching_cells(saved_map.occupied)
for o in (o for o in objects if o.promoted):
    cell = nearest_occupied_cell(saved_map, o.centre)
    o.on_wall = dist(cell, o.centre) <= 0.15 and pieces.containing(cell).length >= 0.40
```

**What it depends on.** Both numbers were fitted to `disc1`, where the
margin is thin: the box's piece was 0.25 m long, the shortest wall piece
caught 0.45 m.

**What it gets wrong.** A row of objects looks like a wall: two record
sleeves side by side made a piece 0.65 m long and were set aside. The map
breaks some walls into short pieces, which pass for objects.

## Stage 5: description (designed, not built)

For each object, its sharpest, most frontal crop is sent once to the
offboard computer, which returns a mask and an image embedding; a much
better view later replaces it. The embedding is what association would add
as appearance. Which small models,
and whether they run fast enough on a CPU, are not yet measured.

## Stage 6: labelling by query (designed, not built)

A label is a query, not a class. "A soda can" is embedded as text and the
objects are ranked by similarity to their image embeddings; "can" and "cup"
become saved queries. The trained detector is retired only if the right
crops rank first as often as it finds them.

## Results

![What disc3 catalogued, on its saved map](img/catalogue-disc3.png)

*`disc3` on its saved map; the robot started at the triangle, facing up.
Black: occupied; white: free; grey: unseen. Blue line: the corrected path.
Blue crosses: the six placed objects. Rings, at each promoted object's size:
green, a placed object; orange, free-standing and unlisted; grey, on a wall.
Green rings sit about 0.17 m above their crosses: the robot started with its
front, not its centre, on the mark.*

Rerun for this doc on the cached candidates of both recordings, one frame
in five, with the settings above; the counts match the results files.

| | `disc1` | `disc3` |
|---|---|---|
| Placed objects | 5 | 6, two of them 5 to 6 cm tall |
| Promoted, one object each | 4; the ball is one object from one viewpoint, not promoted | 6 |
| Error against the sheet | 0.03 to 0.13 m | 0.04 to 0.09 m, once a 0.17 m start offset is removed |
| With the path as recorded instead | the can splits in two, the box is not found | the little box splits in two |
| Promoted, not placed | 21, of which 11 on a wall | 49, of which 24 on a wall |
| Of those, checked in the room | all 21: 4 are nothing | the 5 strongest free-standing: 4 real (wire clutter, a column), 1 nothing |

## Where it lives

| Stage | File | Function |
|---|---|---|
| 1 Propose | `prototypes/proposer.py` | `propose`, `drop_depth_steps`, `cluster_labels`, `describe` |
| 1 Camera geometry | `prototypes/bag_reader.py` | `Session.depth_intrinsics`, `Session.camera_in_base` |
| 2 Anchor | `prototypes/posegraph_reader.py` | `read_key_scans`, `corrected_odom_track` |
| 2 Place on the map | `prototypes/score_objects.py` | `place` |
| 3 Associate and promote | `prototypes/associate.py` | `associate`, `gate_for`, `join_overlapping`, `count_viewpoints` |
| 4 Structure check | `prototypes/structure_map.py` | `StructureMap.is_structure` |
| 5, 6 | not built | |
