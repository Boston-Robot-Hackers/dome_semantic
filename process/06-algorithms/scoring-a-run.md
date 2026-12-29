---
system: "Inputs: the objects a run saved, an Answer Sheet and the robot's start pose on it. Outputs: an outcome and a name verdict for each sheet row, and the false objects."
version: 4
last_update: 2026-12-29
---

# Scoring a Run

*Version 4. Last updated 2026-12-29.*

## Abstract

When a run of Label-Free Discovery ends, it saves the objects it found:
for each one a position on the map, a status and, when naming is on, a name.
Scoring a Run measures how good that list is. It compares the list with a
description of the room written by a person, and reports which physical
objects the run found, which it missed, which it named correctly, and which
saved objects match nothing in the room. Two runs with different settings
can then be compared by these counts.

Matching the two lists by position is not enough on its own, for two
reasons. They use different coordinates: the run's positions are measured
from wherever the robot started, and the person's from a point in the
room that the person chose. And two physical objects that stand close together can
both lie near the same saved object, which must count for only one of them.

**Approach.** The person's description of the room is the *Answer Sheet*,
with one row per physical object. Its positions are first converted to the
run's coordinates, using where the robot started on the sheet and which way
it faced. Each row then claims the saved object nearest to it, if one lies
within the row's match radius; the closest pairs are settled first, and a
saved object goes to one row only. Each row gets an outcome, and a saved
object that the run kept but no row claimed is counted as false.

**Inputs and outputs.** The inputs are three. The saved objects of one run,
`objects.json`, are written by the discovery run itself. The Answer Sheet, a
CSV file, is written by a person, one row per physical object placed or
present in the room. The start pose is given by the person scoring. The
output is a text report, read by a person: an outcome and a name verdict per
row, the false objects, and totals.

*Label-Free Discovery: Overview* shows how the Subsystems that produce the
saved objects connect.

## The stages

```mermaid
%%{init: {'flowchart': {'rankSpacing': 30, 'nodeSpacing': 30}}}%%
flowchart TD
    A[Answer Sheet and StartPose] --> P[Place the Sheet]
    P -->|SheetRows| C[Claim]
    O[Object Records] --> C
    C -->|Claims| J[Judge Rows]
    J --> R[RunScore and report]
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Place the Sheet | [Answer Sheet](#answer-sheet), [StartPose](#startpose) | [SheetRows](#sheetrow) | the [StartPose](#startpose) is true; the map frame's origin and *x* axis are the robot's start pose |
| Claim | [SheetRows](#sheetrow), [Object Records](#object-record) | [Claims](#claims) | both are in one map frame, to within much less than a match radius; distinct physical objects stand about a radius or more apart |
| Judge Rows | [SheetRows](#sheetrow), [Object Records](#object-record), [Claims](#claims) | [RunScore](#runscore), report | each row lists every accepted wording of its name |

## Stage: Place the Sheet

### The idea

A person measures the room as distances right and forward of a chosen origin.
The map frame has *x* forward and *y* left of the robot's start pose. Where
the robot started on the sheet's origin, facing its forward direction, the
two differ only in the order and sign of the axes. Otherwise the start pose
gives the offset and the turn.

### The data structures

**Data structure: <a id="answer-sheet" class="def">Answer Sheet</a>**

The [Answer Sheet](#answer-sheet) is the hand-made description of the room,
an input: a CSV file with one row per physical object. The code has no class
for a row; it is read as a dictionary keyed by the column names.

| Field | Kind | Holds |
|---|---|---|
| `label` | text | what the row is, for the report |
| `right_m` | scalar, m | how far right of the sheet's origin it stands |
| `forward_m` | scalar, m | how far forward of it |
| `kind` | text | `listed`, an object put there to be found, or `fixed`, what the room holds anyway (furniture, posts) |
| `radius_m` | scalar, m | the row's own match radius; empty means 0.25 m |
| `right_names` | text | names that are right, separated by `\|` |
| `acceptable_names` | text | names that are acceptable, separated by `\|`; may be empty |

A `fixed` row is on the sheet so that the furniture it describes is not
counted false. From the sheet of run `room2`:

| `label` | `right_m` | `forward_m` | `kind` | `radius_m` | `right_names` | `acceptable_names` |
|---|---|---|---|---|---|---|
| white box | −1 | 0 | listed | | box, white box | |
| post | 0 | −1 | fixed | 0.3 | column, post, pillar | |

**Data structure: <a id="startpose" class="def">StartPose</a>**

[StartPose](#startpose) (`StartPose`) says where the robot started, on the
sheet. It is an input; every field is 0 unless given.

| Field | Kind | Holds |
|---|---|---|
| `right_m` | scalar, m | the robot's start, right of the sheet's origin |
| `forward_m` | scalar, m | the robot's start, forward of the sheet's origin |
| `heading_deg` | scalar, deg | the direction of the sheet's forward seen from the robot, positive to its left |

For `room2` it is −0.35 m, −0.24 m and 14.5°.

**Data structure: <a id="sheetrow" class="def">SheetRow</a>**

A [SheetRow](#sheetrow) (`SheetRow`) is one row of the
[Answer Sheet](#answer-sheet), placed in the map frame.

| Field | Kind | Holds |
|---|---|---|
| `label` | text | as on the sheet |
| `map_xy_m` | pair (x, y), m | where it stands in the map frame |
| `kind` | text | `listed` or `fixed` |
| `radius_m` | scalar, m | its match radius |
| `right_names` | set of text | the right names, in lower case; may be empty |
| `acceptable_names` | set of text | the acceptable names, in lower case; may be empty |

In `room2` the white box has `map_xy_m` (0.07, 0.69) and the post
(−0.65, −0.53).

### The algorithms

**Algorithm 1. READ-SHEET.** Place each row of the [Answer Sheet](#answer-sheet)
in the map frame (`scoring.py:102`).

- **Inputs:** *path*, the [Answer Sheet](#answer-sheet) file
- **Inputs:** *start*, a [StartPose](#startpose)
- **Outputs:** *rows*, a list of [SheetRows](#sheetrow), in the sheet's order

1. *turn_rad* ← *start.heading_deg* in radians
2. *rows* ← an empty list
3. **for each** *line* of the sheet **do**
   1. **if** its *kind* is neither listed nor fixed **then** stop with an
      error
   2. *ahead_m* ← *forward_m* − *start.forward_m*
   3. *left_m* ← *start.right_m* − *right_m*
   4. *map_xy_m* ← (*ahead_m* · cos *turn_rad* − *left_m* · sin *turn_rad*,
      *ahead_m* · sin *turn_rad* + *left_m* · cos *turn_rad*)
   5. *radius_m* ← the line's *radius_m*, or 0.25 m if empty
   6. split each of the two name cells at `|`, trimmed and in lower case
   7. append the [SheetRow](#sheetrow) to *rows*
4. **return** *rows*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| the default [StartPose](#startpose) | 0 m, 0 m, 0° | the robot is meant to start on the sheet's origin, facing its forward |

### What it gets wrong on its own

- **An assumed start pose shifts every row.** The offset is not estimated
  from the run. On the replay of `hard01` with the object filter, scored with
  no fitted start pose, a promoted object that is the Diet Coke can lay
  0.28 m from its sheet position, outside the 0.25 m radius. It was counted
  false, and the row was scored "candidate" on a second, unpromoted [Object Record](#object-record)
  for the same can, 0.06 m off. The other kept rows were 0.14 to 0.20 m off
  their positions.
- **A fitted start pose removes the distances as evidence.** For `room2` the
  pose was fitted to the four listed objects. How far each lies from its row
  then says nothing about position accuracy; found, missed and named still
  hold.
- **The sheet itself can be wrong.** As first dictated, two objects of
  `room2` were on the wrong side, and no listed object was kept.

## Stage: Claim

### The idea

A row is matched to an [Object Record](#object-record) by distance alone. Only promoted objects
can be claimed. Two physical objects that stand close together lie within one
radius of each other, so a single [Object Record](#object-record) between them would satisfy
both rows if each were judged alone. Each [Object Record](#object-record) is therefore given to
one row only. All (row, object) pairs within a radius are sorted by distance
and taken in that order, skipping any pair whose row or object is already
used.

### The data structures

**Data structure: <a id="objectcatalogue" class="def">ObjectCatalogue</a>**

The [ObjectCatalogue](#objectcatalogue) is the list of objects that
Label-Free Discovery found, built by the Subsystem of *Building the
Catalog*; scoring reads it as saved, one [Object Record](#object-record) per
entry, under `objects` in `objects.json`.

**Data structure: <a id="object-record" class="def">Object Record</a>**

An [Object Record](#object-record) is one entry of the
[ObjectCatalogue](#objectcatalogue) as saved, an input. The code has no class for it; it is a
dictionary made by `object_record`.

| Field | Kind | Holds |
|---|---|---|
| `object_id` | scalar | the entry's number |
| `status` | text | `wall` or `unknown`, ruled out against the lidar map; `dropped`, ruled out by the camera; otherwise `promoted` (seen often and from two places) or `candidate` (not yet) |
| `x_m`, `y_m` | pair, m | its center in the map frame |
| `size_m` | scalar, m | its largest dimension |
| `name` | text | the name a model gave it; empty when none |

The record also holds `height_m`, `sighting_count`, `viewpoint_count`,
`hit_frames`, `miss_frames` and `description`, which scoring does not read.

From `room2`: `object_id` 23, `status` promoted, (`x_m`, `y_m`) (0.08, 0.71),
`size_m` 0.15, `name` "sink". It is the white box.

**Data structure: <a id="claims" class="def">Claims</a>**

[Claims](#claims) records which [Object Record](#object-record) each row got. The code has no
class for it; it is the dictionary `claimed`.

| Field | Kind | Holds |
|---|---|---|
| key | scalar | the index of a [SheetRow](#sheetrow) on the sheet, from 0 |
| value | an [Object Record](#object-record) | the promoted object that row claimed; a row with none has no key |

### The algorithms

**Algorithm 2. CLAIMS.** Give each row at most one promoted object, nearest
pairs first (`scoring.py:140`).

- **Inputs:** *objects*, a list of [Object Records](#object-record)
- **Inputs:** *sheet*, a list of [SheetRows](#sheetrow)
- **Outputs:** *claimed*, the [Claims](#claims)

1. *pairs* ← every (*row*, *found*) from *sheet* and *objects* for which
   *found.status* is promoted and the distance from *row.map_xy_m* to
   *found* is ≤ *row.radius_m*
2. sort *pairs* by distance; ties by row index, then *object_id*
3. *claimed* ← empty; *taken_ids* ← empty
4. **for each** pair of row *index* and *found* in *pairs* **do**
   1. **if** *index* is not in *claimed* and *found.object_id* is not in
      *taken_ids* **then**
      1. *claimed*[*index*] ← *found*
      2. add *found.object_id* to *taken_ids*
5. **return** *claimed*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `MATCH_RADIUS_M`, a row's radius unless it gives its own | 0.25 m | set by judgment; no fit is on record |
| `radius_m` of a row | per row, m | written by hand for large objects, such as 0.45 m for a refrigerator on the `hard01` sheet |

### What it gets wrong on its own

- **The radius is a hard edge.** An [Object Record](#object-record) 0.26 m from its row is not a near
  miss: the row is missed and the object is counted false. On `disc3` the found objects lay
  0.13 to 0.24 m from their sheet positions, close to the edge (results
  file).
- **Nearest first can leave a row empty that need not be.** Take rows at
  *x* = 0 and 0.30 m, and [Object Records](#object-record) at 0.12 and −0.20 m, all on one line.
  The pair at 0.12 m is taken first and gives the middle object to the first
  row. The second row's only object is then gone, and it is left "shared".
  Giving the first row the object at −0.20 m (0.20 m away) and the second the
  object at 0.12 m (0.18 m away) would have kept both (computed; positions
  chosen for illustration).
- **Position is the only test.** A row can claim a promoted [Object Record](#object-record) that is
  something else standing there, and a large radius widens the chance.

## Stage: Judge Rows

### The idea

A row with a claim is "kept", and its name is judged. A row without one takes
its outcome from the nearest [Object Record](#object-record) of any status within its radius,
which tells what became of it: `wall`, `unknown`, `dropped` or `candidate`.
If that nearest object is promoted, another row holds it and the outcome is
"shared". With nothing within the radius the outcome is "none".

A promoted object is **false** when it lies outside the radius of every row,
`listed` and `fixed` alike. A promoted object within a radius but claimed by
no row is neither false nor kept: each kept row in reach lists it as a
**duplicate**.

### The data structures

**Data structure: <a id="rowscore" class="def">RowScore</a>**

A [RowScore](#rowscore) (`RowScore`) is the verdict on one row.

| Field | Kind | Holds |
|---|---|---|
| `row` | a [SheetRow](#sheetrow) | the row judged |
| `outcome` | text | `kept`, `shared`, `none`, or the status of the nearest object within the radius |
| `object_id` | scalar | the object the outcome rests on; missing for `none` |
| `off_by_m` | scalar, m | that object's distance from the row; missing for `none` |
| `kept_ids` | list of scalar | the claimed object, then the duplicates; empty unless kept |
| `name` | text | the claimed object's name; empty unless kept |
| `name_verdict` | text | `right`, `acceptable`, `wrong` or `none` (no name given); empty unless kept |

For the white box of `room2`: `outcome` kept, `object_id` 23, `off_by_m`
0.02, `kept_ids` (23), `name` "sink", `name_verdict` wrong.

**Data structure: <a id="runscore" class="def">RunScore</a>**

[RunScore](#runscore) (`RunScore`) is the output.

| Field | Kind | Holds |
|---|---|---|
| `rows` | list of [RowScore](#rowscore) | one per row, in the sheet's order |
| `false_objects` | list of [Object Record](#object-record) | promoted objects within no row's radius |

For `room2`: 5 rows, the four listed ones kept and the post `unknown`, and
14 false objects.

### The algorithms

**Algorithm 3. NAME-VERDICT.** Judge a name against a row's two lists
(`scoring.py:132`).

- **Inputs:** *row*, a [SheetRow](#sheetrow)
- **Inputs:** *name*, text
- **Outputs:** the verdict, text

1. **if** *name* is empty **then return** none
2. **if** *name*, in lower case, is in *row.right_names* **then return** right
3. **if** it is in *row.acceptable_names* **then return** acceptable
4. **return** wrong

---

**Algorithm 4. SCORE-ROW.** Decide one row's outcome (`scoring.py:158`).

- **Inputs:** *row*, a [SheetRow](#sheetrow)
- **Inputs:** *objects*, the [Object Records](#object-record)
- **Inputs:** *kept*, the [Object Record](#object-record) the row claimed, or
  none
- **Inputs:** *taken_ids*, the *object_id* of every claimed object
- **Outputs:** a [RowScore](#rowscore)

1. *near* ← the *objects* of any status within *row.radius_m* of the row,
   nearest first
2. **if** there is a *kept* **then**
   1. *spare_ids* ← the *object_id* of each *found* in *near* that is
      promoted and not in *taken_ids*
   2. **return** outcome kept, with *kept.object_id*, its distance,
      (*kept.object_id*, *spare_ids*), *kept.name* and
      NAME-VERDICT(*row*, *kept.name*)
3. **if** *near* is empty **then return** outcome none
4. *is_shared* ← the first of *near* is promoted
5. **return** outcome shared if *is_shared*, else the first's *status*, with
   its *object_id* and distance

---

**Algorithm 5. SCORE-RUN.** Judge every row and collect the false objects
(`scoring.py:195`).

- **Inputs:** *objects*, the [Object Records](#object-record)
- **Inputs:** *sheet*, the [SheetRows](#sheetrow)
- **Outputs:** a [RunScore](#runscore)

1. *claimed* ← CLAIMS(*objects*, *sheet*)
2. *taken_ids* ← the *object_id* of every object in *claimed*
3. *false_objects* ← each *found* in *objects* that is promoted and farther
   than *row.radius_m* from every row of *sheet*
4. *rows* ← SCORE-ROW(*row*, *objects*, *claimed*[*index*], *taken_ids*)
   for each row of *sheet*
5. **return** *rows* and *false_objects*

The report (`report_lines`) prints one line per row, with its duplicates, and
one per false object. Its totals count outcomes and name verdicts over the
`listed` rows only, then the number of false objects.

### Tunable constants

None.

### What it gets wrong on its own

- **"False" means on no row, not "not an object".** A sheet lists what was
  placed and some furniture. Of the 14 false objects of the live `room2` run,
  the images showed five that were not objects and five furniture legs, which
  are physical objects (judged by eye).
- **Names must match a listed wording exactly.** "Diet Coke can" for a row
  that accepts "can" is wrong. On a replay of `room2` and `hard01` with two
  views per naming request, four such names were counted wrong (results
  file).
- **An unpromoted object can hide "shared".** The outcome is read from the
  nearest object alone. Where that one is a `candidate` and a promoted object,
  claimed by another row, lies a little farther, the row reads "candidate"
  (read from the code; not observed).
- **Duplicates are not totalled.** They appear only on their row's line, and
  the totals of a run with many are the same as of a run with none.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| Place the Sheet | `dome_semantic/discovery/record/scoring.py` | `StartPose`, `SheetRow`, `names_in`, `read_sheet` |
| Claim | `dome_semantic/discovery/record/scoring.py` | `distance_m`, `claims` |
| Judge Rows | `dome_semantic/discovery/record/scoring.py` | `name_verdict`, `score_row`, `score_run`, `report_lines`, `RowScore`, `RunScore`, `main` |
| Inputs: the saved objects | `dome_semantic/discovery/record/run_record.py` | `object_record`, `RunRecord.save_objects` |
| Inputs: the status of an object | `dome_semantic/discovery/catalogue/status.py` | `status_of` |

Checked against commit `11a16f9`.
