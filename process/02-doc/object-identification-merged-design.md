# Object identification: the merged design

*Written 2026-12-19. It joins two bodies of work that were made apart, and
says which answer is taken at each stage and what would change that.*

## The two sources

* **F38** is the measured work: the design note
  (`dome2/process/02-doc/design-object-discovery.md`), the prototypes in
  `prototypes/`, and the results on the recordings `disc1`, `disc3` and
  `wall1` (`process/04-tasks/results/TF38-results.md`).
* **The proposal** was `object-identification-proposal.md`, written from the
  papers and the hardware without looking at F38. It had no measurements.
  The file has been deleted as superseded: what this document took from it
  is stated in the sections below. Its text is in the git history, last at
  commit `47857d4`.

**Neither was edited by this document.** F38's files change only through
F38's own steps.

## The rules

* **A measurement beats an argument.** Where F38 measured something, its
  answer stands, whatever the proposal says.
* **An untested idea is a hypothesis,** from either source. It is adopted
  only when its test passes on the recordings.
* **The recordings and the ground-truth sheets are the neutral ground.**
  Thresholds fitted on them are not: a new idea must not need a number
  fitted to `disc1`.
* **New code goes beside the old, not into it.** `proposer.py` and
  `associate.py` stay as the baseline. A new module takes the same
  sightings in and gives objects out, so `score_objects.py` scores both the
  same way.

## Stage by stage

### 1. Sensing: the depth picture

This stage is not an algorithm. It is the depth picture the camera sends
ten times a second, which stages 2 to 6 work from. The colour picture is
used only from stage 7 on, and is described there.

**Depth is the foundation and stays.** Stage 2 finds objects from the depth
picture alone. The only question here is how fine the depth is, and whether
one camera setting should change to make it finer.

**The depth picture.** 640 by 360 pixels, 70° across; each pixel holds the
distance to whatever it sees.

* The camera finds distance by matching each spot between its left and
  right lenses. As set today it matches to the nearest whole pixel, so
  distance comes out in steps, not smoothly. The steps grow with distance:
  **4 to 5 cm at 1.4 m** (measured).
* A setting called *subpixel* makes the steps several times finer. It is
  off. `dome_vision` chose that because it gave no gain on the floor, and
  because it cannot be combined with the setting that lets the camera
  measure as near as 0.2 m.

**What each source assumed.**

* **F38** uses the depth picture exactly as described above.
* **The proposal** guessed better than the camera gives: distance good to
  3 cm at 2 m.

**Evidence.** A can standing 10 cm in front of a wall cannot be told from
the wall at 1.5 m: the gap is about two depth steps.

**Chosen: the depth picture as the camera sends it today.** The proposal's
guess was wrong.

**Overturned if** turning subpixel on lets depth separate that can from the
wall (H4). Then the setting changes.

**Measured 2026-12-20 (`sun01`, subpixel on):** cans smear over the map as
much as without it, about 0.1 m² each at 1.1 m. The choice stands. H4's
own test, the can 10 cm from a wall, was not recorded.

### 2. Proposing from geometry

* **F38:** points above a 4 cm floor cut, dropped on a top-down grid of 3 cm
  cells, clustered; depth borders, image edges and the left band removed.
* **Proposal:** groups in the depth image, walls labelled first from the
  lidar map.
* **Evidence:** ten of the eleven listed objects are soundly found across
  the two recordings, the 5 and 6 cm boxes among them. The sources of the
  false candidates are known.
* **Chosen: F38's proposer, unchanged.**
* **Overturned if:** this will not be overturned, because the proposal's
  way of grouping points has never been run and there is no reason to
  expect it to do better than F38's. No test planned.

### 3. Placing sightings on the map

* **F38:** each sighting is kept relative to the robot pose it was seen
  from, and placed through the corrected path.
* **Proposal:** cells on the map that vote for an object.
* **Evidence:** the recorded poses were up to 0.20 m off. With them one can
  is three objects; through the corrected path it is one.
* **Chosen: F38's.** The proposal's map would smear exactly as the old
  tracker did.
* **Overturned if:** this will not be overturned, because the proposal's
  map has the fault that was measured in the old tracker. No test planned.
* **Open for both:** the corrected path comes from a saved file after the
  run, through a reader tied to one build of the mapping software. Nothing
  here yet works while the robot drives.

### 4. Associating sightings into objects

* **F38:** distance between centres, under a gate equal to the object's size
  held between 0.20 and 0.40 m, then a joining pass.
* **Proposal:** overlap of footprints. F38's note lists the same idea from
  the literature, untried.
* **Evidence:** the gate gives one object for each listed object on both
  recordings. Its three limits were fitted on `disc1`. Pieces of one wall,
  one chair or one row lie further apart than 0.40 m and stay separate.
* **Chosen: the gate, as baseline.** Overlap is H2. It needs each sighting
  to keep its footprint, relative to the robot.
* **Measured 2026-12-19 and 20 (H2): the gate stays.** With footprints as
  the union of their cells, neighbours are swallowed, listed objects among
  them, on all three recordings. With only each footprint's core, the
  result is about the gate's. A can's footprint smears over about half a
  metre, which is what defeats overlap.

### 5. Confirming, and removing

* **F38:** promoted at 5 sightings from 2 viewpoints, 0.5 m or 30° apart.
  An object not seen on several visits becomes stale; that part is untried.
* **Proposal:** a running score raised by sightings and lowered whenever the
  camera sees through the object's place to something farther.
* **Evidence:** the promotion rule holds on both recordings. Nothing is ever
  demoted: four false objects in open floor survive on `disc1`.
* **Chosen: F38's promotion rule.** Seeing through is H1.
* **Measured 2026-12-19 and 20 (H1): seeing through is added.** An object is
  removed when more frames see past its place than see it. No listed object
  was lost on any of the three recordings. Of the removals judged by eye, 23
  of 25 were right, 1 was a person and 1 a real thing (a chair's caster);
  2 of the 6 false objects on `disc1` survive. So far it runs over a whole
  recording at once, not as the robot drives.

### 6. Telling walls from objects

* **F38:** an object is on a wall when the nearest occupied piece of the
  saved lidar map is within 0.15 m and at least 0.40 m long.
* **Proposal:** the same idea in other words.
* **Evidence:** 10 of 11 walls marked; two record sleeves side by side
  wrongly marked; the margin is thin.
* **Chosen: F38's test, as baseline.** Neither source has a better
  geometric answer. The naming model's verdict ("this is a wall") is tried
  as part of H5.

### 7. Boundaries from appearance

**The colour picture** enters here. It is 512 by 512 pixels but only 43°
across, the middle part of the 70° that depth sees. So an object near the
left or right side of the depth picture has no colour at all. The proposal
assumed a sharp full-size colour crop of any object on request; the camera
does not send one today.

* **F38:** colour describes what depth found and does not propose, because
  a whole frame takes 3.3 s on the Pi (145 s to outline everything).
* **Proposal:** geometry prompts the segmenter; a sweep of whole frames for
  flat things.
* **Evidence:** outlining everything separated both cans from the wall at
  1.5 m, and each record sleeve from the other. A box drawn from depth
  missed the can. So prompting from geometry alone leaves the hole: what
  depth merges is never asked about.
* **Chosen: appearance as a second proposer, on the Mac's GPU** (H3). This
  is neither source's first answer; it is what the `wall1` test and the
  user's decision to use the Mac make possible.

### 8. Describing and naming

* **F38:** a mask and an embedding per object; "can" and "cup" become saved
  text queries. Not yet run (TF38.6).
* **Proposal:** a name at once, a nearest word in seconds, and a name with a
  description from a vision-language model, which is given the measured size
  and returns a verdict on whether it sees one object.
* **Evidence:** none on either side.
* **Chosen: both.** The embedding and the text queries as F38 has them,
  since TF38.6 is the test for replacing the can and cup detector. Naming is
  H5.

### 9. Where it runs

* **F38:** the Pi and the Ubuntu VM's CPU.
* **Proposal:** the Pi, and a model server on macOS (the user put the Mac
  back in play on 2026-12-19).
* **Evidence:** on the Pi, 3.7 s to outline one object and 0.4 s to embed
  it; on the camera, a small detector at 16.8 a second. The Mac is
  unmeasured.
* **Chosen: the Mac's model server for whole frames and naming; the Pi's
  per-object rate as the fallback** when the Mac is out of reach.

### 10. Later

* **A detector trained on the robot's own objects, on the camera:** both
  sources agree, and the rate is measured. Still deferred.
* **Sightings beyond depth range:** the proposal only. Deferred.

## The hypotheses

Each runs on recordings already made, except H4.

| | Idea | Test | Passes when |
|---|---|---|---|
| H0 | The Mac as model server | Time the segmenter on whole `disc3` frames, and the embedder on crops | A whole frame outlined in about a second or less |
| H1 | Seeing through lowers an object's score | `disc1` and `disc3`, through `score_objects.py` | The false objects 17, 21, 22 and 25 on `disc1` and 13 on `disc3` are gone; every listed object now promoted still is |
| H2 | Association by overlapping footprints | The same two recordings, beside the gate | One object per listed object, close pairs apart, with no limit fitted to a recording; no more pieces per real thing than the gate gives |
| H3 | Appearance proposes | `wall1a`; the sleeves and chair on `disc1` | Both cans proposed at 1.5 m; two sleeves, not a wall; the chair's legs joined |
| H4 | Finer depth steps | Record the wall test again with subpixel matching on, all three cans in view | The can 10 cm from the wall is proposed alone at 1.5 m. Report also the nearest range and the camera's load |
| H5 | Naming, with size and a verdict | The eleven listed objects and the unlisted ones already identified | A person accepts each name; walls are called walls; a chair leg is called part of a chair |

**H0 comes first:** H3 and H5 need it. H1, H2 and H4 need nothing new.

### Results so far

Details, numbers and pictures: `prototype-new/results.md`.

| | Result | Decision |
|---|---|---|
| H1 | Passes on `disc3` and `sun01`; on `disc1` false objects 17 and 24 survive. No listed object lost anywhere | **Kept** |
| H2 | Fails: union footprints swallow neighbours; core footprints are no better than the gate | **Dropped**; the gate stays |
| H4 | Footprints no tighter with subpixel on (`sun01`); its own test, the can by the wall, not recorded | **Dropped** for now; the camera setting stays as it was |
| H0, H3, H5 | Not tried | Next |

## The held-out recording

One new layout that neither source has been tuned on, with the hard cases:
two objects touching, one against a wall, a chair, something flat, something
2 cm tall. It is recorded once the hypotheses have been tried, and used
only for the final comparison of baseline against merged.

**`sun01` (2026-12-20)** is a new layout that nothing was tuned on, with six
objects, the lowest 5 cm tall. It served as the held-out test for H1 and
H2. It has none of the hard cases above, so the hard-case recording is
still to be made.

## Decisions for the user

1. **Close F38 on its decision step** (TF38.10) with "yes, for geometry",
   and file this design as the feature that follows?
2. **Is H4 allowed?** It changes a camera setting in `dome_vision`, outside
   `prototypes/`, for one recording. *Answered yes; recorded as `sun01` on
   2026-12-20, and the setting put back.*
3. **May images go to a cloud model** for H5, or is naming tried on the Mac
   only? *Answered 2026-12-22: Roboflow's hosted models will be used,
   and the Mac will not. H3, which needs whole frames outlined, is on hold.*
