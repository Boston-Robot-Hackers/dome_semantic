---
system: "Inputs: Candidates with the color image taken alongside their Depth Image and their object scores, and the ObjectCatalogue's promoted TrackedObjects. Outputs: a name and a one-sentence description for each TrackedObject."
version: 8
last_update: 2026-12-29
---

# Naming Objects

*Version 8. Last updated 2026-12-29.*

## Abstract

Label-free discovery finds what stands on the floor without a list of kinds
of object. Its result, the [ObjectCatalogue](#objectcatalogue), is a list of [TrackedObjects](#trackedobject),
each with a position and a size but no indication of what it is. Naming
Objects adds a common noun and a one-sentence description to each. A
vision-language model can name almost anything it is shown, but the result
depends on the image: sent a whole camera image, or one cut in the wrong
place, it names something else.

**Approach.** Each [Candidate](#candidate), one thing proposed from one [Depth Image](#depth-image), is
cut out of the color image taken at the same moment, a [ColourFrame](#colourframe). The
cut-out is an [ObjectCrop](#objectcrop). Once a [TrackedObject](#trackedobject) is promoted (seen often
enough, from enough directions), [ObjectCrops](#objectcrop) are chosen among its [Sightings](#sighting)
(its [Candidates](#candidate) placed on the map): one or two *Views*, the [ObjectCrops](#objectcrop) to
send. With object scores they are the highest scoring ones. Without, they
are two large sharp [ObjectCrops](#objectcrop) taken from places apart, or failing that the
single sharpest. They are sent to the *Naming Model*, Qwen3.5 2B, two Views
as one image. A [TrackedObject](#trackedobject) named from one View is asked about once more
when it has two.

**Inputs and outputs.** [Candidates](#candidate) come from the Proposer, the stage of
*Proposing Candidates from a Depth Image* that finds compact shapes rising
from the floor by geometry alone. Judging Candidates, described in *Judging
Candidates*, gives each [Candidate](#candidate) a score from 0 to 1 with a classifier
trained to tell an object from anything else and, when it is filtering,
passes on only the [Candidates](#candidate) scoring 0.5 or more. [ColourFrames](#colourframe) come from
the camera, and [TrackedObjects](#trackedobject) from the [ObjectCatalogue](#objectcatalogue), built by *From
Sightings to a Catalog*. The output is one [Naming](#naming) per [TrackedObject](#trackedobject),
published with it, intended for the mission layer, and shown on the
operator's map.

This Mechanism is part of label-free discovery. *Label-Free Discovery:
Overview* shows how its Mechanisms connect.

## The stages

```mermaid
flowchart LR
    C[Candidates and scores] --> K[Cropping]
    P[ColourFrame] --> K
    K -->|ObjectCrops, kept with their Sightings| S[Choosing the Views]
    O[(ObjectCatalogue)] -->|promoted TrackedObjects| S
    S -->|one or two Views per TrackedObject| A[Asking for the Name]
    A -->|Naming| R[name and description]
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Cropping | the [Candidates](#candidate) of one [Depth Image](#depth-image), with their scores; its [ColourFrame](#colourframe); the camera's pose on the robot | one [ObjectCrop](#objectcrop) per [Candidate](#candidate), or none | both images were taken at the same moment, from the same point |
| Choosing the Views | one [TrackedObject](#trackedobject) with its [Sightings](#sighting) | the Views: two [ObjectCrops](#objectcrop), one, or none | most [Sightings](#sighting) show the same physical thing; [ObjectCrops](#objectcrop) taken apart show it from different directions |
| Asking for the Name | promoted [TrackedObjects](#trackedobject) and their Views | one [Naming](#naming) per [TrackedObject](#trackedobject) | each View shows one main object, the same one in both |

## Stage 1: Cropping

### The idea

A [Candidate](#candidate) has a measured position, width, depth and height relative to the
robot. These define an upright box standing on the floor. Projecting the box
into the [ColourFrame](#colourframe)'s image shows where the [Candidate](#candidate) appears there, and a
square around that area, with a margin, is the [ObjectCrop](#objectcrop). When [Candidates](#candidate)
are filtered, only the accepted ones are cut out.

The [Candidate](#candidate)'s position in its own [Depth Image](#depth-image) is used, never the
[TrackedObject](#trackedobject)'s position on the map. In an early trial that placed
[ObjectCrops](#objectcrop) from the map, half
of them missed the physical object (results file).

### The data structures

**Data structure: <a id="depth-image" class="def">Depth Image</a>**

A [Depth Image](#depth-image) is one image from the depth camera, an input: a distance at
every pixel. The code has no class for it; it travels as `depth_mm` and
`intrinsics`, the lens parameters.

**Data structure: <a id="colourframe" class="def">ColourFrame</a>**

A [ColourFrame](#colourframe) (`ColourFrame`) is an input: the image the color camera takes
with a [Depth Image](#depth-image). The two are paired by their identical time stamp.

| Field | Kind | Holds |
|---|---|---|
| `jpeg` | a compressed image, 512 × 512 pixels | as the camera sent it |
| `intrinsics` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px`, pixels | the color camera's focal lengths (651) and principal point; Cropping calls them `lens` |
| `image` | array (512, 512, 3) | `jpeg` decoded, once, for the classifier and Cropping; Cropping calls it `picture` |

**Data structure: <a id="candidate" class="def">Candidate</a>**

A [Candidate](#candidate) (`Candidate`) is one compact shape standing on the floor in one
[Depth Image](#depth-image), made by the Proposer. Cropping reads these fields:

| Field | Kind | Holds |
|---|---|---|
| `x_m`, `y_m` | two scalars, m | the center of its bounding box on the floor: ahead, left |
| `width_m` | scalar, m | its extent across the view |
| `depth_m` | scalar, m | its extent along the view |
| `height_m` | scalar, m | its highest point above the floor |

The other inputs:

| Field | Kind | Holds |
|---|---|---|
| `camera_in_base` | array (4, 4), m and rotation | the camera's fixed pose in the robot's frame: x ahead, y left, z up from the floor |
| `score` | scalar, 0 to 1 | the classifier's score of the [Candidate](#candidate), from Judging Candidates; empty when it was not judged |

The intermediate is `box`, a list of four scalars in pixels: the left, top,
right and bottom of the [Candidate](#candidate) in `image`. It is missing when part of the
[Candidate](#candidate) is too near the lens to project.

**Data structure: <a id="objectcrop" class="def">ObjectCrop</a>**

An [ObjectCrop](#objectcrop) (`ObjectCrop`) is the output, kept with the [Candidate](#candidate)'s
[Sighting](#sighting):

| Field | Kind | Holds |
|---|---|---|
| `jpeg` | a compressed image | the square cut from the [ColourFrame](#colourframe)'s image |
| `width_px`, `height_px` | two scalars, pixels | its size; always equal |
| `sharpness` | scalar | how much fine detail lies inside `box`; higher is sharper |
| `width_m` | scalar, m | the [Candidate](#candidate)'s `width_m` |
| `object_px` | scalar, pixels | the longer side of `box`: how large the [Candidate](#candidate) appears |
| `score` | scalar, 0 to 1 | the [Candidate](#candidate)'s `score`, added when the [Sighting](#sighting) is held; empty when not judged |

A [Sighting](#sighting) with no [ObjectCrop](#objectcrop) still counts as a [Sighting](#sighting), but its score is
not kept. A [Depth Image](#depth-image) whose [ColourFrame](#colourframe) did not arrive gives no
[ObjectCrops](#objectcrop), and with the filter on none of its [Candidates](#candidate) is placed. A real
example, the can in the figure below:

| Name | Value |
|---|---|
| *candidate* | `x_m` 1.11, `y_m` 0.01, `width_m` 0.08, `depth_m` 0.06, `height_m` 0.12 |
| *box* | 219.5, 224.3, 275.1, 309.4: 56 pixels wide, 85 high |
| [ObjectCrop](#objectcrop) | 133 × 133 pixels, `sharpness` 1308, `object_px` 85 |

![A can's measured box, the square around it, and the cut-out](img/naming-objects-crop-disc3.png)

*Left: a color image from `disc3`. Orange: the can's `box`, projected from
its measured size. Green: the square that is cut out. Right: the resulting
[ObjectCrop](#objectcrop), enlarged.*

### The algorithms

**Algorithm 1. CANDIDATE-BOX-PX.** Find where a [Candidate](#candidate) appears in the color image
(`crops.py:80`).

- **Inputs:** *candidate*, *camera_in_base*, *lens*, as above
- **Outputs:** *box*, in pixels, possibly reaching outside the image; or none

1. *corners* ← the 8 corners of the upright box centered on
   (*candidate.x_m*, *candidate.y_m*), *candidate.depth_m* long,
   *candidate.width_m* wide, from the floor to *candidate.height_m*
2. *in_camera* ← *corners* in the camera's frame, by the inverse of
   *camera_in_base*: *x* right, *y* down, *z* along the lens axis
3. **if** any corner has *z* ≤ 0.05 m **then return** none
4. *cols* ← *cx_px* + *fx_px* · *x* / *z*, for each corner
5. *rows* ← *cy_px* + *fy_px* · *y* / *z*, for each corner
6. **return** the smallest *cols*, smallest *rows*, largest *cols* and
   largest *rows*

**Algorithm 2. CROP-SQUARE.** Cut out the square around the box, and measure its
sharpness (`crops.py:104`).

- **Inputs:** *picture*, *box*, as above
- **Inputs:** *width_m*, the [Candidate](#candidate)'s width, m
- **Outputs:** an [ObjectCrop](#objectcrop) without a score, or none

1. **if** *box* reaches outside *picture* **then return** none
2. *side* ← the longer side of *box*
3. *side* ← *side* + 2 · max(24 pixels, 0.15 · *side*), the margin
4. *side* ← *side* held between 96 pixels and the size of *picture*
5. *x0*, *y0* ← the top left corner of a square of *side* centered on
   *box*, moved as little as needed to lie inside *picture*
6. *grey* ← the part of *picture* inside *box*, in shades of gray
7. **return** an [ObjectCrop](#objectcrop) with
   - *jpeg* ← the square of *picture* at *x0*, *y0*
   - *width_px*, *height_px* ← *side*
   - *sharpness* ← the variance of the Laplacian of *grey* [1]
   - *width_m* ← *width_m*
   - *object_px* ← the longer side of *box*

The margin is deliberately small, since a loose [ObjectCrop](#objectcrop) lets the Naming
Model name what is behind the object. Its minimum of 24 pixels allows for the
disagreement between the color and depth images, up to about 20 pixels. For the can,
15% of 85 pixels is only 13, so the minimum applies: 85 + 2 · 24 = 133.

Sharpness is measured inside `box` only. Over the whole square, a detailed
background would make a blurred object score well.

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `PAD_SHARE`, the margin on each side | 0.15 of the longer side | a guess, after 0.40 with a looser box left a can filling a fifth of its Crop |
| `MIN_PAD_PX`, the smallest margin | 24 pixels | just over the 20 pixels by which the two images disagree (checked on `disc1`) |
| `MIN_CROP_PX`, the smallest [ObjectCrop](#objectcrop) | 96 pixels | a guess |
| `MIN_LENS_DEPTH_M`, the nearest corner that is projected | 0.05 m | a guess |

### What it gets wrong on its own

- **Half of all [Candidates](#candidate) get no [ObjectCrop](#objectcrop).** The color image covers 43°
  across and the [Depth Image](#depth-image) 70°, so a [Candidate](#candidate) toward either side is
  measured but not wholly shown. On `disc3`, 2,144 of 4,288 [Candidates](#candidate) had
  none (measured for this explainer, on one frame in five, without the
  filter).
- **A small, distant object fills little of its [ObjectCrop](#objectcrop).** At 2 m, a
  10 cm object is about 33 pixels across, about a third of the 96-pixel
  minimum.
- **The box is only as good as the measurement.** When the Proposer sees one
  edge of a large object, the [ObjectCrop](#objectcrop) is centered on that edge.

## Stage 2: Choosing the Views

### The idea

A [TrackedObject](#trackedobject) gathers many [ObjectCrops](#objectcrop), and one or two are sent. Some
[Sightings](#sighting) are of something else: a strip of floor or a neighbor that
association joined to the [TrackedObject](#trackedobject) by mistake. [ObjectCrops](#objectcrop) whose
measurements are unusual for the [TrackedObject](#trackedobject) are therefore set aside
first. Two rules then choose among the rest.

**By score.** The two [ObjectCrops](#objectcrop) the classifier scores highest, each at 0.5
or more and at least 1 s apart in time; if no second qualifies, the highest
one alone. It is used when naming is on, a classifier is loaded and its
choice of views is not switched off. In a trial outside the package, on
targets the classifier had partly seen in training, 43 targets were named
this way, 35 from two Views, and the names fit the images in nearly all
(results file; judged by eye).

**Without scores**, used when the rule above is off or finds no
[ObjectCrop](#objectcrop). The sharpest [ObjectCrop](#objectcrop) is the natural single choice, but it is
usually a small one: sharpness falls as the object fills more of the image.
On `hard01` and `room2`, 24 of 29 kept [TrackedObjects](#trackedobject) had a larger
[ObjectCrop](#objectcrop) at least half as sharp, and the sharpest one of a roll of tape
showed it 43 pixels across (results file). Sending the largest sharp one
alone named no better. Sending two large sharp ones taken from places apart
did: of seven [TrackedObjects](#trackedobject) that had such a pair, three were named better
and none worse (results file; one judge). The pair is therefore sent when
there is one, and the sharpest [ObjectCrop](#objectcrop) otherwise.

With the filter on, every [ObjectCrop](#objectcrop) scores 0.5 or more, so a [TrackedObject](#trackedobject)
with any usable [ObjectCrop](#objectcrop) is served by the score rule and the other never
sends one (read from the code). The rule without scores matters when the
choice by score is off, or the classifier scores without filtering.

### The data structures

**Data structure: <a id="sighting" class="def">Sighting</a>**

A [Sighting](#sighting) (`Sighting`) is one [Candidate](#candidate) placed on the map, made by the
Placement stage of *Placing Sightings on the Map*. This stage reads:

| Field | Kind | Holds |
|---|---|---|
| `stamp_s` | scalar, s | when its [Depth Image](#depth-image) was taken |
| `height_m` | scalar, m | the [Candidate](#candidate)'s highest point above the floor |
| `robot_xy_m` | pair (x, y), m | where the robot stood on the map |
| `crop` | [ObjectCrop](#objectcrop) | the one made in Stage 1; missing when Cropping gave none |

**Data structure: <a id="trackedobject" class="def">TrackedObject</a>**

A [TrackedObject](#trackedobject) (`TrackedObject`), the input, is a group of [Sightings](#sighting) taken
to be one physical thing. This stage reads:

| Field | Kind | Holds |
|---|---|---|
| `height_m` | scalar, m | the median height of all its [Sightings](#sighting) |
| `sightings` | list of [Sighting](#sighting) | every one of its [Sightings](#sighting) |

The intermediates:

| Field | Kind | Holds |
|---|---|---|
| `pictured` | list of [Sighting](#sighting) | those that have an [ObjectCrop](#objectcrop) |
| `usual_width_m` | scalar, m | the median `width_m` of their [ObjectCrops](#objectcrop) |
| `usable` | list of [Sighting](#sighting) | those whose height and width are usual for the [TrackedObject](#trackedobject) |
| `sharp_from` | scalar | the lowest `sharpness` that counts as sharp |
| `sharp` | list of [Sighting](#sighting) | the usable ones at least that sharp |
| `scored` | list of [Sighting](#sighting) | the usable ones scoring 0.5 or more |
| `first`, `second` | two [Sightings](#sighting) | the two whose [ObjectCrops](#objectcrop) are sent |
| `apart` | list of [Sighting](#sighting) | the sharp ones taken far enough from `first` |

The output is `views`: two [ObjectCrops](#objectcrop), one, or none.

For the can of Stage 1, 298 of its 331 [Sightings](#sighting) on `disc3` have an
[ObjectCrop](#objectcrop), and 280 of those are usable. Its `height_m` is 0.12 m and
`usual_width_m` 0.08 m.

### The algorithms

**Algorithm 3. USABLE-SIGHTINGS.** Set aside the [Sightings](#sighting) whose [ObjectCrop](#objectcrop) does not
show the [TrackedObject](#trackedobject) at its usual size (`naming.py:80`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Outputs:** *usable*, a list of [Sighting](#sighting), possibly empty

1. *pictured* ← the [Sightings](#sighting) of *tracked* that have a *crop*
2. **if** *pictured* is empty **then return** an empty list
3. *usual_width_m* ← the median *crop.width_m* over *pictured*
4. **return** each [Sighting](#sighting) in *pictured* with
   - *height_m* within 30% of *tracked.height_m*, and
   - *crop.width_m* within 30% of *usual_width_m*

The height rule comes from a real failure: in an early trial, the image used
for one can came from a flat [Sighting](#sighting) 5 cm tall that had been grouped with it,
and missed the can.

---

**Algorithm 4. BEST-CROP.** Choose the one [ObjectCrop](#objectcrop) to send without scores
(`naming.py:95`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Outputs:** an [ObjectCrop](#objectcrop), or none

1. **return** the *crop* with the highest *sharpness* among
   USABLE-SIGHTINGS(*tracked*), or none if there is none

![The sharpest cut-out and the chosen one, for one object](img/naming-objects-choice-disc3.png)

*Two [ObjectCrops](#objectcrop) of one [TrackedObject](#trackedobject) on `disc3`, a set of shelves 0.46 m
tall, chosen without scores. Left: the sharpest, set aside because its
measurements are not typical; it shows the foot of a panel and the carpet.
Right: the one chosen. It is blurred, but shows the shelves.*

---

**Algorithm 5. TWO-VIEWS.** Choose two [ObjectCrops](#objectcrop) taken from places apart
(`naming.py:101`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Outputs:** two [ObjectCrops](#objectcrop), or none

1. *usable* ← USABLE-SIGHTINGS(*tracked*)
2. **if** *usable* is empty **then return** none
3. *sharp_from* ← 0.5 · the highest *crop.sharpness* in *usable*
4. *sharp* ← the [Sightings](#sighting) in *usable* with *crop.sharpness* ≥ *sharp_from*
5. *first* ← the [Sighting](#sighting) in *sharp* with the largest *crop.object_px*
6. *apart* ← the [Sightings](#sighting) in *sharp* whose *robot_xy_m* is at least 0.5 m
   from *first.robot_xy_m*
7. **if** *apart* is empty **then return** none
8. *second* ← the [Sighting](#sighting) in *apart* with the largest *crop.object_px*
9. **return** *first.crop*, *second.crop*

---

**Algorithm 6. HIGHEST-SCORING.** Choose by the classifier's score (`naming.py:121`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Outputs:** two [ObjectCrops](#objectcrop), one, or none

1. *scored* ← the [Sightings](#sighting) in USABLE-SIGHTINGS(*tracked*) with a
   *crop.score* ≥ 0.5
2. **if** *scored* is empty **then return** none
3. order *scored* by *crop.score*, highest first
4. *first* ← the first of *scored*
5. **for each** *second* in the rest of *scored*, in order, **do**
   1. **if** *second.stamp_s* and *first.stamp_s* differ by at least 1 s
      **then return** *first.crop*, *second.crop*
6. **return** *first.crop* alone

---

**Algorithm 7. VIEWS-TO-SEND.** Choose what to send for a [TrackedObject](#trackedobject)
(`naming.py:140`).

- **Inputs:** *tracked*, a [TrackedObject](#trackedobject)
- **Inputs:** *by_score*, boolean, whether to choose by score
- **Outputs:** *views*: two [ObjectCrops](#objectcrop), one, or none

1. **if** *by_score* and HIGHEST-SCORING(*tracked*) is not none **then
   return** it, even when it is one [ObjectCrop](#objectcrop)
2. *views* ← TWO-VIEWS(*tracked*)
3. **if** *views* is not none **then return** *views*
4. **return** BEST-CROP(*tracked*) alone, or none if it is none

![The two Views of a roll of tape, as sent](img/naming-objects-pair-room2.png)

*The two Views chosen without scores for a roll of tape on `room2`, as the
image sent to the Naming Model. Left: `first`, 129 pixels. Right: `second`,
96 pixels, taken from elsewhere; it shows a cable, not the tape. The answer
was "tape"; the sharpest [ObjectCrop](#objectcrop) alone gave "cable".*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `SIZE_SLACK`, the allowed difference from the usual height and width | 30% | a guess; it excludes the flat [Sighting](#sighting) above, which is under half the can's height |
| `ACCEPT_SCORE`, the lowest score that qualifies | 0.5 | the cutoff of the classifier's trials; not varied |
| `VIEW_APART_S`, the time between two Views chosen by score | 1 s | a guess; the same trials, not varied |
| `SHARP_SHARE`, the share of the highest sharpness that counts as sharp | 0.5 | a guess; the value of the trial on `hard01` and `room2`, not varied |
| `VIEW_APART_M`, how far apart the robot stood for two Views without scores | 0.5 m | a guess; the same trial, not varied |

### What it gets wrong on its own

- **A [TrackedObject](#trackedobject) may have no usable [ObjectCrop](#objectcrop).** On `disc3`, 2 of 16
  promoted ones had none, although both had [ObjectCrops](#objectcrop): 6 and 2 of them
  (measured for this explainer).
- **The score says "an object", not "a good view".** The classifier judges
  its own image of the [Candidate](#candidate), not the [ObjectCrop](#objectcrop) that is sent, and
  sharpness and size play no part in the score rule (read from the code).
- **1 s apart is not directions apart.** A robot that stands or drives
  slowly gives two nearly identical Views (inferred). One high score alone
  is sent even when another, sharper pair exists among lower scores (read
  from the code).
- **Without scores there may be no pair.** Of ten kept [TrackedObjects](#trackedobject) on
  `hard01` and `room2`, three had no second sharp [ObjectCrop](#objectcrop) from 0.5 m away
  even at the end of the recording (results file).
- **The second View can show something else.** In the trial of the score
  rule, some pairs showed two different things, because the [TrackedObject](#trackedobject)
  had mixed them (results file). Without scores the second is the largest of
  what is left, however small: the tape's shows a cable.
- **Places apart are not directions apart.** The robot can move 0.5 m
  straight toward an object and see the same side (read from the code).
- **Typical is not the same as correct.** If most [Sightings](#sighting) show only part of
  an object, an [ObjectCrop](#objectcrop) of the whole is the one set aside (inferred).
- **Sharpness favors pattern.** A plain surface has little detail even in
  perfect focus, so a printed side scores above a blank one (inferred).

## Stage 3: Asking for the Name

### The idea

Each promoted [TrackedObject](#trackedobject) is asked about once, or twice: one named from a
single View is asked about again when two Views are chosen for it, and the
second name replaces the first. A request takes a noticeable time and may
fail, so requests run one at a time in the background while discovery
continues, and answers are collected once a second. What happens after a
failure depends on its kind: an unreachable *Model Server* (the program on the
robot that passes Views to the Naming Model) says nothing about the Views, but
an error answer counts against those that were sent.

Two Views go to the Naming Model as one image, side by side, with a prompt
that says both show the same object. The Naming Model then has to name what
the two halves share.

The Naming Model, Qwen3.5 2B, is a small vision-language model that runs on a
hosted service, so Views leave the robot over the internet. Only [ObjectCrops](#objectcrop)
are sent, never the whole image. It replaced Qwen3-VL 2B, which named the
same cut-outs from two rooms less well: of 27 from `hard01`, five wrong names
became right and none became wrong.

### The data structures

**Data structure: <a id="objectcatalogue" class="def">ObjectCatalogue</a>**

The [ObjectCatalogue](#objectcatalogue) (`ObjectCatalogue`) is the input, made by Association and
Promotion:

| Field | Kind | Holds |
|---|---|---|
| `objects` | list of [TrackedObject](#trackedobject) | every one so far |

From each, this stage uses `object_id`, its number, and its status, which is
"promoted" only if it is promoted and not ruled out as a wall or unknown
space, and not dropped.

**Data structure: <a id="objectnamer" class="def">ObjectNamer</a>**

The [ObjectNamer](#objectnamer) (`ObjectNamer`) holds what is kept between rounds:

| Field | Kind | Holds |
|---|---|---|
| `by_score` | boolean | whether Views are chosen by score |
| `names` | map from `object_id` to a [Naming](#naming) | the answers so far; one is replaced only by a name from two Views |
| `view_counts` | map from `object_id` to a count | how many Views the name came from: 1 or 2 |
| `pending` | map from `object_id` to `views` and their request | what has been asked and not yet collected |
| `refused` | map from `object_id` to `views` | the last Views answered with an error |

**Data structure: <a id="modelclient" class="def">ModelClient</a>**

The [ModelClient](#modelclient) (`ModelClient`) is the robot's end of the connection to the
Model Server:

| Field | Kind | Holds |
|---|---|---|
| `absent_until_s` | scalar, s | until when the Model Server counts as absent; empty if it has not failed to answer since its last good answer |

**Data structure: <a id="naming" class="def">Naming</a>**

A [Naming](#naming) (`Naming`) is the output:

| Field | Kind | Holds |
|---|---|---|
| `name` | text | a short common noun |
| `description` | text | one sentence |
| `is_one_object` | boolean | whether the image shows a single object; always empty, since the question is not asked |
| `raw_text` | text | the answer as the Naming Model wrote it |

A real example, from the live run `room2`: `name` "white box", `description`
"A simple white rectangular box with a visible lid or top surface."

**Data structure: <a id="namingresult" class="def">NamingResult</a>**

A [NamingResult](#namingresult) (`NamingResult`) is what came of one request, for the log and
the run record:

| Field | Kind | Holds |
|---|---|---|
| `object_id` | scalar | the [TrackedObject](#trackedobject) asked about |
| `naming` | [Naming](#naming) | the answer; empty after a failure |
| `error` | an error | the failure; empty after an answer |
| `views` | list of [ObjectCrop](#objectcrop) | the one or two that were sent |

### The algorithms

**Algorithm 8. UPDATE.** Collect finished answers and ask for missing names, once a
second (`naming.py:165`).

- **Inputs:** *objects*, the [ObjectCatalogue](#objectcatalogue)'s [TrackedObjects](#trackedobject)
- **Outputs:** *results*, a list of [NamingResult](#namingresult) since the last round

1. *results* ← COLLECT()
2. **if** the Model Server counts as absent **then return** *results*
3. **for each** *tracked* in *objects* **do**
   1. skip it **if** its *object_id* is in *pending*
   2. skip it **unless** its status is "promoted"
   3. *views* ← VIEWS-TO-SEND(*tracked*, *by_score*)
   4. skip it **if** *views* is none, or is the entry of *refused* for it
   5. skip it **unless** *views* has more [ObjectCrops](#objectcrop) than its entry of
      *view_counts*, taken as 0 when it has no name
   6. queue a request to name *views*, and add both to *pending*
4. **return** *results*

---

**Algorithm 9. COLLECT.** Take in the finished requests (`naming.py:190`).

- **Inputs:** *pending*, as above
- **Outputs:** *results*, one [NamingResult](#namingresult) per finished request

1. **for each** finished request in *pending* **do**
   1. remove it from *pending*
   2. **if** it gave a [Naming](#naming) **then** store it in *names*, and the number
      of Views it was asked with in *view_counts*
   3. **if** the Model Server answered with an error **then** store its
      *views* in *refused*
   4. append a [NamingResult](#namingresult) to *results*

If the Model Server did not answer, nothing is stored, and the [TrackedObject](#trackedobject) is
asked about again once the server no longer counts as absent. After an error
answer, the [TrackedObject](#trackedobject) is asked about again only when VIEWS-TO-SEND
chooses differently. One named from two Views is never asked about again, so
each costs at most two answered requests.

---

**Algorithm 10. CALL.** Send one request to the Model Server (`client.py:126`).

- **Inputs:** the request
- **Outputs:** the answer, or an error: "did not answer" or an error answer

1. **if** the time is before *absent_until_s* **then** fail at once as "did
   not answer", sending nothing
2. send the request and wait at most 2 s
3. **if** no readable answer came **then** *absent_until_s* ← now + 30 s, and
   fail as "did not answer"
4. **if** the answer is an error **then** fail with that error
5. *absent_until_s* ← empty, and **return** the answer

An absent server therefore costs one 2 s wait every 30 s, not one per
[TrackedObject](#trackedobject).

---

**Algorithm 11. NAME.** Ask the Naming Model about one or two Views, on the Model
Server (`roboflow_models.py:151`).

- **Inputs:** *jpeg*, the image of the first View
- **Inputs:** *second_jpeg*, the image of the second, or none
- **Outputs:** a [Naming](#naming), or an error

1. **if** *second_jpeg* is none **then** *raw_text* ← the Naming Model's
   answer to *jpeg* and this prompt: "Name the main object in this
   picture. Reply with JSON only: {"name": a short common noun,
   "description": one sentence}."
2. **otherwise** *raw_text* ← its answer to
   SIDE-BY-SIDE(*jpeg*, *second_jpeg*) and this prompt: "The two pictures
   side by side show the same object from two directions. Name that
   object. Reply with JSON only: {"name": a short common noun,
   "description": one sentence}."
3. *fields* ← the JSON object in *raw_text*, ignoring any text around it
4. **if** the hosted service gave no answer, or there is no such object, or it
   lacks *name* or *description*, **then** fail with an error
5. **return** a [Naming](#naming) with *name*, *description* and *raw_text*

---

**Algorithm 12. SIDE-BY-SIDE.** Put two images in one (`roboflow_models.py:89`).

- **Inputs:** *left*, *right*, two images
- **Outputs:** one image, 656 × 320 pixels

1. scale *left* and *right* to 320 × 320 pixels each
2. **return** a white image with *left* at its left edge and *right* at
   its right edge, 16 pixels of white between them

Both prompts omit two facts on purpose. Both choices were made with Qwen3-VL
2B and not repeated with the present model. The [TrackedObject](#trackedobject)'s measured size
changed the answers little and sometimes brought a paragraph instead of a
name. Mentioning a robot led that model to call a man carrying a dog "robot".

A model left unused can be slow to answer its first request, longer than the
2 s wait. The Model Server therefore sends the Naming Model a blank image
when it starts, before accepting requests.

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `timeout_s`, the longest wait for an answer | 2 s | a guess; names for 23 `room2` cut-outs took 0.38 s at the median, and the first 2.9 s, the model having been left unused (inferred) |
| `retry_after_s`, how long the Model Server counts as absent | 30 s | a guess |
| `NAMING_PERIOD_S`, the time between rounds | 1 s | a guess |
| `PAIR_SIDE_PX`, the side of each View in the joined image | 320 pixels | a guess; the size of the trial, not varied |
| `PAIR_GAP_PX`, the white strip between them | 16 pixels | a guess |

### What it gets wrong on its own

![Twelve cut-outs from room2 with the names they were given](img/naming-objects-names-room2.png)

*Twelve of the 23 [ObjectCrops](#objectcrop) sent during the live run `room2`, without the
filter or scores, each sent alone, with the name the Naming Model gave it.
Top row: a roll of tape, a white box, a nesting doll, a figurine, a chair, a
table leg. Bottom row: bare carpet, the edge of a rug, a table leg with a
globe behind it, a post beside closet doors, and two of one black object in
front of storage bins.*

- **It always names something.** Bare carpet became "carpet" and the edge of
  a rug "rug". A name is no evidence that a [TrackedObject](#trackedobject) is real, although a
  name such as "carpet" could count against one; nothing uses it so. Allowing
  the answer "nothing" was tried with Qwen3-VL 2B: it worked on empty
  cut-outs, but also gave "nothing" for two real boxes.
- **It names what stands behind the object.** The table leg with a globe
  behind it became "globe", and the post beside closet doors "closet". The
  margin is small, but a thin object leaves most of a square [ObjectCrop](#objectcrop) to
  its background.
- **It names an unfamiliar object as a familiar one of similar shape.** On
  `hard01` a tape dispenser became "charging dock" and a heater "air
  purifier"; on `room2` the figurine became "statue".
- **Two images of one physical object can get different names.** The black
  object became "plastic bin" in one and "bed" in another.
- **A name changes at most once.** A [TrackedObject](#trackedobject) is asked about soon after
  it has a usable [ObjectCrop](#objectcrop), when it may have few to choose from. On
  `name01`, without scores, one can was named 0.8 s after promotion, which
  came at 9 [Sightings](#sighting). The one later request is made as soon as two Views are
  chosen; better [ObjectCrops](#objectcrop) that arrive after it are never sent.
- **A consumer can see a name change.** The first name is published, and
  the name from two Views replaces it (read from the code).
- **Neither rule has been measured in a live run.** The pairs without scores
  were chosen with the whole recording in hand, seven of them, with one
  judge. Names from Views chosen by score have not been measured with the
  package.
- **A request may go to a [TrackedObject](#trackedobject) that is not kept.** Its status is
  "promoted" at the time of asking, but the map can rule it out later, as the
  lidar's grid grows, and *Checking Objects against the Map and
  the Camera* drops one that later [Depth Images](#depth-image) see past. On `room2`, without
  the filter, 6 of 23 requests went to such ones. Asking later does not avoid
  this: on the logs of three live runs, a wait short enough to name every
  kept [TrackedObject](#trackedobject) saved a third of these requests at best.
- **Names are not a fixed vocabulary.** On `hard01` one can was "can" and
  another "Diet Coke can", and three boxes were "box", "wooden box" and
  "wooden crate". A consumer cannot rely on matching an exact word.

## References

[1] J. L. Pech-Pacheco, G. Cristóbal, J. Chamorro-Martínez and J.
Fernández-Valdivia, "Diatom autofocusing in brightfield microscopy: a
comparative study," *Proc. 15th International Conference on Pattern
Recognition*, vol. 3, 314–317, 2000.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| Cropping | `dome_semantic/discovery/crops.py` | [ColourFrame](#colourframe), [ObjectCrop](#objectcrop), `candidate_box_px`, `crop_square`, `crop_candidates` |
| Cropping, the inputs | `dome_semantic/discovery/proposer.py`, `dome_semantic/discovery/object_filter.py` | [Candidate](#candidate), `ObjectFilter`, `ACCEPT_SCORE` |
| Cropping, pairing the two images | `dome_semantic/discovery_node.py` | `colour_frame` |
| Cropping, filtering and keeping each [ObjectCrop](#objectcrop) with its [Sighting](#sighting) | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `add_frame`, `judge_candidates` |
| Choosing the Views | `dome_semantic/discovery/naming.py` | `SHARP_SHARE`, `VIEW_APART_M`, `VIEW_APART_S`, `usable_sightings`, `best_crop`, `two_views`, `highest_scoring`, `views_to_send` |
| Choosing the Views | `dome_semantic/discovery/objects.py` | [TrackedObject](#trackedobject), [Sighting](#sighting), [ObjectCatalogue](#objectcatalogue), `agrees` |
| Choosing the Views, switching on the choice by score | `dome_semantic/discovery_node.py` | `start_judging` |
| Asking for the Name | `dome_semantic/discovery/naming.py` | [ObjectNamer](#objectnamer), [NamingResult](#namingresult) |
| Asking for the Name, status | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `status_of` |
| Asking for the Name, each round | `dome_semantic/discovery_node.py` | `update_names` |
| Asking for the Name, requests | `dome_semantic/model_service/client.py`, `dome_semantic/model_service/wire.py` | [ModelClient](#modelclient), [Naming](#naming) |
| Asking for the Name, Model Server | `dome_semantic/model_service/server.py`, `dome_semantic/model_service/roboflow_models.py`, `dome_semantic/model_service/model_common.py` | `name_reply`, `RoboflowModels`, `side_by_side`, `json_answer` |

Checked against commit `4ab224a`.
