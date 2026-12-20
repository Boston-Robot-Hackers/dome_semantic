# Proposal: discovering and naming every object in a room, with no class list

*Status: proposal, 2026-12-19. Written from scratch. It uses the ten papers in
`papers/` as inspiration and the known DOME hardware as the constraint. It
does not build on, or refer to, any earlier object-discovery work in this
repo. Nothing here has been measured yet; every speed and threshold is an
estimate and is marked as one.*

## Abstract

Depth images, colour images, lidar scans and the robot's pose go in; a list
of objects on the map comes out, each with a position, a size, a name and a
one-line description. No list of classes is given in advance.

The method separates three questions that the papers also separate: *is
there a thing here* (geometry, on the robot, within about a second), *where
does one thing end and the next begin* (appearance, on the Mac, within
seconds), and *what is it called* (a vision-language model, on the Mac or in
the cloud, within a minute). Each answer can correct the one before it.

The split follows the hardware. The robot can afford geometry but not large
models, so the robot decides *where to look* and the larger machines only
ever see a few chosen views of each object.

## The problem

A detector trained on a fixed list finds only what is on the list. A room
contains a shoe, a power strip, a cardboard box, a cat toy and a stack of
books, and the robot should be able to be sent to any of them.

Three things make this hard on DOME in particular:

* **No large model can run on the robot.** The Pi 5 has four CPU cores and
  no accelerator. The camera's accelerator runs small convolutional
  networks only. The Mac's GPU is out of reach of the Ubuntu virtual machine
  and usable only from macOS itself, which does not run ROS.
* **The depth is passive stereo on a 7.5 cm baseline.** Range error grows
  with the square of range, and blank surfaces return no depth at all.
* **The camera is low.** It sees objects from the side, sees chair legs
  rather than chairs, and never sees a table top.

## What the hardware gives

| Part | What it is good for | Limit that shapes the design |
|---|---|---|
| OAK-D Lite stereo pair | Depth computed on the camera, at frame rate, at no cost to the Pi | Useful from about 0.35 m to 3 m. Estimated range error 1 cm at 1 m, 3 cm at 2 m, 7 cm at 3 m (computed for a quarter-pixel matching error, not measured). Holes on blank or shiny surfaces. |
| OAK-D Lite colour sensor | 13 megapixels. A 10 cm object at 2 m is about 175 pixels wide at full resolution, against about 27 in a 640-wide preview (computed) | Rolling shutter: blurred while turning. Full-resolution frames are too large to stream. |
| OAK-D Lite accelerator | A small detector at frame rate, on the camera | Small convolutional networks only |
| LD19 lidar | Range to 12 m, all round, 10 times a second. The source of the robot's pose and of the wall map | One horizontal plane |
| Pi 5, 16 GB | Arithmetic on depth images, tracking, the object map | No large model at a useful rate |
| Mac mini, macOS itself | Mid-sized and large models on the Mac's GPU, with 48 GB of memory | No ROS. Reached over Wi-Fi |
| Ubuntu VM on the Mac mini | ROS tools, development, visualisation | No GPU, so not used for models |
| Cloud | The largest vision-language models | Seconds per call, a cost per call, images leave the house |

Two consequences run through the whole design.

* **Range noise barely disturbs height above the floor.** The camera looks
  almost along the floor, so a range error moves a point mostly along the
  line of sight and hardly at all up or down. Separating things from the
  floor is therefore much more robust than the range figures suggest.
* **Pixels are plentiful but only on request.** The colour sensor can
  resolve a small object well, but only if the robot asks for a
  full-resolution crop of the right place at the right moment.

## The chain

```
 camera depth ─┐
 lidar wall map├─► 1 FRAGMENTS ──► 2 OBJECT MAP ──► 3 VIEW CHOICE      robot
 robot pose  ──┘      (geometry)    (voting, evidence)   (which crops)
                                         ▲   ▲                │
                             merge/split │   │ name           ▼
                                         │   │        4 BOUNDARIES     Mac
                                         │   │          (appearance)
                                         │   │                │
                                         │   └──────── 5 NAMING        Mac, cloud
                                         │
 colour, beyond 3 m ──► 6 FAR SIGHTINGS ─┘                             later
 confirmed objects  ──► 7 SELF-TRAINED DETECTOR on the camera          later
```

| Stage | Takes in | Hands on | Assumes |
|---|---|---|---|
| 1 Fragments | One depth image, the pose, the wall map | Groups of 3D points that stand clear of floor and walls | The floor is flat; the camera's mounting is known |
| 2 Object map | Fragments, frame after frame | Objects with identity, position, size and a probability of existing | The pose is good to a few centimetres |
| 3 View choice | Objects, the robot's motion | A few full-resolution crops per object, each with the object's outline | The object is in the 0.5 to 2 m band at some point |
| 4 Boundaries | Crops and outlines | Merge and split decisions; an appearance descriptor per object | Stage 1 found at least part of each object |
| 5 Naming | Two to four views of an object, its measured size | Name, description, attributes, a verdict on whether it is one object | The views show the object clearly |
| 6 Far sightings | Colour image, lidar | Bearings to things not yet in depth range | (later) |
| 7 Self-trained detector | Confirmed objects, the recorded images | A small detector that runs on the camera | (later) |

Stages 1 to 3 run on the robot and need nothing else. If the Wi-Fi drops,
the robot still discovers and tracks objects; they stay unnamed until it
returns.

## Stage 1: fragments, from geometry

**The idea.** On a flat floor, an object is whatever stands up from the
floor and is not a wall. That definition needs no training and has no
vocabulary. The open-world lidar paper (09) found the same thing at scale:
bottom-up grouping with no classes is what generalises to objects never seen
before.

**The data.** A *fragment* is a set of 3D points from one depth image, with
the image outline they came from.

**The algorithm.**

* Turn each depth pixel into a point on the map.
* Label it *floor* if its height is inside a band around zero. The band
  widens with range, following the noise estimate.
* Label it *structure* if it lies on a wall. Walls are the long straight
  runs in the lidar's map.
* Group what is left by connected components in the image, breaking a group
  wherever neighbouring depths differ by more than a few times the expected
  noise at that range. This is linear in the number of pixels.
* A depth hole is *unknown*, never *empty*.

**What it gets wrong on its own.** It splits one object into several (four
chair legs are four fragments). It joins objects that touch. It misses
anything flatter than the floor band: a sheet of paper, a cable, a rug.
Stages 4 and 5 exist to repair the first two; stage 4's sweep repairs the
third.

## Stage 2: the object map

**The idea.** One image proves little. An object is something that keeps
being there as the robot moves. Evidence accumulates per object exactly as
it does per cell in an occupancy grid.

**The data.**

* A sparse grid of 2 cm cells. Each occupied cell holds votes for which
  object it belongs to (the instance-voting scheme of OVI-MAP, 04, without
  its full surface reconstruction).
* Per object: position, extent (width, depth, height), a log-odds of
  existing, the set of directions it has been seen from (twelve 30° bins
  round the compass, since the robot only circles objects on the floor),
  state, and the fields later stages fill in.

**The algorithm.**

* A new fragment joins the object that most of its cells already vote for;
  otherwise it starts a new one.
* Each sighting raises the object's log-odds. Each time the camera sees
  *through* where the object should be, to something farther, lowers it.
* An object is **confirmed** when it has been seen from two directions at
  least 20° apart, or across 0.3 m of robot travel, and its log-odds is
  over a threshold. Both numbers are guesses.
* An object whose log-odds falls below a floor is marked **gone**, not
  deleted.

This is the "live" result: a confirmed, unnamed object about a second after
the robot has driven past it.

**What it gets wrong on its own.** A pose error smears an object or doubles
it. A single object seen first from the front and later from the back may
become two objects if the two sets of cells do not overlap.

## Stage 3: choosing views

**The idea.** The later stages are expensive, so they must see few images,
and good ones. OVI-MAP's result is that a handful of views chosen for
*covering new sides of the object* beats many near-identical frontal views.

**The algorithm.** For each confirmed object, take a full-resolution crop
when all of these hold:

* the view falls in a direction bin not yet used for this object;
* the object is 0.5 to 2 m away and wholly inside the image;
* the robot is turning slowly, and the crop passes a sharpness test.

Each crop travels with the object's outline in that image, the pose, and the
object's measured size. At a few crops per object, the Wi-Fi load is small.

**What it gets wrong on its own.** An object against a wall only ever
offers one or two directions. That is accepted: it gets fewer views.

## Stage 4: boundaries, from appearance

**The idea.** A general-purpose image segmenter knows where one thing ends,
which geometry does not. Run over a whole image it is costly, even on the
Mac's GPU. Prompted with a point or a box, it does a fraction of the work. **Stage 1
supplies the prompts.** That is the trade that makes the design fit the
hardware: geometry says roughly where, appearance says exactly what.

**The data.** Fragments are the leaves of a tree; an object is a set of
leaves. Merging and splitting move the boundary within the tree and are
reversible, following the segment hierarchy of paper 09.

**The algorithm.**

* Prompt the segmenter with each object's outline. Compare the mask it
  returns with the outline.
* If one mask covers several objects, propose a **merge** (the chair's four
  legs). If one object's outline holds several masks, propose a **split**
  (two boxes side by side).
* Act on a proposal only when two views agree.
* Score each object for "objectness" on two independent grounds, geometry
  and appearance, and keep it only if both hold (the joint selection of
  OS-Det3D, 10). Geometry: compact, bounded, resting on the floor.
  Appearance: a stable mask, and features that differ from the surroundings.
* Compute two descriptors per object, averaged over views: a
  self-supervised feature (used by UNION, 06, to tell objects from
  background) and a text-aligned one, taken from both the plain crop and the
  crop with the background removed (HOV-SG, 03).
* **Sweep for what geometry missed.** Now and then, segment a whole image.
  Any region on the floor with no object under it is a flat object. Its
  position comes from where its pixels' rays meet the floor plane, with no
  stereo needed.

**What it gets wrong on its own.** Segmenters split by texture (a striped
box) and may return a part instead of the whole. The two-view rule and
stage 5's verdict are the guards.

## Stage 5: naming

**The idea.** A name arrives in three steps, each better than the last.

* **At once:** "object 12".
* **In seconds, with no internet:** the nearest word, by text-aligned
  descriptor, in a local vocabulary of some tens of thousands of nouns.
* **Within a minute:** a vision-language model is shown two to four views,
  each with the object outlined, and the measured size. It returns a name,
  a one-line description, colour and material, and a verdict.

**Which model.** A mid-sized one running on the Mac is the default, so no
image leaves the house. A larger cloud model is asked only for a second
opinion, when the check below marks a name doubtful or the local model says
it is unsure. Whether the local model names well enough is unmeasured.

**Two details the papers do not have.**

* **The measured size goes in the question.** A 6 cm car and a 4 m car look
  alike in a crop. The robot knows which it is.
* **The verdict comes back.** The model is asked whether it sees one object,
  part of a larger one, several objects, or no object at all (a shadow, a
  patch of wall). The answer is a merge, split or discard proposal for
  stage 4. ConceptGraphs (01) uses its model to discard bad objects; this
  closes the loop fully.

**When to ask again.** Only when the object gains a quarter-turn of new
views, or stage 4 changes its boundary. That bounds the cost at a few calls
per object, ever.

**A check.** The name's text descriptor is compared with the object's image
descriptor. If they disagree, the name is kept but marked doubtful.

**Being sent to an object.** "Go to the shoe" is matched against names and
descriptions first, then against image descriptors, and returns a ranked
list. An object that was never named well can still be found this way.

## The Mac as a model server

**The idea.** The Mac runs models and nothing else. It holds no map, no
objects and no ROS. The robot holds all the state and asks questions.

**The structure.**

* One ordinary program on macOS, started at login, loads the models once
  onto the Mac's GPU and listens on the local network.
* It answers a few stateless questions over plain HTTP, each a pure function
  of what is sent:
  * *segment*: a crop and an outline in, masks out;
  * *describe*: a crop and a mask in, the two descriptors out;
  * *nearest word*: a descriptor in, the closest nouns out;
  * *name*: a few views and a size in, name, description and verdict out.
* On the robot, one small client sends the crops stage 3 chose and feeds the
  answers to the object map. It is the only part that knows the Mac exists.
* The Ubuntu virtual machine is not on this path.

**Why plain HTTP and not ROS.** Large images over ROS's own transport on
Wi-Fi are fragile. A compressed crop in an HTTP request is not, and a
request either returns or times out.

**What it assumes.** Answers arrive late, out of order, or not at all. Each
carries the object's identity and the version of its boundary it was asked
about; an answer about a boundary that has since changed is dropped. With
the Mac unreachable, the robot carries on with stages 1 to 3.

**What it adds.** With 48 GB and a GPU, the Mac can also run a mid-sized
vision-language model locally. Naming then needs no cloud, which removes
the privacy and cost risk; the cloud model becomes an optional second
opinion for doubtful names. The whole-image sweep of stage 4 also becomes
cheap enough to run often.

## Later stages

**6 Far sightings.** Stereo ends at 3 m but the colour image does not.
Something seen beyond range is kept as a bearing with a descriptor, as
RayFronts (05) keeps rays at the edge of its map. DOME can often do better:
where the bearing meets a lidar return that is not a wall, the lidar gives
the range, out to 12 m. These sightings tell the explorer where to go.

**7 A detector the robot trains for itself.** Four of the papers (06, 07,
08, 10) end the same way: use the slow, careful pipeline to label the data,
then train a fast network on those labels. Here, confirmed objects are
projected back into every recorded image to make boxes, and a small
one-class "object" detector is trained to run on the camera's accelerator.
It would give frame-rate proposals for the things stereo misses, on the one
accelerator the robot carries.

## What comes out

Per object: identity, map position, extent, probability of existing, state
(*candidate*, *confirmed*, *named*, *gone*), name, description, attributes,
name confidence, the two descriptors, directions seen from, and its
fragments.

## How to tell whether it works

Lay out about twenty objects at measured positions, including the hard
cases: two touching, a chair, something flat, something against a wall,
something 5 cm tall, something shiny. Drive the room. Report:

* objects found, missed, invented; objects split in two or joined;
* position error;
* whether a person accepts each name;
* seconds to confirm and to name; naming calls per object, local and cloud;
* CPU load on the Pi.

## Risks, in the order they should be tested

1. **Is the depth good enough?** Whether a 5 cm object separates from this
   floor at 2 m decides whether stage 1 works at all. One afternoon with
   the camera settles it.
2. **Is a prompted segmenter fast enough on the Mac's GPU?** Expected to
   be, by a wide margin, but unmeasured. If it is under about one crop a
   second, stage 4 falls back to the naming model's verdict alone.
3. **Pose error.** Everything in stage 2 inherits it.
4. **Motion blur** in full-resolution crops; the robot may have to pause.
5. **Is a local vision-language model good enough at naming?** If not,
   the cloud model does the naming, and with it come a cost per call and
   images of the house leaving the network.
6. **The Mac is one point of failure for stages 4 and 5.** The robot keeps
   discovering without it, but nothing is refined or named.

## Hardware upgrades considered

None is recommended before risks 1 and 2 are measured.

| Upgrade | What it would change | Verdict |
|---|---|---|
| A faster plain CPU on the robot | Stages 1 to 3 run faster. Large models still do not run | Little gain; the design already fits the Pi |
| OAK-D Pro in place of the OAK-D Lite | An infrared dot projector gives depth on blank floors and walls | **The one to buy if risk 1 fails.** No processor fixes passive stereo |
| Jetson Orin Nano (8 GB) in place of the Pi | Stages 4 and 5 could run on the robot, with no Wi-Fi | Hard to justify now the Mac's GPU is in use. Half the memory, and the whole ROS stack must move |
| Hailo accelerator board on the Pi | Small detectors and some prebuilt encoders on the robot | Helps stage 7 only |
| A Linux machine with an NVIDIA card | A second model server | Redundant with the Mac |

## What each paper contributed

| Paper | Idea taken | Not taken |
|---|---|---|
| 01 ConceptGraphs | A map of objects, not of features per point; a language model names and vets each object | Relations between objects; a segmenter on every frame |
| 02 Clio | "What counts as an object" depends on the task. Here: things a mission could be sent to | Its clustering method; rooms and places |
| 03 HOV-SG | Descriptor from crop plus background-removed crop | The floor and room hierarchy |
| 04 OVI-MAP | Build instances without classes, then name from a few views chosen for coverage; voting in cells | Full surface reconstruction |
| 05 RayFronts | Keep bearings to things beyond depth range | Features in every cell |
| 06 UNION | Self-supervised appearance separates objects from background | Motion as a cue |
| 07 UNIT, 08 AutoInst | Labels made by the pipeline train a fast network | Their networks |
| 09 Open-world lidar | Classless bottom-up grouping; a hierarchy of segments cut late | Training on known classes |
| 10 OS-Det3D | Keep a proposal only if geometry and appearance both support it | Its training scheme |

**Deliberately left out:** storing a descriptor in every cell of the map
(too much memory and compute for no gain at the level of objects), people
and other moving things, anything above the camera's view, and rooms.
