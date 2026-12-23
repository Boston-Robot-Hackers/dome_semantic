---
system: "Candidates with the Color Picture taken alongside their Depth Image, and the Catalog's promoted Objects, go in; a name and a one-sentence description for each Object come out"
version: 3
last_update: 2026-12-22
---

# Naming Objects

*Version 3. Last updated 2026-12-22.*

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
directions), the sharpest Crop of typical size among its *Sightings* (its
Candidates placed on the map) is sent to the *Naming Model*, Qwen3-VL.
Its answer is kept for the rest of the run.

**Inputs and outputs.** Candidates come from the Proposer, Color Pictures
from the camera, and Objects from the Catalog. The output is one *Naming*
per Object, published with the Object, intended for the mission layer, and shown on
the operator's map.

## The stages

```mermaid
flowchart LR
    C[Candidates] --> K[Cropping]
    P[Color Picture] --> K
    K -->|Crops, kept with their Sightings| S[Choosing the Crop]
    O[(Catalog)] -->|promoted Objects| S
    S -->|one Crop per Object| A[Asking for the Name]
    A -->|Naming| R[name and description of the Object]
```

| Stage | Inputs | Outputs | Assumes about its inputs |
|---|---|---|---|
| Cropping | the Candidates of one Depth Image; the Color Picture; its lens; the camera's pose on the robot | one Crop per Candidate, or none | both pictures were taken at the same moment, from the same point |
| Choosing the Crop | one Object with its Sightings | the Crop to send, or none | most Sightings of the Object show the same physical thing |
| Asking for the Name | promoted Objects and their chosen Crops | one Naming per Object | the Crop shows one main object |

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

The inputs:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `candidate` | a Candidate | m | from the Proposer: center `x_m` (ahead) and `y_m` (left) on the floor, `width_m` across the view, `depth_m` along it, `height_m` above the floor |
| `picture` | array (512, 512, 3) | none | the Color Picture |
| `lens` | four scalars: `fx_px`, `fy_px`, `cx_px`, `cy_px` | pixels | the Color Picture's focal lengths (651) and principal point |
| `camera_in_base` | array (4, 4) | m and rotation | the camera's fixed pose in the robot's frame: x ahead, y left, z up from the floor |

The intermediate is `box`, a list of four scalars in pixels: the left, top,
right and bottom of the Candidate in the Color Picture. It is missing when
part of the Candidate is too near the lens to project.

A **Crop** (`ObjectCrop`) is the output, kept with the Candidate's Sighting:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `jpeg` | a compressed picture | none | the square cut from the Color Picture |
| `width_px`, `height_px` | two scalars | pixels | its size; always equal |
| `sharpness` | scalar | none | how much fine detail lies inside `box`; higher is sharper |
| `width_m` | scalar | m | the Candidate's `width_m` |

A Sighting with no Crop still counts as a Sighting. If the Color Picture did
not arrive, none of that Depth Image's Candidates has a Crop. A real example, the can
in the figure below:

| Name | Value |
|---|---|
| *candidate* | `x_m` 1.11, `y_m` 0.01, `width_m` 0.08, `depth_m` 0.06, `height_m` 0.12 |
| *box* | 219.5, 224.3, 275.1, 309.4: 56 pixels wide, 85 high |
| Crop | 133 × 133 pixels, `sharpness` 1308 |

![A can's measured box, the square around it, and the Crop](img/naming-objects-crop-disc3.png)

*Left: a Color Picture from `disc3`. Orange: the can's `box`, projected from
its measured size. Green: the square that is cut out. Right: the resulting
Crop, enlarged.*

### The algorithms

**CANDIDATE-BOX-PX.** Find where a Candidate appears in the Color Picture
(`crops.py:66`).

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

**CROP-SQUARE.** Cut out the square around the box, and measure its
sharpness (`crops.py:90`).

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

## Stage 2: Choosing the Crop

### The idea

An Object gathers many Crops, and one is sent. The sharpest is not always
right, because some Sightings are of something else: a strip of floor or a
neighbor that association joined to the Object by mistake. Crops whose
measurements are unusual for the Object are therefore set aside, and the
sharpest of the rest is chosen.

### The data structures

The input is an **Object** (`TrackedObject`), of which this stage uses:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `height_m` | scalar | m | the median height of all its Sightings |
| `sightings` | list of Sightings | none | every Sighting of the Object. Each has its own `height_m`, and `crop`, which is empty when Cropping gave none |

The intermediates are `pictured`, the Sightings that have a Crop;
`usual_width_m`, the median `width_m` of those Crops; and `usable`, the list
of Crops that pass. The output is one Crop, or none.

For the can of Stage 1, 298 of its 331 Sightings on `disc3` have a Crop, and
280 of those are usable. Its `height_m` is 0.12 m and `usual_width_m` 0.08 m.

### The algorithms

**BEST-CROP.** Choose the Crop to send for one Object (`naming.py:49`).

- **In:** *tracked*, an Object
- **Out:** a Crop, or none

1. *pictured* ← the Sightings of *tracked* that have a *crop*
2. **if** *pictured* is empty **then return** none
3. *usual_width_m* ← the median *crop.width_m* over *pictured*
4. *usable* ← the *crop* of each Sighting in *pictured* with
   - *height_m* within 30% of *tracked.height_m*, and
   - *crop.width_m* within 30% of *usual_width_m*
5. **return** the Crop in *usable* with the highest *sharpness*, or none if
   *usable* is empty

The height rule comes from a real failure: in an early trial, the Crop used
for one can came from a flat Sighting 5 cm tall that had been grouped with it,
and missed the can.

![The sharpest Crop and the chosen one, for one Object](img/naming-objects-choice-disc3.png)

*Two Crops of one Object on `disc3`, a set of shelves 0.46 m tall. Left: the
sharpest, set aside because its measurements are not typical of the Object;
it shows the foot of a panel and the carpet. Right: the one chosen. It is
blurred, but shows the shelves.*

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `SIZE_SLACK`, the allowed difference from the usual height and width | 30% | a guess; it excludes the flat Sighting above, which is under half the can's height |

### What it gets wrong on its own

- **An Object may have no usable Crop.** On `disc3`, 2 of 16 promoted
  Objects had none, although both had pictures: 6 and 2 of them (measured for
  this explainer).
- **Typical is not the same as correct.** If most Sightings of an Object show
  only part of it, a Crop of the whole is the one set aside (inferred).
- **Sharpness favors pattern.** A plain surface has little detail even in
  perfect focus, so a printed side scores above a blank one (inferred).

## Stage 3: Asking for the Name

### The idea

Each promoted Object is asked about once. A request takes a noticeable time
and may fail, so requests run one at a time in the background while discovery
continues, and answers are collected once a second. What happens after a
failure depends on its kind: an unreachable *Model Server* (the program that
passes Crops to the Naming Model) says nothing about the Crop, but an error
answer counts against the Crop that was sent.

The Naming Model, Qwen3-VL [2], runs on a hosted service, so Crops leave the
robot over the internet. Only the Crop is sent, never the picture around it.

### The data structures

The input is the Catalog's list of Objects. From each, this stage uses
`object_id`, its number, and its status. The status is "promoted" only if the
Object is not ruled out as a wall or unknown space, and not dropped.

The state kept between rounds:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `names` | map from `object_id` to a Naming | none | the answers so far; never replaced during a run |
| `pending` | map from `object_id` to a Crop and its request | none | what has been asked and not yet collected |
| `refused` | map from `object_id` to a Crop | none | the last Crop answered with an error |
| `absent_until_s` | scalar | s | until when the Model Server counts as absent; empty if it has not failed to answer since its last good answer |

A **Naming** (`Naming`) is the output:

| Field | Kind | Unit | Holds |
|---|---|---|---|
| `name` | text | none | a short common noun |
| `description` | text | none | one sentence |
| `is_one_object` | boolean | none | whether the Crop shows a single object; always empty, since this Naming Model says yes to every Crop |
| `raw_text` | text | none | the answer as the Naming Model wrote it |

A real example, from the live run `name01`: `name` "can", `description` "A
silver aluminum beverage can with a red logo and a white label."

### The algorithms

**UPDATE.** Collect finished answers and ask for missing names, once a
second (`naming.py:73`).

- **In:** *objects*, the Catalog's Objects
- **Out:** *results*, the Namings and errors since the last round

1. *results* ← COLLECT()
2. **if** the Model Server counts as absent **then return** *results*
3. **for each** *tracked* in *objects* **do**
   1. skip it **if** its *object_id* is in *names* or *pending*
   2. skip it **unless** its status is "promoted"
   3. *crop* ← BEST-CROP(*tracked*)
   4. skip it **if** *crop* is none, or is the one in *refused* for it
   5. queue a request to name *crop*, and add both to *pending*
4. **return** *results*

**COLLECT.** Take in the finished requests (`naming.py:94`).

- **In:** *pending*, as above
- **Out:** *results*, one Naming or error per finished request

1. **for each** finished request in *pending* **do**
   1. remove it from *pending*
   2. **if** it gave a Naming **then** store it in *names*
   3. **if** the Model Server answered with an error **then** store its Crop
      in *refused*
   4. append the Naming or the error to *results*

If the Model Server did not answer, nothing is stored, and the Object is
asked about again once the server no longer counts as absent. After an error
answer, the Object is asked about again only when a different Crop becomes
its best.

**CALL.** Send one request to the Model Server (`client.py:115`).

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

**NAME.** Ask the Naming Model about one Crop, on the Model Server
(`roboflow_models.py:126`).

- **In:** *jpeg*, the Crop's picture
- **Out:** a Naming, or an error

1. *raw_text* ← the Naming Model's answer to the Crop and this prompt: "Name
   the main object in this picture. Reply with JSON only: {"name": a short
   common noun, "description": one sentence}."
2. *fields* ← the JSON object in *raw_text*, ignoring any text around it
3. **if** the hosted service gave no answer, or there is no such object, or it
   lacks *name* or *description*, **then** fail with an error
4. **return** a Naming with *name*, *description* and *raw_text*

The prompt omits two facts on purpose. The Object's measured size changed the
answers little and sometimes brought a paragraph instead of a name. Mentioning
a robot led the Naming Model to call a man carrying a dog "robot".

A model left unused can be slow to answer its first request, longer than the
2 s wait. The Model Server therefore sends the Naming Model a blank picture
when it starts, before accepting requests.

### Tunable constants

| Tunable constant | Value | How it was chosen |
|---|---|---|
| `timeout_s`, the longest wait for an answer | 2 s | a guess; names for 12 `disc3` Crops took 0.21 to 0.29 s each |
| `retry_after_s`, how long the Model Server counts as absent | 30 s | a guess |
| `NAMING_PERIOD_S`, the time between rounds | 1 s | a guess |

### What it gets wrong on its own

![Twelve Crops from disc3 with the names they were given](img/naming-objects-names-disc3.png)

*Twelve Crops from `disc3`, chosen after the whole recording, each with the
name the Naming Model gave it.*

- **It always names something.** The dark corner at the bottom right became
  "tool". A name is no evidence that an Object is real. Allowing the answer
  "nothing" worked on empty Crops, but also gave "nothing" for two real boxes.
- **It names what the surface looks like.** The box printed with a brick
  pattern became "wall".
- **It names the wrong thing when several are in view.** The Crop named
  "chair" is centered on the edge of a black box, with a chair behind it.
- **The first name is final.** An Object is asked about soon after it
  has a usable Crop, when it may have few to choose from. On `name01`
  one can was named 0.8 s after promotion, which came at 9 Sightings. Sharper
  Crops that arrive later are never sent.
- **Names are not a fixed vocabulary.** Similar small boxes were called "box"
  and "block", so a consumer cannot rely on matching an exact word.

## References

[1] J. L. Pech-Pacheco, G. Cristóbal, J. Chamorro-Martínez and J.
Fernández-Valdivia, "Diatom autofocusing in brightfield microscopy: a
comparative study," *Proc. 15th International Conference on Pattern
Recognition*, vol. 3, 314–317, 2000.

[2] Qwen Team, "Qwen3-VL Technical Report," arXiv:2511.21631, 2025.

## Where it lives

| Stage | File | Function or class |
|---|---|---|
| Cropping | `dome_semantic/discovery/crops.py` | `ColourFrame`, `ObjectCrop`, `candidate_box_px`, `crop_square`, `crop_candidates` |
| Cropping, pairing the two pictures | `dome_semantic/discovery_node.py` | `colour_frame` |
| Cropping, keeping each Crop with its Sighting | `dome_semantic/discovery/live_chain.py` | `add_frame` |
| Choosing the Crop | `dome_semantic/discovery/naming.py` | `best_crop` |
| Choosing the Crop | `dome_semantic/discovery/objects.py` | `TrackedObject`, `Sighting`, `agrees` |
| Asking for the Name | `dome_semantic/discovery/naming.py` | `ObjectNamer` |
| Asking for the Name, status | `dome_semantic/discovery/live_chain.py` | `status_of` |
| Asking for the Name, each round | `dome_semantic/discovery_node.py` | `update_names` |
| Asking for the Name, requests | `dome_semantic/model_service/client.py`, `dome_semantic/model_service/wire.py` | `ModelClient`, `Naming` |
| Asking for the Name, Model Server | `dome_semantic/model_service/server.py`, `dome_semantic/model_service/roboflow_models.py`, `dome_semantic/model_service/model_common.py` | `name_reply`, `RoboflowModels`, `json_answer` |

Checked against commit `47857d4`.
