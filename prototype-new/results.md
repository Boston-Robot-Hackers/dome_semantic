# Results of the merged design's experiments

The hypotheses are in `process/02-doc/object-identification-merged-design.md`.
The code here reuses `../prototypes/` without changing it.

## H1: seeing through an object lowers its score (2026-12-19)

`see_through.py`, run by `run_h1.py`:

```
PYTHONPATH=../prototypes:$PYTHONPATH python3 run_h1.py ~/.dome/bags/disc3 \
    ~/.dome/slam_maps/disc3.posegraph ../prototypes/sessions/disc3_truth.csv \
    --map ~/.dome/slam_maps/disc3.yaml --picture out/disc3_h1.png
```

**The rule.** For every promoted object, every kept frame (one in five) in
which its place is in view gives a verdict: *seen*, *through* (the depth
picture shows floor or wall beyond the object's far side), *blocked*, or
*unknown*. An object with more *through* frames than *seen* frames is
dropped. No number was fitted to these recordings; each is in the module's
docstring with where it came from.

**Question: are the false objects gone, with every listed object kept?
Yes on `disc3`; three of four on `disc1`.**

### `disc1`

Run twice: with today's proposer, and with its older left band of 3
pixels, which is the run you labelled object by object.

| | Older run (labelled) | Today's proposer |
|---|---|---|
| Listed objects kept | 5 of 5 | 4 of 4 promoted |
| "Nothing there" removed | **4 of 6**: 19, 21, 22, 25 | **3 of 4**: 21, 22, 25 |
| "Nothing there" kept | 17, 24 | 17 |
| Walls, column, chair, desk, sleeves removed | none | none |
| Other objects removed | 12, the knocked-over can; 20, the dehumidifier glimpse | 12 |
| Promoted, not on the sheet, not on a wall | 13 → 7 | 10 → 6 |

* **Nothing real that stays put was removed.** Every wall, the column, the
  chair's legs, the desk and the record sleeves keep many more *seen* than
  *through* frames.
* **The knocked-over can is removed because it was not there afterwards:**
  16 frames see it, 68 see the floor where it lay. That is the right answer
  for where it lay, and the first half of "this object moved". Nothing yet
  says where it went.
* **The dehumidifier glimpse is removed because its place is wrong.** It
  was placed 1.0 m from the robot, in front of the record sleeves, where
  the floor is empty.
* **Object 17 survives:** 19 seen, 1 through, 11 blocked. It is 0.3 m
  behind the box on the same line of sight, so the box blocks the view of
  its place in many frames. Not explained further.
* **Object 24 survives** (older run only): 32 seen, 16 through, 20 blocked.

### `disc3`

| | Before | After |
|---|---|---|
| Listed objects kept | 6 of 6 | 6 of 6 |
| The one labelled "nothing there", 13 | promoted | **removed** (9 seen, 93 through) |
| The four labelled real, 5, 6, 9 and 16 | promoted | all kept |
| Promoted, not on the sheet | 49 | 35 |
| Of those, not on a wall | 25 | **12** |

* **14 objects were removed,** one of them marked as on a wall (number 10
  in the picture below). Most stand in open floor near where the robot
  started and turned, which is where the strips of floor at the bottom of
  the depth picture are known to make false candidates.
* **All 14 checked against the room (by you, 2026-12-19):** 11 nothing
  there, 1 a misplaced copy of the photo box, 1 a person walking through,
  and 1 real: a single caster of an office chair. See "The 14 removed
  objects" below.

### What it costs

About 1 minute for `disc1` and 2 minutes for `disc3` on the Pi, nearly all
of it reading the bag once; the cache in `cache/` (938 MB, not in git)
makes later runs faster.

### What it does not do

* **It runs over the whole recording at once.** On the robot, the verdicts
  would accumulate as it drives, so an object could be promoted and later
  removed.
* **It does not join pieces of one wall or one chair.** That is H2.
* **No tests yet.** They come once the numbers settle.

### The 14 removed objects

Numbered as in `out/disc3_h1_dropped.png`. Picture for each:
`out/disc3_photos/explain-NN.png` (written by `run_h1.py --photos DIR
--explain`). Left, the camera frame; right, the same moment from above.
Each object is drawn as a see-through can of its measured width and
height, standing where the robot placed it: red for the removed object,
blue for the sheet's objects where the robot measured them. Orange lines
across the floor, and circles on the map, are distances from the camera.
Read an object's distance from where its base meets the floor.

Calls by you, from these pictures:

| # | What stands there | Call |
|---|---|---|
| 01 | the photo box, inside the red can | copy of the photo box (kept separately) |
| 02, 04, 05, 06, 07, 08, 11, 12 | bare carpet or tape | nothing |
| 10 | carpet behind Fresca can A; the cables are further back | nothing |
| 13 | carpet beside the photo box, at the paper screen | nothing |
| 14 | hidden by a record sleeve in the picture; you recall nothing there | nothing |
| 03 | a single caster of an office chair | **real** |
| 09 | a person's foot | real but moving: a person |

**Score: of 14 removals, 12 were right (11 nothing, 1 copy), 1 is a person,
and 1 is a real thing lost: the chair caster.** Why the caster was lost is
open: either the chair moved during the run, or the cylinder (0.14 m wide
plus slack) is much bigger than a caster, so most frames see past it. The
times of its seen and through frames would tell the two apart.

### Earlier pictures, superseded

`out/disc3_photos/look/` (one frame, a red ellipse on the floor) and
`dropped-NN.png` (a found frame beside a seen-through frame) were harder to
read than `explain-NN.png`. `listed-*.png` show the six listed objects the
same way; the marks land on them.

### Left for you

* Nothing on `disc3`. On `disc1`, objects 17 and 24 (called nothing) still
  survive H1.

## H2: overlapping footprints join sightings (2026-12-19)

`footprints.py`, run by `run_h2.py` (it reuses `run_h1.py`'s cache). H2 was dropped, and both scripts were removed on 2026-12-21; `git show be6721f:prototype-new/run_h2.py` (and `footprints.py`) brings them back:

```
PYTHONPATH=../prototypes:$PYTHONPATH python3 run_h2.py ~/.dome/bags/disc3 \
    ~/.dome/slam_maps/disc3.posegraph ../prototypes/sessions/disc3_truth.csv \
    --map ~/.dome/slam_maps/disc3.yaml --picture out/disc3_h2.png
```

**The rule.** Each sighting keeps its footprint: the 3 cm cells of the
top-down grid its points fell in, the proposer's own grid. A sighting joins
the object whose footprint it overlaps most, when the shared cells are at
least half of the smaller footprint; the sighting's cells are widened by
5 cm first, for pose error. Objects that overlap the same way are then
joined. An object's footprint is the union of its sightings'. Promotion is
the baseline's. The footprint proposer gives exactly the baseline's
candidates (checked: 2174 on `disc1`, 4288 on `disc3`).

**Question: one object per listed object, close pairs apart, and fewer
pieces per real thing than the gate? No, on both recordings.**

| | `disc1` gate | `disc1` H2 | `disc3` gate | `disc3` H2 |
|---|---|---|---|---|
| Listed objects found | 4 of 5 | **2 of 5** | 6 of 6 | **4 of 6** |
| Promoted in all | 25 | 13 | 55 | 36 |
| Not on the sheet, on a wall | 11 | 5 | 24 | 17 |
| Not on the sheet, not on a wall | 10 | 6 | 25 | 15 |

* **Fewer pieces, as hoped:** walls and furniture come out in fewer, larger
  objects.
* **But neighbours are swallowed.** On `disc1` the close pair, the middle
  box and the Fresca can (0.55 m apart), are each absorbed into a large
  blob with the things near them. On `disc3` Fresca can B joins a wall
  piece (one object of 324 sightings and 595 cells), and the little box
  joins a neighbour and its centre moves 0.3 m, out of match range.
* **Why: a footprint on the map is much bigger than the thing.** The
  picture `out/disc1_h2_gate.png` shows the baseline's objects as the union
  of their sightings' cells: a 7 cm can covers about half a metre, with
  streaks along the lines of sight. Those streaks are the stereo depth's
  error, which grows with distance, plus pose error. A union keeps every
  stray cell, so footprints keep growing until they touch the next thing.

Pictures: `out/<recording>_h2_gate.png` (the baseline's objects, drawn as
footprints) and `out/<recording>_h2_footprints.png` (H2's), each promoted
object in its own colour, numbered as in the report.

### Second try: only each footprint's core (2026-12-19)

Thought of after the first try failed, so it would need the held-out
recording to count. An object counts how many of its sightings fell in each
cell; its footprint is the cells at least a quarter of them fell in (a
guess, `core_share`). Everything else as above. `run_h2.py` prints the
gate, the union and the core one after the other.

| | `disc1` gate | `disc1` core | `disc3` gate | `disc3` core |
|---|---|---|---|---|
| Listed objects found | 4 of 5 | 4 of 5 | 6 of 6 | 6 of 6 |
| Listed objects split in two | 0 | 0 | 0 | **2** (little box, photo box) |
| Promoted in all | 25 | 24 | 55 | **72** |
| Not on the sheet, on a wall | 11 | 8 | 24 | 33 |
| Not on the sheet, not on a wall | 10 | 12 | 25 | 31 |

* **The swallowing is gone:** every listed object the gate finds, the core
  finds too, close pair included.
* **But it is not better than the gate.** On `disc1` it is about the same;
  on `disc3` it gives more pieces, not fewer, and splits two listed
  objects.
* **The share is not what decides it.** At every share from 0.10 to 0.50
  (`--shares`), `disc3` has 62 to 77 promoted objects against the gate's 55.

**Verdict on H2: overlap does not beat the gate, in either form. The gate
stays.** With union footprints, neighbours merge; with core footprints,
pieces stay apart much as with the gate. The footprints themselves are the
problem: a 7 cm can smears over half a metre of map.

### What would change it

* **Less depth smear first:** H4 (subpixel depth) narrows exactly the
  streaks that make footprints grow. With tighter footprints, H2 could be
  tried again on a new recording.

## The held-out recording, `sun01` (2026-12-20)

Recorded with the camera's subpixel depth on and extended disparity off
(H4), temporarily; `dome_vision`'s config was put back right after. Six
objects placed: `sessions/sun01_truth.csv`, in the user's frame (x right,
y forward, from where the robot stood). Nothing here was tuned on it.

**The sheet has to be turned by 162 degrees.** The bag starts with the
robot at the map's origin but facing 162 degrees from the map's x axis:
the robot turned in place between slam starting and the recording
starting. The scripts assume it faces the map's x axis. Turned by the
bag's own start heading (not fitted): `sessions/sun01_truth_rotated.csv`.
With the sheet as given, only 2 of 6 match; turned, all 6 do.

| | gate (baseline) | H1 after gate | H2 union | H2 core |
|---|---|---|---|---|
| Listed objects found | 6 of 6 | 6 of 6 | **5 of 6** (big box joins a wall) | 6 of 6 |
| Promoted in all | 43 | 38 | 29 | 41 |
| Not on the sheet, on a wall | 16 | 16 | 10 | 17 |
| Not on the sheet, not on a wall | 21 | **16** | 14 | 18 |

* **H1 holds:** no listed object lost; 5 others removed, **all 5 rightly**
  (judged by you from `out/sun01_photos/explain-NN.png`, 2026-12-20):
  01 nothing at the foot of the paper screen; 02 nothing, or a stray copy
  of the photo box; 03 and 04 carpet and tape; 05 a second copy of the big
  box (the red brick pillar).
* **H2 union fails again** in the same way: a listed object is swallowed.
* **H2 core is about the gate's equal,** slightly fewer pieces here, slightly
  more on `disc3`. Not better.
* **The tape measure (5 cm tall) was found,** 49 sightings, 0.09 m from its
  place.

### H4: does subpixel depth tighten a can's footprint? No.

`out/smear_h4.py`: for each can, the median cells per sighting, the area
of the union of its sightings' cells, and the spread of its centres.

| Recording | Can | Median range | Cells per sighting | Union | Spread |
|---|---|---|---|---|---|
| `disc1` | diet coke | 0.90 m | 7.0 | 0.077 m² | 0.060 m |
| `disc1` | fresca | 1.31 m | 7.5 | 0.111 m² | 0.089 m |
| `disc3` | fresca A | 1.11 m | 9.0 | 0.107 m² | 0.051 m |
| `disc3` | fresca B | 1.73 m | 7.0 | 0.098 m² | 0.085 m |
| `disc3` | diet coke | 1.18 m | 10.0 | 0.056 m² | 0.047 m |
| `sun01`, subpixel | fresca | 1.11 m | 8.0 | 0.112 m² | 0.059 m |
| `sun01`, subpixel | diet coke | 1.13 m | 8.0 | 0.095 m² | 0.082 m |

At the same range the subpixel cans smear as much as the others. This
agrees with `dome_vision` TF72: the depth's matching noise, not the size of
its steps, is what limits it. Caveat: different rooms layouts and routes,
and no recording of this layout without subpixel. Whether subpixel helped
find the low tape measure cannot be told without one.
