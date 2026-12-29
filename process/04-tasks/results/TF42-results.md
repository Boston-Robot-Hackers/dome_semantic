# TF42 results: rank candidates by how clearly they stand out

Scripts (local only, not in the package): `prototypes/proto-6/`
(`clarity.py`, `score_run.py`, `analyse.py`, `show_rings.py`). Pictures:
`process/07-runs/tf42/`.

## TF42.0 — Depth and colour line up (2026-12-28)

**They do, to within a few pixels.** The outline of each cluster's depth
pixels was drawn over the colour picture of the same stamp, on `room2`
(were in `process/07-runs/tf42/room2-overlays/`, deleted 2026-12-29;
`prototypes/proto-6/score_run.py --overlays` redraws them; one frame in 12 of those with a
candidate; `sheet-others.jpg`, top row, the nesting doll at three ranges).

- A depth pixel is carried to the colour picture by the two sets of
  pinhole numbers alone, with no shift and no use of the depth value:
  the two pictures share the camera's frame, as `crops.py` assumes.
- **The colour picture is much narrower:** 43 degrees across against the
  depth picture's 70. A candidate out to the side has no colour scores.

## TF42.1 — The scores, as computed

**Settings, fixed before any score was read beside a verdict:**

| Setting | Value |
|---|---|
| Ring width | 5 cm at the object's range, at least 3 pixels |
| Gap between outline and ring | 2 pixels (the rim the border filter drops) |
| The outline | the cluster's pixels, closed over one pixel and holes filled |
| Floor | lower than 4 cm, the proposer's own cut |
| Clearly farther, or nearer | by more than 5 cm, or 0.03 x range squared if larger (12 cm at 2 m) |
| Compared with | the depth of the nearest pixel of the cluster, not one depth for the whole object |
| Side of a ring pixel | by its direction from that nearest pixel |
| A side counts | with 20 or more pixels that had a reading |
| A sighting counts | when half its ring or more had a reading |
| Colour contrast | 1 minus the overlap of the Lab histograms (8 bins a channel) of the outline and the ring |
| Ring calm | 1 minus the share of non-floor ring pixels on an edge |
| An object's score | the mean over its 5 sightings with the largest whole-ring depth gap; the median over all sightings is printed beside it |

**Depth gap** of a side is the share of its pixels, among those with a
reading, that are floor or farther.

`room2`: 92 objects, 1,850 sightings scored, 5 min 42 s on the Pi beside
the replay itself.

## TF42.2 — The objects already judged

### `room2`: the user's verdicts (2026-12-23) beside the scores

Ids are the live run's; each was matched to the replay's object within
0.25 m. "Views" is sightings scored of sightings. Top, Left, Right, Bottom
and Whole are the depth gap over the 5 clearest views.

| Live | Verdict | Shows | Views | Top | Left | Right | Bottom | Whole | Median top | Contrast | Calm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| #1 | listed | roll of tape | 84 of 84 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.43 | 0.95 |
| #23 | listed | white box | 103 of 107 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.99 | 0.47 | 0.89 |
| #27 | listed | squishy doll | 56 of 56 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.60 | 0.81 |
| #16 | listed | nesting doll | 203 of 207 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.58 | 0.81 |
| #0 | leg | chair legs | 40 of 42 | 0.99 | 0.98 | 0.85 | 0.99 | 0.98 | 0.54 | 0.37 | 0.94 |
| #25 | leg | brass table leg | 62 of 63 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 0.35 | 0.90 |
| #34 | leg | chair legs | 18 of 18 | 0.48 | 0.14 | 0.86 | 0.70 | 0.53 | 0.20 | 0.35 | 0.94 |
| #76 | leg | brass table leg | 37 of 37 | 0.98 | 0.78 | 0.94 | 0.97 | 0.95 | 0.83 | 0.43 | 0.86 |
| #84 | leg | brass table leg | 16 of 16 | 0.83 | 0.97 | 0.82 | 0.95 | 0.90 | 0.73 | 0.34 | 0.93 |
| #29 | post | white post | 20 of 20 | 0.95 | 0.86 | 0.96 | 0.97 | 0.95 | 0.64 | 0.47 | 0.89 |
| #43 | post | post on the sheet | 4 of 9 | 0.64 | 0.72 | 0.83 | 0.94 | 0.81 | 0.75 | 0.54 | 0.97 |
| #14 | not an object | crossed folding legs | 160 of 163 | 1.00 | 1.00 | 1.00 | none | 1.00 | 0.73 | 0.39 | 0.80 |
| #24 | not an object | wicker piece and metal leg | 43 of 44 | 0.99 | 0.98 | 1.00 | 0.98 | 0.99 | 0.92 | 0.28 | 0.82 |
| #37 | not an object | wooden chair | 29 of 33 | 0.84 | 0.94 | 0.73 | 0.95 | 0.86 | 0.57 | 0.37 | 0.91 |
| #51 | not an object | rug edge | 21 of 21 | 0.99 | 0.56 | 0.97 | 0.99 | 0.97 | 1.00 | 0.50 | 0.90 |
| #53 | not an object | bare carpet | 6 of 8 | 0.99 | 0.97 | 0.98 | 0.98 | 0.98 | 1.00 | 0.42 | 0.89 |
| #33 | not an object | chair and shelves | 16 of 18 | 0.74 | 0.14 | 0.98 | 0.91 | 0.66 | 0.45 | 0.44 | 0.84 |
| #15 | not an object | crossed folding legs | 50 of 97 | 0.92 | 0.98 | 0.91 | 0.93 | 0.94 | 0.28 | 0.43 | 0.90 |
| #60 | not an object | rug edge | 9 of 9 | 0.99 | 0.57 | 0.98 | 1.00 | 0.98 | 1.00 | 0.26 | 0.94 |
| #11 | the black thing | by the bins | 15 of 19 | 0.99 | 0.99 | 0.98 | 0.99 | 0.99 | 0.98 | 0.46 | 0.95 |
| #45 | the black thing | | 35 of 52 | 0.88 | 0.91 | 0.73 | 0.84 | 0.83 | 0.17 | 0.49 | 0.91 |
| #3 | not judged | cable at the baseboard | 82 of 84 | 0.98 | 0.75 | 0.93 | 0.98 | 0.97 | 0.68 | 0.36 | 0.96 |
| #77 | no crop | | 5 of 5 | 0.96 | 0.63 | 0.80 | 0.71 | 0.81 | 0.96 | none | none |

Live #2 (the black thing, "wall") has no replay object within 0.25 m.

### What it says

**1. *Top free*, taken from the clearest views, does not separate the
placed objects from the legs.** As the feature defines it:

- the four placed objects score 1.00;
- the brass table leg #25 scores 1.00, the chair legs #0 0.99, the leg
  #76 0.98;
- the folding legs, the wicker piece, the rug edge and the bare carpet,
  none of them an object, score 0.99 to 1.00.

**2. The reason is in the pictures** (`sheet-legs.jpg`,
`sheet-others.jpg`; ring pixels coloured by kind):

- **A leg is seldom proposed as a leg.** What the proposer finds at a
  table or chair is mostly fragments: a strip of rug edge, a piece of a
  rail, a patch of a leg. The outline is the fragment's, and a fragment
  of rug edge has floor below it and farther things above: perfectly
  clear.
- **The object at a leg's place on the map is a mix** of such
  fragments from different frames. Its five clearest views are its five
  cleanest fragments, so "best view" rewards exactly the wrong
  sightings.
- **Where a leg is proposed whole, the idea works:** in one view of the
  brass leg the ring is farther on both sides and at the same depth at
  the top, where the table's rail meets it (`sheet-legs.jpg`, second
  row, first picture).
- **Clustering is done from above,** so whatever stands over the leg
  within 1 m of the floor is part of the cluster, not of its ring.

**3. The median over all views does better, and still not well enough.**
This is the column printed beside the score, not the score as defined.

| Verdict | Median top |
|---|---|
| placed objects (4) | 0.99, 1.00, 1.00, 1.00 |
| legs (5) | 0.20, 0.54, 0.73, 0.83, 0.97 |
| posts (2) | 0.64, 0.75 |
| not objects (8) | 0.28, 0.45, 0.57, 0.73, 0.92, 1.00, 1.00, 1.00 |
| the black thing (2) | 0.17, 0.98 |

- Every placed object is at 0.99 or more. Four of five legs, both posts
  and five of the eight non-objects are below 0.95.
- **Above it with the placed objects:** the rug edge twice, the bare
  carpet, one copy of the black thing, and the brass leg at 0.97.
- A cut at 0.98 was chosen after seeing these numbers, on one room and
  23 objects. It is an observation, not a result.

**4. A placed object is clear in nearly every view, not just in its
best.** That is what the median shows, and it is the opposite of the
feature's "scored by its best view".

**5. Flat things are the clearest of all.** The rug edge and the carpet
patch are 5 cm tall, with floor all round. Clarity cannot rule them out;
their height can.

**6. Colour contrast and ring calm** are not to be read against these
verdicts (the feature judges them against names, in TF42.5). For the
record: contrast is 0.43 to 0.60 on the placed objects and 0.26 to 0.54
on everything else; calm does not differ.

### `hard01`: fewer verdicts, and mostly not the user's

The user has judged the listed objects and the column. The chairs follow
the user's rule (a chair is not an object); "not an object (Claude)" is
Claude's reading of the crop, never checked by the user. Rows marked "by
its name" are tied to a listed object only by what the model called them.

| Live | Verdict | Shows | Views | Top | Left | Right | Bottom | Whole | Median top | Contrast | Calm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| #34 | listed | Fresca can | 105 of 106 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.49 | 0.87 |
| #33 | listed | Diet Coke can | 52 of 63 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.99 | 0.44 | 0.90 |
| #0 | listed | tape dispenser, against a wall | 99 of 106 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.77 | 0.29 | 0.90 |
| #44 | listed | roll of tape | 25 of 33 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.59 | 0.96 |
| #19 | listed (by its name) | a small box | 57 of 57 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.60 | 0.83 |
| #63 | listed (by its name) | a white box | 30 of 42 | 0.94 | 0.83 | 0.97 | 0.97 | 0.94 | 0.71 | 0.29 | 0.94 |
| #149 | listed (by its name) | a can | 17 of 18 | 1.00 | 0.98 | 0.99 | 1.00 | 1.00 | 1.00 | 0.36 | 0.82 |
| #58 | fixed | column | 20 of 42 | 0.99 | 0.99 | 0.98 | 1.00 | 0.99 | 0.96 | 0.34 | 0.93 |
| #14 | chair | office chair | 65 of 65 | 0.38 | 0.81 | 0.53 | 0.89 | 0.67 | 0.08 | 0.40 | 0.87 |
| #43 | chair | office chair | 13 of 13 | 1.00 | 0.99 | 0.98 | 1.00 | 1.00 | 0.98 | 0.62 | 0.94 |
| #49 | chair | office chair | 259 of 265 | 0.99 | 0.95 | 0.98 | 1.00 | 0.98 | 0.33 | 0.33 | 0.92 |
| #86 | chair | office chair | 31 of 34 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.35 | 0.93 |
| #42 | chair | metal chair | 251 of 310 | 1.00 | 1.00 | 0.97 | 1.00 | 1.00 | 0.49 | 0.30 | 0.84 |
| #12 | not an object (Claude) | baseboard | 30 of 31 | 0.98 | 0.64 | 0.88 | 0.94 | 0.93 | 0.89 | 0.29 | 0.94 |
| #13 | not an object (Claude) | baseboard | 21 of 21 | 0.82 | 0.62 | 0.92 | 0.71 | 0.79 | 0.72 | 0.32 | 0.96 |
| #84 | not an object (Claude) | carpet with a white strip | 40 of 40 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.40 | 0.84 |
| #6 | not judged | named "desk" | 10 of 10 | 0.55 | 0.80 | 0.54 | 0.73 | 0.71 | 0.30 | 0.40 | 0.90 |
| #69 | not judged | named "desk" | 19 of 19 | 0.99 | 0.90 | 0.95 | 0.91 | 0.94 | 0.87 | 0.27 | 0.95 |
| #114 | not judged | named "box", metallic | 73 of 76 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.36 | 0.85 |
| #106 | not judged | blurred furniture | 31 of 31 | 0.99 | 0.97 | 0.96 | 1.00 | 0.98 | 1.00 | 0.35 | 0.82 |

Left out: live #8 ("carpet", Claude) matched the same replay object as the
Fresca can, #34, so its row would repeat the can's; live #71 has no
replay object within 0.25 m.

**`hard01` says the same as `room2`:**

- **By the clearest views, nothing is separated:** four of five chairs
  score 0.99 or 1.00 at the top, as the cans do.
- **By the median,** three of five chairs fall (0.08, 0.33, 0.49) and two
  do not (0.98, 1.00); the carpet strip is at 1.00.
- **A real object is marked down:** the tape dispenser stands against a
  wall and has a median top of 0.77; the white box, 0.71. This is the
  feature's "can against a wall" weak spot, and it costs real objects.

## TF42.2 — For the user to decide

Both rooms, the settings fixed beforehand:

| Question | Answer |
|---|---|
| Does *top free*, from an object's clearest views, separate placed objects from legs, posts and non-objects? | **No.** In both rooms. |
| Does the ring measure what it was meant to, where the outline is the object's? | Yes: the doll, the cans, one whole view of a brass leg. |
| Why does it fail? | The outline is usually a fragment, not the leg; and the clearest view of a mixed object is its cleanest fragment. |
| Does anything in the scores separate them? | The median top over all views, partly: 9 of 11 listed objects at 0.99 or more, against 4 of 5 legs, 3 of 5 chairs and both posts below 0.9. Noticed after the fact. |
| What gets through even so? | Rug edge, bare carpet, the carpet strip: flat things with floor all round. |
| What real thing is marked down? | Anything against a wall: the tape dispenser, 0.77. |

**The idea as written is not supported.** Three ways on:

1. **Stop here.** Close F42 with this result; no code enters the
   package. The blind sort would cost the user an hour to test a score
   that already fails on what the user has judged.
2. **Change the score, then test once more on the same verdicts:** the
   median over all views in place of the best view. Cheap (no new
   replay), but it is a rule chosen after seeing these numbers on these
   two rooms, and it would need a third recording to be believed.
3. **Go after the cause:** the fragments. A leg scored as a leg needs an
   outline that is the leg, which is a change to what the proposer
   proposes, not a score added beside it. A different feature.

Claude's recommendation: 1, with the finding about fragments recorded
for F39, since it also explains why legs and furniture are kept at all.
The naming scores (colour contrast, ring calm) were never the weak part
and are untested; they could come back as a small step of TF39.13.

### Decided (the user, 2026-12-28)

**"I don't think this idea works."** F42 stops at TF42.2 and is closed
with this result. TF42.3 to TF42.11 are struck; no code entered the
package. The scripts stay in `prototypes/proto-6/`, local only.

**Carried to F39:** at furniture the proposer's candidates are mostly
fragments (a strip of rug edge, a piece of a rail), and the object kept
at a leg's place on the map is a mix of them. That is why legs and
furniture are kept as objects, and why a score laid on the candidate's
outline cannot tell them apart.
