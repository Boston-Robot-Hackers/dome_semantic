# TF43 results: tell an object from a fragment in one image

Scripts (local only): `prototypes/proto-6/`. Tiles and the user's answers:
`process/07-runs/tf42-field/`.

## TF43.0 — Pretrained features on the 83 tiles (2026-12-28)

**Settings, fixed before any result was read** (`pretrained_probe.py`):

- Three networks trained on ImageNet, from `torchvision`, not trained
  further: MobileNetV3-small, ResNet-18, ResNet-50. The last pooled layer
  is the tile's features.
- The tile resized to 224 by 224.
- Features standardised, then logistic regression (C = 1, classes
  weighted by size). A tile is called an object at 0.5 or more.
- Both tiles of one object are held out together, each object in turn.
- Two pictures of each candidate: the **masked** tile the user judged
  (object and ring, grey elsewhere), and the **plain** crop of the same
  box with nothing blanked (`plain/`).

**Against the user's 18 yes and 65 no:**

| Picture | Network | Found, of 18 | False alarms, of 65 | Separation |
|---|---|---|---|---|
| masked | MobileNetV3-small | **14** | **2** | 0.95 |
| masked | ResNet-18 | 12 | 1 | 0.92 |
| masked | ResNet-50 | 10 | 1 | 0.91 |
| plain | MobileNetV3-small | 12 | 6 | 0.91 |
| plain | ResNet-18 | 9 | 2 | 0.88 |
| plain | ResNet-50 | 10 | 4 | 0.87 |
| the 30 measurements, best | (random forest) | 12 | 4 | |
| the 30 measurements, most found | (tree) | 14 | 9 | |
| the user | | 18 | 0 | |

"Separation" is 1.0 when every yes scores above every no, 0.5 for chance.

### What it says

**1. Better than the measurements, with no training of our own.** The
smallest network finds as many as the best rule (14) with 2 false alarms
in place of 9.

**2. The mask helps the network as it helped the eye.** For all three
networks the masked tile separates better than the plain crop (0.95,
0.92, 0.91 against 0.91, 0.88, 0.87), and the plain crop lets through
three times as many (6 against 2 for the smallest).

**3. The smallest network is the best here,** and it is the one that could
run on the robot: **34 ms a tile on the Pi** (4 threads, nothing else
running).

**4. What it misses is what it has not seen.** With the smallest network,
masked:

| Missed | Shows | Score |
|---|---|---|
| 18, 49 | the white box of `room2`, both views | 0.04, 0.01 |
| 25 | the nesting doll, with a second patch of post above it | 0.05 |
| 83 | the tape dispenser | 0.12 |

- The white box's two tiles are held out together, and nothing else in
  the 83 is a plain white box. **It has learned the kinds of thing it was
  shown** (cans, rolls of tape, dolls, the marked box), not "a thing on a
  floor". That is the main risk for the feature.
- The other 14 score 0.69 or more; ten of them 0.9 or more.

**5. Let through:** tile 80 (a white corner behind a rug edge, 0.88) and
tile 20 (a heater under a chair, 0.73). The next highest no is 0.35.

**6. By object** (called when either view is): 10 of the 12 objects the
user named in some view; 2 of the 30 the user named in none.

**7. No threshold finds the last four cheaply** (read off the same
held-out scores, after the fact): finding 15 costs 7 false alarms, 18
costs 24.

### Limits

- **83 tiles, 18 yes, one house, one judge.** The numbers can move by
  several tiles either way.
- Holding an object out does not hold its *kind* out: there are cans and
  rolls of tape in both rooms. The white box shows what happens when the
  kind is new.
- The networks were trained on photographs of everyday things, which is
  why a can scores well. Whatever is unlike ImageNet (a block, a
  dispenser) may not.

### For the user to decide

The check passes in the sense the feature set: most of the 18, few false
alarms, better than the measurements. **Whether it finds a kind of object
it was never shown is the open question,** and only more labels, of more
kinds, answer it (TF43.2, TF43.3). TF43.3 should hold out kinds as well
as a room.

## TF43.2 — The first labelling round (2026-12-28)

**The page** (`prototypes/proto-6/label_server.py` and `label_page.*`): 40
tiles a page; a click marks a tile *object*, a second *can't tell*, a third
clears it; finishing a page counts the rest as *not an object*. Each click
is saved on the robot. The user: "The page looks fine."

**The tiles** (`label_tiles.py`): every tracked object of `room2` and
`hard01` with 5 or more sightings, three views the colour picture shows
(nearest, middle, farthest), no score consulted. 344 tiles, 121 tracked
objects. **A post and a column are not objects** (the user, before
labelling).

**The user's answers** (`process/07-runs/tf43-labels/answers.json`): all 9
pages; **42 objects, 302 not, none "can't tell".**

| | Object | Not |
|---|---|---|
| `hard01` | 33 | 186 |
| `room2` | 9 | 116 |

- **22 of the 121 tracked objects** have a view the user called an
  object; in 15 of those 22, another view of the same tracked object was
  called not one. A label belongs to the tile.
- **By the pipeline's own final status,** of 104 tiles of *promoted*
  objects the user called 23 an object; of 83 *dropped*, 11.

## TF43.1 — Repeatability, got for free

37 of the 344 tiles show a candidate the user had already judged among
the 83, some hours earlier, by voice from sheets. **37 of 37 the same.**
Same day, so not the test over days that TF43.1 describes, but the line
the user draws is steady.

## TF43.3, first part — Across the two rooms (2026-12-28)

Same settings as TF43.0: MobileNetV3-small features, masked tiles,
logistic regression, 0.5.

| Trained on | Tested on | Found | False alarms | Separation |
|---|---|---|---|---|
| `hard01` (33 yes of 219) | `room2` | 6 of 9 | 8 of 116 | 0.86 |
| `room2` (9 yes of 125) | `hard01` | 11 of 33 | 1 of 186 | 0.86 |
| both, each tracked object held out | | 28 of 42 | 18 of 302 | 0.87 |

By range, both rooms, each tracked object held out:

| Range | Found | False alarms |
|---|---|---|
| to 1 m | 14 of 19 | 5 of 34 |
| 1 to 1.5 m | 10 of 15 | 7 of 85 |
| beyond 1.5 m | 4 of 8 | 6 of 183 |

- **Weaker than on the 83** (0.95 there, 0.87 here). The 83 were two
  views each of objects that already had a verdict, an easier set; these
  are every tracked object.
- **Two thirds of the user's objects found, 6% of the rest let through.**
- **It misses things plain to the eye** (`errors.jpg`): a roll of tape at
  0.6 m, the nesting doll at 0.6 m, a blue book, stacked blue bins.
  Features from a network that was never trained on our tiles, and 42
  examples, are not enough.
- **Some "false alarms" look like objects** and may be slips in the
  labelling: 107 and 193 (the white box), 52 (the doll, blurred). To be
  asked.

## TF43.2, completed — 650 tiles (2026-12-28)

`disc3` and `sun01` added by the same rule: 306 more tiles, numbered on
from 345. The user labelled all 17 pages, and on a second look changed
three of the first 344 to *object* (52, 107, 193; the white box and the
blurred doll). **The cross-room numbers above were made before that
change, with 42 objects.**

| Recording | Object | Not |
|---|---|---|
| `disc3` | 15 | 151 |
| `sun01` | 23 | 117 |
| `hard01` | 33 | 186 |
| `room2` | 12 | 113 |
| all | **83** | **567** |

232 tracked candidates; 49 have a view called an object.

## TF43.3 — Train on three recordings, test on the fourth (2026-12-28)

**Settings, fixed before any result was read** (`train_field.py`):
MobileNetV3-small with ImageNet weights, on the masked tiles.

- **As it comes:** logistic regression on its features (TF43.0's
  settings).
- **Trained further:** 12 epochs, batch 32, AdamW (1e-4 network, 1e-3
  head), batch-norm statistics frozen, loss weighted by class size;
  random crop of 80 to 100%, mirror, brightness and contrast by 20%. The
  last epoch is tested. Called an object at 0.5. About 9 minutes a fold
  on the Pi.

Each recording tested by a classifier that never saw it:

| Held out | As it comes: found | false alarms | Trained: found | false alarms |
|---|---|---|---|---|
| `disc3` | 11 of 15 | 8 of 151 | 11 of 15 | 9 of 151 |
| `sun01` | 21 of 23 | 12 of 117 | 22 of 23 | 13 of 117 |
| `hard01` | 21 of 33 | 7 of 186 | 24 of 33 | 6 of 186 |
| `room2` (the other room) | 2 of 12 | 8 of 113 | **8 of 12** | **3 of 113** |
| all | 55 of 83 | 35 of 567 | **65 of 83** | **31 of 567** |
| separation | 0.90 | | 0.93 | |

Trained, by range:

| Range | Found | False alarms |
|---|---|---|
| under 0.75 m | 29 of 30 | 6 of 25 |
| 0.75 to 1 m | 7 of 9 | 6 of 52 |
| 1 to 1.5 m | 18 of 24 | 7 of 157 |
| beyond 1.5 m | 11 of 20 | 12 of 333 |

By tracked candidate (called when any of its three views is): 38 of the
49 with an object view; 17 of the 183 without. **For choosing the view to
name:** in 42 of the 49, the classifier's top-scored view is one the user
called an object.

### What it says

- **Training helps most where it matters:** on the room never seen, 2 of
  12 becomes 8 of 12, with fewer false alarms.
- **Overall 78% found, 5% let through.** Close up (under 0.75 m) it finds
  29 of 30.
- **It is confident when wrong:** most misses score under 0.05 and many
  false alarms over 0.9, so moving the threshold buys little (finding 80%
  costs 54 false alarms).

### Much of the disagreement looks like the labels, not the classifier

`process/07-runs/tf43-labels/trained-let-through.jpg` and
`trained-missed.jpg`. Looking at the 31 let through and the 18 missed
(read after the fact, by Claude; for the user to confirm):

- **The same thing is labelled both ways.** The upright newspaper-covered
  box: 333 and 572 *object*, 243, 509 and 420 *not*. The small painted
  box: 513 *object*, 345, 530 and 555 *not*. The pink brick box: 375
  *object*, 636 *not*. The white box: 86 *not*, after 107 and 193 were
  changed to *object*.
- **Perhaps 12 to 15 of the 31 "false alarms" show a whole thing on the
  floor.** If so the true false-alarm rate is nearer 3%.
- **Real misses are of kinds seen once:** the stacked blue bins (23), the
  blue book and mat (242, 170), the tape dispenser (159, 220, 257), the
  white roll (161, 196).
- **Real false alarms** include a wall base (44), bare carpet (77), a
  shelf of boxes (403, 411) and the heater (336, 630).

### Limits

- 83 objects, about 25 distinct things, one house, one judge, one pass of
  labelling with no second look except on three tiles.
- A kind of thing seen in only one recording is, when that recording is
  held out, a kind never seen.
- The time a tile takes on the Pi with the stack up is not measured.

## TF43.3 again, after a second look at the labels (2026-12-28)

The user looked again at the 49 tiles where the trained classifier and
the labels disagreed (current answers shown, not which way the classifier
went): **5 changed to *object*** (345, 530, 555, 509, 636), one to *not*
(333). Final labels: **87 objects, 563 not.** The first pass is kept in
`answers-first-pass.json`. A second look at disagreements only pulls the
labels toward the classifier, so both are given, scored against the final
labels:

| Trained on | Found | False alarms |
|---|---|---|
| first-pass labels | 70 of 87 | 26 of 563 |
| corrected labels | 66 of 87 | 21 of 562 |

(The corrected run left tile 333 out; it was "can't tell" when it
started.) By recording, corrected: `disc3` 10 of 15 and 7 of 151; `hard01`
24 of 32 and 6 of 186; `sun01` 26 of 28 and 7 of 112; `room2` 6 of 12 and
1 of 113. Under 1 m: 37 of 40.

- **No real change:** the difference is within what these counts can
  show. Cleaner labels were not what held it back.
- **`room2`, the other room, stays the weak one:** half its object views
  found. More kinds of thing in the training set is what it needs.

## TF43.4, the naming part — the two best views of each target (2026-12-28)

The user: "We can use this local network to decide which images have an
object, and multiple images get associated with being the same target,
and only then do we ask Roboflow to name them."

**How** (`cut_views.py`, `train_final.py`, `name_views.py`):

- One classifier trained on all 650 labels and saved
  (`prototypes/proto-6/out/object_or_not.pt`).
- For each of the 55 tracked targets with a view accepted in the held-out
  test, up to 24 views spread over its range: 847 views.
- Each view scored. A target is **accepted** when its best view scores 0.5
  or more; its second view is the next best at 0.5 or more and a second or
  more apart in time.
- Each accepted target sent once to Roboflow's naming model (Qwen3.5 2B,
  the package's prompts, two views side by side): once as plain crops,
  once as masked tiles. 86 requests.

**Result** (`process/07-runs/tf43-naming/names.jpg`, `names.json`):

- **43 targets accepted, 35 with two views.**
- **Every one of the 43 shows a thing the user placed** (read from the
  pictures by Claude; for the user to confirm). No chair, leg, post,
  rug or baseboard among them. Of 232 tracked candidates, 189 were not
  sent.
- **The names fit the picture in nearly all:** can, soda can, Diet Coke
  can, tape, tape measure, matryoshka doll, statue, tea box, wooden box,
  box, crate, newspaper.
- **Names that miss:** "beer can" for the seltzer can (5 targets), "brick
  wall" for the pink brick box, "glass block" for the white box seen
  once, "newspaper", "poster" or "book" for the box covered in newsprint
  (it reads as one).
- **Plain against masked: the same name in 31 of 43,** and no clear
  winner in the other 12 ("box" against "tea box", "newspaper" against
  "book"). Masking helps the classifier; it does not help the naming
  model.
- **Earlier names for the same `room2` things** (TF39.13, views chosen by
  sharpness and size): the white box was "sink", the squishy doll
  "baby". Here: "box" and "statue".

**What it shows that is not about naming:**

- **Several targets are one thing tracked more than once** (the seltzer
  can, the newsprint box, the tape measure each appear two to four
  times).
- **Some pairs show two different things** (`disc3` 63: a can and the
  newsprint box; `hard01` 3: two different boxes; `sun01` 19: two
  different cans). The tracked target mixed them. Choosing views by score
  does not cure mixing; associating only accepted views might.

**Limits:**

- **The classifier had seen three views of each of these targets** in its
  training. Its picks are flattered; the names are not.
- Which placed things were *not* accepted is not counted here. That, and
  the catalogue with the filter on, is the rest of TF43.4.
- No name was scored against a sheet; the judgement of "fits" is by eye.

## TF43.4, the replay — the filter before association (2026-12-29)

**How** (`prototypes/proto-6/filter_replay.py`; settings fixed before any
result): the package's proposer, then each candidate's masked tile scored
by the classifier, then the package's placement, association, see-through
and structure tests untouched. Scored with
`dome_semantic.discovery.scoring` against each sheet.

- **Each recording judged by a classifier that never saw it**
  (`object_or_not-without-room2.pt`, `-without-hard01.pt`; TF43.3's
  settings).
- **Lenient:** a rejected candidate is left out; one the colour picture
  does not show is kept unjudged. **Strict:** only accepted candidates are
  kept.

| | Candidates | Not shown by the colour picture | Accepted | Rejected |
|---|---|---|---|---|
| `room2` | 1,850 | 751 | 174 | 925 |
| `hard01` | 2,939 | 1,187 | 333 | 1,419 |

### `room2` (4 placed)

| | Placed kept | Kept on no row | Tracked |
|---|---|---|---|
| no filter | 4 of 4 | 15 | 92 |
| lenient | 4 of 4 | 13 | 82 |
| **strict** | **4 of 4** | **0** | **11** |

The post: unknown, kept, and not tracked at all, in that order.

### `hard01` (10 placed)

| | Placed kept | Kept on no row | Tracked |
|---|---|---|---|
| no filter | 6 of 10 | 9 | 130 |
| lenient | 6 of 10 | 10 | 116 |
| **strict** | **4 of 10** | **2** | **19** |

Strict, row by row:

| Object | No filter | Strict |
|---|---|---|
| Fresca can | kept | kept |
| small box | kept | kept |
| photo box | kept | kept |
| roll of tape | kept, twice | kept, once |
| Diet Coke can | kept | **candidate**: 6 accepted views, all from one viewpoint |
| tape dispenser | kept | **none**: no view accepted |
| big box | wall | wall |
| Diet Coke can at the big box | none | wall (joined to the big box) |
| Fresca carton | wall | wall |
| book | dropped | none |

### What it says

- **Strict removes nearly everything that is not an object:** 15 to 0 and
  9 to 2. The two left in `hard01` (0.11 and 0.13 m across, 15 views each)
  have not been looked at; they may be real things not on the sheet.
- **Lenient is of no use.** Two candidates in five fall outside the colour
  picture; kept unjudged, they bring the fragments back.
- **Strict costs two placed objects in `hard01`,** for two different
  reasons:
  - *The tape dispenser* is a kind the classifier does not accept (it
    missed it in the tile tests too). More kinds in the training set.
  - *The Diet Coke can* was accepted six times but from one viewpoint;
    promotion asks for five sightings from two. That rule was set for
    unfiltered candidates and can be looked at again now that each
    sighting has already passed a test.
- **The three at the wall are not the filter's doing:** the structure test
  calls them wall with or without it.
- **Duplicates fall away:** the roll of tape is one object, not two.

### The cost on the Pi (from the frame-sampling check, 2026-12-29)

Measured on `room2` with the Pi under other load (pessimistic),
`prototypes/proto-6/frame_policy.py`: a looked-at frame costs about
160 ms (proposer 55, outlines and tiles 31, network 79 for about two
tiles). **At one frame in five that is about 31% of one core.** The
prototype's ring and tile code is far slower (about 390 ms a frame); a
cropped version gives identical tiles and is what the package needs.
Looking at every frame until something is accepted (the user's idea) costs
about three times as much and on `room2` found one more thing; not worth
it at this driving speed.

### Limits

- Two recordings, 14 placed objects, one house.
- The classifier had not seen the replayed recording, but had seen the
  other recording of the same room for `hard01` (`disc3`, `sun01`).
- Names were not sent in this replay; the naming test above used a
  classifier that had seen every recording.

## TF43.4, two checks on `hard01` with the strict filter (2026-12-29)

Asked for by the user before the filter is built (decision D2).
Scripts: `prototypes/proto-6/false_views.py`, and `filter_replay.py` with
`promotion` as its fifth argument. Images:
`process/07-runs/tf43-replay/hard01-false-views/`.

### Check 1: what the two false objects show

Every accepted candidate placed within 0.25 m of each false object's map
position was saved (classifier `object_or_not-without-hard01.pt`).

| Object | Position in `map` | Views saved | Shows |
|---|---|---|---|
| #9 | (-0.77, -0.84) | 18 | **the Diet Coke can**, in every view, from two sides |
| #12 | (0.41, -2.04) | 16 | a black chair leg in front of the white heater; 14 of them one view from a standstill at 1.94 m |

(Read from the images by Claude.)

- **#9 is a placed object, counted false by the scorer.** The sheet puts
  the Diet Coke can at (-1, -1) in `map`; #9 is 0.28 m from that, outside
  `MATCH_RADIUS_M` (0.25 m). The row was scored "candidate" on #15, a
  second track of the same can (6 sightings, 1 viewpoint, 0.06 m off).
- **So the strict filter did not lose the Diet Coke can.** It tracked it
  twice, about 0.2 m apart. The other kept rows are 0.14 to 0.20 m off
  their sheet positions; `hard01` was scored with no fitted start pose.
  The user declined fitting one (2026-12-29, D13), so the scorer's counts
  stand as printed.
- **Read by eye:** 5 of 10 placed objects found, 1 false object (the
  chair leg at the heater). **By the scorer:** 4 of 10 and 2.
- The one placed object the filter loses is the tape dispenser.

### Check 2: promotion loosened

Four promotion rules, fixed before any result, strict filter, same
classifier. 333 accepted candidates in each.

| `min_sightings`, `min_viewpoints` | Listed kept (scorer) | False (scorer) | What changed |
|---|---|---|---|
| 5, 2 (the package's) | 4 | 2 | reproduces the earlier replay |
| 3, 2 | 4 | 2 | nothing |
| 5, 1 | 5 | 2 | #15 (the can's second track) promoted; #18 promoted, a second copy of the photo box |
| 3, 1 | 5 | 2 | the same as 5, 1 |

- **The number of sightings is not what holds anything back;** the
  viewpoint rule is.
- **One viewpoint adds only copies:** the can is then in the catalogue
  twice (#9 and #15) and the photo box twice (#10 and #18). No new placed
  object is found, and no new furniture comes in.
- **Nothing to gain from loosening promotion on this recording.** The can
  it was meant to bring back was already found (check 1).

### Limits

One recording. The reading of the images is by Claude, not confirmed by
the user.

## The classifier as an ONNX file (2026-12-29)

The user chose ONNX Runtime to run the classifier in the package (D23).
`prototypes/proto-6/export_onnx.py` exports the classifier trained on all
650 labels (`out/object_or_not.pt`) to `out/object_or_not.onnx`, with the
input scaling and the sigmoid inside the file: tiles go in as float32 in
[0, 1], shape (n, 3, 224, 224); scores come out in [0, 1].

All 650 labelled tiles scored both ways on the Pi (torch 2.13,
onnxruntime 1.32):

| | |
|---|---|
| File size | 3.7 MB |
| Largest difference between the two scores | 0.00001 |
| Tiles whose verdict at 0.5 differs | 0 of 650 |
| Accepted | 91 by each |

(91, not 87: this classifier was trained on these same tiles, and the
count is of its verdicts, not of the labels.)

The export needs the `onnx` and `onnxscript` Python packages, which are
not installed on the robot; it was run from a throwaway environment.
Running the file needs only `onnxruntime`.

## TF43.6 — the filter in the package (2026-12-29)

**Built:** `discovery/object_filter.py` (verdicts, the `Judge` interface,
`load_judge`) and `discovery/tiles.py` (the tile, computed in a window round
the candidate).

**The classifier** (D23, ONNX Runtime; D22, the file in the package):
`discovery/onnx_judge.py` runs `discovery/models/object_or_not.onnx`, the
classifier trained on all 650 labels; `setup.py` installs it and
`package.xml` has `python3-onnxruntime-pip`. Without `onnxruntime` or the
file the node runs with the filter off and says so once.

**Acceptance replay** (`prototypes/proto-6/package_replay.py`): `room2`
through the package's `LiveChain`, the PyTorch judge injected
(`object_or_not-without-room2.pt`). Every number is the prototype's.

| `room2` | Candidates | Not shown | Accepted | Rejected | Listed kept | False | Tracked |
|---|---|---|---|---|---|---|---|
| filter on | 1,850 | 751 | 174 | 925 | 4 of 4 | 0 | 11 |
| filter off | 1,850 | | | | 4 of 4 | 15 | 92 |

**With the package's own judge and shipped file** (`package_replay.py
onnx`):

| `room2` | Candidates | Not shown | Accepted | Rejected | Listed kept | False | Tracked |
|---|---|---|---|---|---|---|---|
| shipped file | 1,850 | 751 | 274 | 825 | 4 of 4 | 0 | 12 |

It accepts more than the held-out classifier (274 against 174) because it
was trained on `room2`'s labels too: this is not a test on an unseen room.
On the same weights it and PyTorch agree (0.00001 on the 650 labelled
tiles).

**Threads** (60 images, 2.2 tiles each, the judge alone):

| Threads | Wall ms, mean | Processor ms, mean |
|---|---|---|
| 1 | 35 | 36 |
| 2, no spinning | 25 | 45 |
| 2, spinning (the default) | 24 | 73 |

**One thread** is used.

**Tiles:** on all 1,850 candidates the package's "shown" equals the
prototype's, and each of the 1,099 shown tiles is pixel-identical to
`tile_of` resized to 224.

**Views by score:** each of the 4 promoted objects had two crops to send,
scores 0.96 to 1.00, 1.5 s or more apart. Nothing was sent; names by these
views through the package are not measured.

**Time on the Pi** (load average about 3, a processed frame is 1 in 5):

| Step | Frames that did it | Mean ms | Median | p90 | Mean ms over all 569 |
|---|---|---|---|---|---|
| mask, ring, tiles | 545 | 17 | 15 | 31 | 16 |
| judge, ONNX Runtime, 1 thread | 484 | 35 | 30 | 63 | 30 |
| judge, PyTorch, 1 thread (for comparison) | 484 | 55 | 52 | 75 | 46 |

The colour image's decode adds about 3 ms. The proposer was not timed
again (55 ms in the frame-sampling check).

**Not verified:** the node itself was not run (no ROS node was started, no
`colcon build`), so the parameters, the colour subscription with naming off
and the log lines are untested on the robot.

## TF43.6, the node started once (2026-12-29)

After `colcon build` of dome_semantic, `discovery_node` was started alone
on a separate ROS domain (`ROS_DOMAIN_ID=99`, nothing else on it) for ten
seconds, with only `run_folder` set:

    the run is kept in <folder>
    object classifier loaded: filter on, choice of views off
    waiting for slam's first key scan on /pose

- The installed package holds `discovery/models/object_or_not.onnx`, and
  the node finds and loads it with `onnxruntime` from the user's
  site-packages.
- "Choice of views off" is because naming was off in this start (no model
  server URL), as built.
- **Not checked:** a run with the camera, slam and naming, which is
  dome2's robot check TF26.2 (`dm discover`).

## The first live run with the filter: `disc4` (2026-12-29)

`dm discover MAP=disc4`, driven by the user for 12 minutes, the filter and
the choice of views on, names from Roboflow. The run is in
`~/.dome/discovery_runs/disc4/2026-12-29-133929/`; the crops sent for
naming are on one sheet, `process/07-runs/disc4/named-objects.jpg`.

| Measure | Value |
|---|---|
| Depth images processed | 1,297 |
| Candidates | 4,693 |
| Rejected | 1,998 |
| Not shown in the colour image | 1,900 |
| No colour image | 194 |
| Accepted | 601 |
| Tracked objects | 35 |
| Promoted, all named | 10 |
| Wall or unknown space | 8 |
| Dropped by the see-through test | 12 |
| Candidates | 5 |

- **The user's account:** about 8 things were on the floor. One distinct
  mistake in a name: "ottoman" is a small white plastic box. "Stone block"
  was nothing: no thing stood there; the "box" 0.22 m from it is correct.
- **From the crops:** "stone block"'s two views show the same marbled box
  as its neighbour, so it is a second object for one thing, not an object
  made from floor or wall. Nine promoted objects are distinct real things.
  No promoted object is a wall, a furniture leg or empty floor.
- A Fresca box against white furniture was named from one view and then
  ruled out as "wall".
- The small yellow figure was named "Buddha statue" on an object later
  dropped; the promoted object beside it was named "plastic duck".
- `objects.json` was written within 0.1 s of the last line of
  `candidates.jsonl`: the save at shutdown (I02) worked.
- **Not measured:** no answer sheet, so no score; no bag was recorded, so
  the run cannot be replayed; the 194 candidates with no colour image were
  not looked into.
- **Added by the user afterwards:** the small yellow figure was knocked
  over by the robot and pushed to about where "plastic bag" was promoted.
  So "plastic duck" (its first place) and "plastic bag" (where it ended)
  are one thing that moved during the run, which the pipeline assumes does
  not happen. Tally: 10 promoted for about 8 things; the two extra are the
  second object on the marbled box and the figure's first place. The robot
  was driven with Nav2 goals; the low-obstacle marks from the camera's
  depth were on (the default) and did not keep it off the figure, about
  7 cm high. Not investigated: no bag of the run exists.
