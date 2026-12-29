---
system: "Candidates with the Color Picture taken alongside their Depth Image, and the Catalog's promoted Objects, go in; a name and a one-sentence description for each Object come out"
version: 7
last_update: 2026-12-25
---

# Naming Objects

*Version 7. Last updated 2026-12-25.*

## Abstract

Label-free discovery finds what stands on the floor by shape alone. Its
result, the *Catalog*, is a list of *Objects*, each with a position and a
size but no indication of what it is. Naming Objects adds a common noun and
a one-sentence description to each. A vision-language model can name almost
anything it is shown, but the result depends on the picture: sent a whole
camera picture, or one cut in the wrong place, it names something else.

**Approach.** Each *Candidate*, one thing proposed from one *Depth Image*,
is cut out of the *Color Picture* taken at the same moment. The cut-out is a
*Crop*. Once an Object is promoted (seen often enough, from enough
directions), Crops are chosen among its *Sightings* (its Candidates placed
on the map): two *Views*, large sharp Crops taken from places apart, or
failing that the single sharpest Crop. They are sent to the *Naming
Model*, Qwen3.5 2B, the two Views as one picture. An Object named from one
Crop is asked about once more when it has two Views.

**Inputs and outputs.** Candidates come from the Proposer, the stage of
*Proposing Candidates from a Depth Image* that finds compact shapes rising
from the floor by geometry alone; Color Pictures come from the camera; and
Objects come from the Catalog, built by *From Sightings to a Catalog*. The
output is one *Naming* per Object, published with the Object, intended for
the mission layer, and shown on the operator's map.

This Mechanism is one of five in the label-free discovery chain. *The
Label-Free Discovery Chain*, the overview, shows how they connect.

## The stages

```mermaid
flowchart LR
    C[Candidates] --> K[Cropping]
    P[Color Picture] --> K
    K -->|Crops, kept with their Sightings| S[Choosing the Views]
    O[(Catalog)] -->|promoted Objects| S
    S -->|one or two Crops per Object| A[Asking for the Name]
    A -->|Naming| R[name and description of the Object]
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Cropping | the Candidates of one Depth Image; the Color Picture; its lens; the camera's pose on the robot | one Crop per Candidate, or none | both pictures were taken at the same moment, from the same point |
| Choosing the Views | one Object with its Sightings | the Crops to send: two, one, or none | most Sightings of the Object show the same physical thing; Crops taken from places apart show it from different directions |
| Asking for the Name | promoted Objects and their chosen Crops | one Naming per Object | each Crop shows one main object, the same one in both |

## Stage 1: Cropping

### The idea

A Candidate has a measured position, width, depth and height relative to the
robot. These define an upright box standing on the floor. Projecting the box
into the Color Picture shows where the Candidate appears there, and a square
around that area, with a margin, is the Crop.

The Candidate's position in its own Depth Image is used, never the Object's
position on the map. In an early trial that placed Crops from the map, half
of them missed the physical object (results file).

### The data structures

**Data structure: Depth Image**

A Depth Image is one image from the depth camera: a distance at every
pixel, `depth_mm`, with the lens parameters `intrinsics` (`Intrinsics`).
The code has no class for it; the two values travel together.

**Data structure: Color Picture**

A Color Picture (`ColourFrame`) is the input: the picture the color camera
takes at the same moment as a Depth Image.

| Field | Kind | Holds |
|---|---|---|
| `jpeg` | a compressed picture, 512 × 512 pixels | the picture; Cropping decodes it into `picture` |
| `intrinsics` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px`, pixels | its focal lengths (651) and principal point; Cropping calls it `lens` |

**Data structure: Candidate**

A Candidate (`Candidate`) is one compact shape standing on the floor in
one Depth Image, made by the Proposer. Cropping reads these fields:

| Field | Kind | Holds |
|---|---|---|
| `x_m`, `y_m` | two scalars, m | the center of its bounding box on the floor: ahead, left |
| `width_m` | scalar, m | its extent across the view |
| `depth_m` | scalar, m | its extent along the view |
| `height_m` | scalar, m | its highest point above the floor |

The inputs:

| Field | Kind | Holds |
|---|---|---|
| `candidate` | a Candidate | from the Proposer |
| `picture` | array (512, 512, 3) | the Color Picture's `jpeg`, decoded |
| `lens` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px`, pixels | the Color Picture's `intrinsics` |
| `camera_in_base` | array (4, 4), m and rotation | the camera's fixed pose in the robot's frame: x ahead, y left, z up from the floor |

The intermediate is `box`, a list of four scalars in pixels: the left, top,
right and bottom of the Candidate in the Color Picture. It is missing when
part of the Candidate is too near the lens to project.

**Data structure: Crop**

A Crop (`ObjectCrop`) is the output, kept with the Candidate's Sighting:

| Field | Kind | Holds |
|---|---|---|
| `jpeg` | a compressed picture | the square cut from the Color Picture |
| `width_px`, `height_px` | two scalars, pixels | its size; always equal |
| `sharpness` | scalar | how much fine detail lies inside `box`; higher is sharper |
| `width_m` | scalar, m | the Candidate's `width_m` |
| `object_px` | scalar, pixels | the longer side of `box`: how large the Candidate appears |

A Sighting with no Crop still counts as a Sighting. If the Color Picture did
not arrive, none of that Depth Image's Candidates has a Crop. A real example, the can
in the figure below:

| Name | Value |
|---|---|
| *candidate* | `x_m` 1.11, `y_m` 0.01, `width_m` 0.08, `depth_m` 0.06, `height_m` 0.12 |
| *box* | 219.5, 224.3, 275.1, 309.4: 56 pixels wide, 85 high |
| Crop | 133 × 133 pixels, `sharpness` 1308, `object_px` 85 |

![A can's measured box, the square around it, and the Crop](img/naming-objects-crop-disc3.png)

*Left: a Color Picture from `disc3`. Orange: the can's `box`, projected from
its measured size. Green: the square that is cut out. Right: the resulting
Crop, enlarged.*

### The algorithms

**Algorithm 1. CANDIDATE-BOX-PX.** Find where a Candidate appears in the Color Picture
(`crops.py:68`).

- **In:** *candidate*, *camera_in_base*, *lens*, as above
- **Out:** *box*, in pixels, possibly reaching outside the picture; or none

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
sharpness (`crops.py:92`).

- **In:** *picture*, *box*, as above
- **In:** *width_m*, the Candidate's width, m
- **Out:** a Crop, or none

1. **if** *box* reaches outside *picture* **then return** none
2. *side* ← the longer side of *box*
3. *side* ← *side* + 2 · max(24 pixels, 0.15 · *side*), the margin
4. *side* ← *side* held between 96 pixels and the size of *picture*
5. *x0*, *y0* ← the top left corner of a square of *side* centered on
   *box*, moved as little as needed to lie inside *picture*
6. *grey* ← the part of *picture* inside *box*, in shades of gray
7. **return** a Crop with
   - *jpeg* ← the square of *picture* at *x0*, *y0*
   - *width_px*, *height_px* ← *side*
   - *sharpness* ← the variance of the Laplacian of *grey* [1]
   - *width_m* ← *width_m*
   - *object_px* ← the longer side of *box*

The margin is deliberately small, since a loose Crop lets the Naming Model
name what is behind the object. Its minimum of 24 pixels allows for the
disagreement between the two pictures, up to about 20 pixels. For the can,
15% of 85 pixels is only 13, so the minimum applies: 85 + 2 · 24 = 133.

Sharpness is measured inside `box` only. Over the whole square, a detailed
background would make a blurred object score well.

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `PAD_SHARE`, the margin on each side | 0.15 of the longer side | a guess, after 0.40 with a looser box left a can filling a fifth of its Crop |
| `MIN_PAD_PX`, the smallest margin | 24 pixels | just over the 20 pixels by which the pictures disagree (checked on `disc1`) |
| `MIN_CROP_PX`, the smallest Crop | 96 pixels | a guess |
| `MIN_LENS_DEPTH_M`, the nearest corner that is projected | 0.05 m | a guess |

### What it gets wrong on its own

- **Half of all Candidates get no Crop.** The Color Picture covers 43° across
  and the Depth Image 70°, so a Candidate toward either side is measured but
  not wholly pictured. On `disc3`, 2,144 of 4,288 Candidates had none
  (measured for this explainer, on one frame in five).
- **A small, distant object fills little of its Crop.** At 2 m, a 10 cm
  object is about 33 pixels across, about a third of the 96-pixel minimum.
- **The box is only as good as the measurement.** When the Proposer sees one
  edge of a large object, the Crop is centered on that edge.

## Stage 2: Choosing the Views

### The idea

An Object gathers many Crops, and one or two are sent. Some Sightings are
of something else: a strip of floor or a neighbor that association joined
to the Object by mistake. Crops whose measurements are unusual for the
Object are therefore set aside first.

Of the rest, the sharpest is the natural single choice, but it is usually
a small one: sharpness falls as the object fills more of the picture. On
`hard01` and `room2`, 24 of 29 kept Objects had a larger Crop at least
half as sharp, and the sharpest Crop of a roll of tape showed it 43 pixels
across (results file). Sending the largest sharp Crop alone named no
better. Sending two large sharp Crops taken from places apart did: of
seven Objects that had such a pair, three were named better and none
worse (results file; one judge). The pair is therefore sent when the
Object has one, and the sharpest Crop otherwise.

### The data structures

**Data structure: Sighting**

A Sighting (`Sighting`) is one Candidate placed on the map, made by the
Placement stage of *Placing Sightings on the Map*. This stage reads these
fields:

| Field | Kind | Holds |
|---|---|---|
| `height_m` | scalar, m | the Candidate's highest point above the floor |
| `robot_xy_m` | pair (x, y), m | where the robot stood on the map |
| `crop` | a Crop | the Crop made in Stage 1; missing when Cropping gave none |

**Data structure: Object**

The input is an Object (`TrackedObject`), of which this stage uses:

| Field | Kind | Holds |
|---|---|---|
| `height_m` | scalar, m | the median height of all its Sightings |
| `sightings` | list of Sighting | every Sighting of the Object |

The intermediates:

| Field | Kind | Holds |
|---|---|---|
| `pictured` | list of Sightings | the Sightings that have a Crop |
| `usual_width_m` | scalar, m | the median `width_m` of their Crops |
| `usable` | list of Sightings | those whose height and width are usual for the Object |
| `sharp_from` | scalar | the lowest `sharpness` that counts as sharp |
| `sharp` | list of Sightings | the usable Sightings whose Crop is at least that sharp |
| `first`, `second` | two Sightings | the two whose Crops are sent |
| `apart` | list of Sightings | the sharp Sightings taken far enough from `first` |

The output is `views`: two Crops, one Crop, or none.

For the can of Stage 1, 298 of its 331 Sightings on `disc3` have a Crop, and
280 of those are usable. Its `height_m` is 0.12 m and `usual_width_m` 0.08 m.

### The algorithms

**Algorithm 3. USABLE-SIGHTINGS.** Set aside the Sightings whose Crop does not show the
Object at its usual size (`naming.py:70`).

- **In:** *tracked*, an Object
- **Out:** *usable*, a list of Sightings, possibly empty

1. *pictured* ← the Sightings of *tracked* that have a *crop*
2. **if** *pictured* is empty **then return** an empty list
3. *usual_width_m* ← the median *crop.width_m* over *pictured*
4. **return** each Sighting in *pictured* with
   - *height_m* within 30% of *tracked.height_m*, and
   - *crop.width_m* within 30% of *usual_width_m*

The height rule comes from a real failure: in an early trial, the Crop used
for one can came from a flat Sighting 5 cm tall that had been grouped with it,
and missed the can.

**Algorithm 4. BEST-CROP.** Choose the one Crop to send for an Object (`naming.py:85`).

- **In:** *tracked*, an Object
- **Out:** a Crop, or none

1. **return** the *crop* with the highest *sharpness* among
   USABLE-SIGHTINGS(*tracked*), or none if there is none

![The sharpest Crop and the chosen one, for one Object](img/naming-objects-choice-disc3.png)

*Two Crops of one Object on `disc3`, a set of shelves 0.46 m tall. Left: the
sharpest, set aside because its measurements are not typical of the Object;
it shows the foot of a panel and the carpet. Right: the one chosen. It is
blurred, but shows the shelves.*

**Algorithm 5. TWO-VIEWS.** Choose two Crops of an Object taken from places apart
(`naming.py:91`).

- **In:** *tracked*, an Object
- **Out:** two Crops, or none

1. *usable* ← USABLE-SIGHTINGS(*tracked*)
2. **if** *usable* is empty **then return** none
3. *sharp_from* ← 0.5 · the highest *crop.sharpness* in *usable*
4. *sharp* ← the Sightings in *usable* with *crop.sharpness* ≥ *sharp_from*
5. *first* ← the Sighting in *sharp* with the largest *crop.object_px*
6. *apart* ← the Sightings in *sharp* whose *robot_xy_m* is at least 0.5 m
   from *first.robot_xy_m*
7. **if** *apart* is empty **then return** none
8. *second* ← the Sighting in *apart* with the largest *crop.object_px*
9. **return** *first.crop*, *second.crop*

**Algorithm 6. VIEWS-TO-SEND.** Choose what to send for an Object (`naming.py:111`).

- **In:** *tracked*, an Object
- **Out:** *views*: two Crops, one Crop, or none

1. *views* ← TWO-VIEWS(*tracked*)
2. **if** *views* is not none **then return** *views*
3. **return** BEST-CROP(*tracked*) alone, or none if it is none

![The two Views of a roll of tape, as sent](img/naming-objects-pair-room2.png)

*The two Views chosen for a roll of tape on `room2`, as the picture sent to
the Naming Model. Left: `first`, a Crop of 129 pixels. Right: `second`, a
Crop of 96 pixels taken from elsewhere; it shows a cable, not the tape. The answer was "tape"; the sharpest Crop alone gave
"cable".*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `SIZE_SLACK`, the allowed difference from the usual height and width | 30% | a guess; it excludes the flat Sighting above, which is under half the can's height |
| `SHARP_SHARE`, the share of the highest sharpness that counts as sharp | 0.5 | a guess; the value of the trial on `hard01` and `room2`, not varied |
| `VIEW_APART_M`, how far apart the robot stood for two Views | 0.5 m | a guess; the same trial, not varied |

### What it gets wrong on its own

- **An Object may have no usable Crop.** On `disc3`, 2 of 16 promoted
  Objects had none, although both had pictures: 6 and 2 of them (measured for
  this explainer).
- **An Object may have no pair.** Of ten kept Objects on `hard01` and
  `room2`, three had no second sharp Crop from 0.5 m away even at the end
  of the recording (results file). Those are named from one Crop.
- **The second View can show something else.** It is the largest of what
  is left, however small: the tape's second View shows a cable.
- **Places apart are not directions apart.** The robot can move 0.5 m
  straight toward an object and see the same side (read from the code).
- **Typical is not the same as correct.** If most Sightings of an Object show
  only part of it, a Crop of the whole is the one set aside (inferred).
- **Sharpness favors pattern.** A plain surface has little detail even in
  perfect focus, so a printed side scores above a blank one (inferred).

## Stage 3: Asking for the Name

### The idea

Each promoted Object is asked about once, or twice: an Object named from
one Crop is asked about again when it has two Views, and the second name
replaces the first. A request takes a noticeable time
and may fail, so requests run one at a time in the background while discovery
continues, and answers are collected once a second. What happens after a
failure depends on its kind: an unreachable *Model Server* (the program that
passes Crops to the Naming Model) says nothing about the Crops, but an error
answer counts against the Crops that were sent.

Two Views go to the Naming Model as one picture, side by side, with a
prompt that says both show the same object. The Naming Model then has to
name what the two halves share.

The Naming Model, Qwen3.5 2B, is a small vision-language model that runs on
a hosted service, so Crops leave the robot over the internet. Only Crops
are sent, never the picture around them. It replaced Qwen3-VL 2B, which named
the same Crops from two rooms less well: of 27 Crops from `hard01`, five
wrong names became right and none became wrong.

### The data structures

**Data structure: Catalog**

The Catalog (`ObjectCatalogue`) is the input, made by Association and
Promotion:

| Field | Kind | Holds |
|---|---|---|
| `objects` | list of Object | every Object so far |

From each Object, this stage uses `object_id`, its number, and its status. The status is "promoted" only if the
Object is not ruled out as a wall or unknown space, and not dropped.

**Data structure: Depth Frame**

A Depth Frame (`DepthView`) is one Depth Image with the camera's pose on
the map, made by the Placement stage; *Checking Objects against the Map
and the Camera* uses it to drop Objects the camera sees past, even after
they are named. This stage does not read it.

The state kept between rounds:

| Field | Kind | Holds |
|---|---|---|
| `names` | map from `object_id` to a Naming | the answers so far; one is replaced only by a name from two Views |
| `view_counts` | map from `object_id` to a count | how many Crops the Object's name came from: 1 or 2 |
| `pending` | map from `object_id` to `views` and their request | what has been asked and not yet collected |
| `refused` | map from `object_id` to `views` | the last Crops answered with an error |
| `absent_until_s` | scalar, s | until when the Model Server counts as absent; empty if it has not failed to answer since its last good answer |

**Data structure: Naming**

A Naming (`Naming`) is the output:

| Field | Kind | Holds |
|---|---|---|
| `name` | text | a short common noun |
| `description` | text | one sentence |
| `is_one_object` | boolean | whether the picture shows a single object; always empty, since the question is not asked |
| `raw_text` | text | the answer as the Naming Model wrote it |

A real example, from a Crop of the live run `room2`: `name` "white box",
`description` "A simple white rectangular box with a visible lid or top
surface."

### The algorithms

**Algorithm 7. UPDATE.** Collect finished answers and ask for missing names, once a
second (`naming.py:131`).

- **In:** *objects*, the Catalog's Objects
- **Out:** *results*, the Namings and errors since the last round

1. *results* ← COLLECT()
2. **if** the Model Server counts as absent **then return** *results*
3. **for each** *tracked* in *objects* **do**
   1. skip it **if** its *object_id* is in *pending*
   2. skip it **unless** its status is "promoted"
   3. *views* ← VIEWS-TO-SEND(*tracked*)
   4. skip it **if** *views* is none, or is the entry of *refused* for it
   5. skip it **unless** *views* has more Crops than its entry of
      *view_counts*, taken as 0 when it has no name
   6. queue a request to name *views*, and add both to *pending*
4. **return** *results*

**Algorithm 8. COLLECT.** Take in the finished requests (`naming.py:156`).

- **In:** *pending*, as above
- **Out:** *results*, one Naming or error per finished request

1. **for each** finished request in *pending* **do**
   1. remove it from *pending*
   2. **if** it gave a Naming **then** store it in *names*, and the number
      of Crops it was asked with in *view_counts*
   3. **if** the Model Server answered with an error **then** store its
      *views* in *refused*
   4. append the Naming or the error to *results*

If the Model Server did not answer, nothing is stored, and the Object is
asked about again once the server no longer counts as absent. After an error
answer, the Object is asked about again only when VIEWS-TO-SEND chooses
differently. An Object named from two Views is never asked about again, so
an Object costs at most two answered requests.

**Algorithm 9. CALL.** Send one request to the Model Server (`client.py:122`).

- **In:** the request
- **Out:** the answer, or an error of one of the two kinds

1. **if** the time is before *absent_until_s* **then** fail at once as "did
   not answer", sending nothing
2. send the request and wait at most 2 s
3. **if** no readable answer came **then** *absent_until_s* ← now + 30 s, and
   fail as "did not answer"
4. **if** the answer is an error **then** fail with that error
5. *absent_until_s* ← empty, and **return** the answer

An absent server therefore costs one 2 s wait every 30 s, not one per Object.

**Algorithm 10. NAME.** Ask the Naming Model about one Crop or two Views, on the Model
Server (`roboflow_models.py:149`).

- **In:** *jpeg*, the picture of the first Crop
- **In:** *second_jpeg*, the picture of the second, or none
- **Out:** a Naming, or an error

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
5. **return** a Naming with *name*, *description* and *raw_text*

**Algorithm 11. SIDE-BY-SIDE.** Put two pictures in one (`roboflow_models.py:87`).

- **In:** *left*, *right*, two pictures
- **Out:** one picture, 656 × 320 pixels

1. scale *left* and *right* to 320 × 320 pixels each
2. **return** a white picture with *left* at its left edge and *right* at
   its right edge, 16 pixels of white between them

Both prompts omit two facts on purpose. Both choices were made with Qwen3-VL
2B and not repeated with the present model. The Object's measured size
changed the answers little and sometimes brought a paragraph instead of a
name. Mentioning a robot led that model to call a man carrying a dog "robot".

A model left unused can be slow to answer its first request, longer than the
2 s wait. The Model Server therefore sends the Naming Model a blank picture
when it starts, before accepting requests.

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `timeout_s`, the longest wait for an answer | 2 s | a guess; names for 23 `room2` Crops took 0.38 s at the median, and the first 2.9 s, the model having been left unused (inferred) |
| `retry_after_s`, how long the Model Server counts as absent | 30 s | a guess |
| `NAMING_PERIOD_S`, the time between rounds | 1 s | a guess |
| `PAIR_SIDE_PX`, the side of each View in the joined picture | 320 pixels | a guess; the size of the trial, not varied |
| `PAIR_GAP_PX`, the white strip between them | 16 pixels | a guess |

### What it gets wrong on its own

![Twelve Crops from room2 with the names they were given](img/naming-objects-names-room2.png)

*Twelve of the 23 Crops sent during the live run `room2`, each with the name
the Naming Model gave it, each from one Crop. Top row: a roll of tape, a
white box, a nesting
doll, a figurine, a chair, a table leg. Bottom row: bare carpet, the edge of
a rug, a table leg with a globe behind it, a post beside closet doors, and
two Crops of one black object in front of storage bins.*

- **It always names something.** Bare carpet became "carpet" and the edge of
  a rug "rug". A name is no evidence that an Object is real, although a name
  such as "carpet" could count against one; nothing uses it so. Allowing the
  answer "nothing" was tried with Qwen3-VL 2B: it worked on empty Crops, but
  also gave "nothing" for two real boxes.
- **It names what stands behind the object.** The table leg with a globe
  behind it became "globe", and the post beside closet doors "closet". The
  margin of the Crop is small, but a thin object leaves most of a square
  Crop to its background.
- **It names an unfamiliar object as a familiar one of similar shape.** On
  `hard01` a tape dispenser became "charging dock" and a heater "air
  purifier"; on `room2` the figurine became "statue".
- **Two Crops of one physical object can get different names.** The black
  object became "plastic bin" in one Crop and "bed" in another.
- **A name changes at most once.** An Object is asked about soon after it
  has a usable Crop, when it may have few to choose from. On `name01`
  one can was named 0.8 s after promotion, which came at 9 Sightings. The
  one later request is made as soon as any pair exists; better Crops that
  arrive after it are never sent.
- **A consumer can see a name change.** The first name is published, and
  the name from two Views replaces it (read from the code).
- **Two Views were tried on few Objects.** Seven pairs from two rooms,
  chosen with the whole recording in hand, with one judge. During a run
  the pair is chosen earlier, from fewer Crops; that has not been
  measured.
- **A request may go to an Object that is not kept.** The status is
  "promoted" at the time of asking, but the map can rule the Object out
  later, as the lidar's grid grows, and later Depth Frames can drop it. On
  `room2`, 6 of 23 requests went to such Objects. Asking later does not
  avoid this: on the logs of three live runs, a wait short enough to name
  every kept Object saved a third of these requests at best.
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
| Cropping | `dome_semantic/discovery/crops.py` | `ColourFrame`, `ObjectCrop`, `candidate_box_px`, `crop_square`, `crop_candidates` |
| Cropping, pairing the two pictures | `dome_semantic/discovery_node.py` | `colour_frame` |
| Cropping, keeping each Crop with its Sighting | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `add_frame` |
| Choosing the Views | `dome_semantic/discovery/naming.py` | `SHARP_SHARE`, `VIEW_APART_M`, `usable_sightings`, `best_crop`, `two_views`, `views_to_send` |
| Choosing the Views | `dome_semantic/discovery/objects.py` | `TrackedObject`, `Sighting`, `agrees` |
| Asking for the Name | `dome_semantic/discovery/naming.py` | `ObjectNamer` |
| Asking for the Name, status | `dome_semantic/discovery/label_free_discovery_pipeline.py` | `status_of` |
| Asking for the Name, each round | `dome_semantic/discovery_node.py` | `update_names` |
| Asking for the Name, requests | `dome_semantic/model_service/client.py`, `dome_semantic/model_service/wire.py` | `ModelClient`, `Naming` |
| Asking for the Name, Model Server | `dome_semantic/model_service/server.py`, `dome_semantic/model_service/roboflow_models.py`, `dome_semantic/model_service/model_common.py` | `name_reply`, `RoboflowModels`, `side_by_side`, `json_answer` |

Checked against commit `afa0ed7`.
