# F43 — Tell an object from a fragment in one image

**Priority**: Medium

**Date Created:** 2026-12-28

**Done:** yes

**Tasks File Created:** yes

**Tests Written:** yes

**Test Passing:** yes

**Description**: Each candidate the proposer finds in one image is judged
*object* or *not* from its own picture, before sightings are joined into
objects. The judge is a small trained network. **The feature is mostly
exploration:** four checks, cheapest first, each of which can end it,
before anything enters the package.

## The user's words (2026-12-28)

"What I'm interested in is whether we could come up with an algorithmic
way to separate the ones that I called objects from the ones that I
called not objects. And then apply that to every image early on in the
pipeline." "Could also be a neural net we train and put inside of the Oak
camera." "We need to do preliminary exploration to see if it has a good
chance of working."

## Where it comes from

F42 closed on 2026-12-28: a score from the depth ring round a candidate
does not tell placed objects from legs and furniture, because at furniture
the proposer's candidates are mostly fragments.

The user then proposed the picture instead of the score: the candidate and
the 5 cm ring round it, everything else blanked, judged by eye. On 83
such tiles from `room2` and `hard01`
(`process/07-runs/tf42-field/results.md`):

- **The user named 18 as objects:** no chair, no post or column, no
  fragment of rug, carpet or baseboard among them. Where the earlier
  verdicts disagreed, the tile showed the user right.
- **The user's rule, as it reads from the choices:** one whole, compact
  thing standing on the floor, with floor visible round its base, sharp
  enough to recognise.
- **Thirty measurements of the candidate** (ring contents, size, pieces,
  contrast) find 12 to 14 of the 18 with 4 to 10 false alarms of 65, each
  object held out. Not good enough, and it says why: the measurements
  describe the surround, the user was recognising a thing.

So the tile carries enough for a person to decide. **The open question is
whether a network can make the same call.**

## The checks, cheapest first

Each ends with a decision by the user. A check that fails ends the
feature there, closed with its result.

### 1. Do pretrained features already separate the 83?

No new labels and no training of a network. Each tile is passed through
a network already trained on ordinary photographs (one that ships with
`torchvision`, which is on the robot), and a plain linear classifier is
fitted on what comes out, each object held out in turn.

- **If this does no better than the measurements,** a small network of
  our own is unlikely to, on any amount of our data.
- **If it finds most of the 18 with few false alarms,** the idea has a
  real chance and more labels are worth the user's time.
- Also tried: the same tile without the blanking (a plain crop), to see
  whether the mask helps a network as it helped the eye.

### 2. Is the user's judgement repeatable?

A network can only be as good as its labels. A shuffled third of the
tiles is shown again, some days later, and the two sets of answers
compared. Disagreements say how firm the line is, and which kinds of
tile sit on it.

### 3. More labels, and a room held back

About 500 tiles from the four scored recordings (`disc3`, `sun01`,
`hard01`, `room2`), chosen by a fixed rule, labelled on a page where the
user clicks the objects. Then:

- train on the first room's three recordings, **test on `room2`**, which
  the training never saw;
- by range, since the eye failed beyond about 1.3 m where the tile is a
  blur.

### 4. Does the filter improve the catalogue?

The point is not tiles but objects. Replay `room2` and `hard01` with
every candidate the classifier rejects left out, and score against the
sheets:

- are the placed objects still kept (4 of 4, and 6 of 10);
- how many of the kept things on no row are gone (14 and 16 live).

**Kept if** the placed objects are all still found and most of the
furniture and fragments are not. The names from the classifier's two
best views are compared in the same step.

## A second use: choosing the pictures to name (the user, 2026-12-28)

"If we use this filter against multiple views of the same target we can
get two better quality images to send to the Roboflow classifier."

The classifier gives each view of an object a score, not only yes or no.
Naming sends two views of an object (TF39.13), chosen today by sharpness
and size (`naming.py`). **The two views the classifier is surest of** are
likely the two that show the object whole and alone, which is what a name
needs: on `room2` and `hard01` the wrong names came from crops that
showed what stood behind the object.

Checked in TF43.4 beside the catalogue: the names got from the
classifier's two best views against the names got before, on the same
objects.

This use stands even if the filter is not kept: it removes nothing.

## Then, and only then

- **Where it runs:** on the Pi beside the proposer, or in the camera. In
  the camera it would look at whole frames and replace the proposer, a
  larger change; whether the OAK-D Lite can run it fast enough is not
  known.
- **In the package:** a step between the proposer and placement.

## Known risks

- **83 labels, one judge who placed the objects.**
- **The key is unreliable:** an object's track mixes sightings of
  different things, so labels must be per tile, by eye, not copied from
  an object's verdict.
- **Posts and columns are not objects** for this feature's labels (the
  user, 2026-12-28, said twice). On 2026-12-23 a post was "like a leg".
  **Settled 2026-12-29:** not an object, as a general rule; it is in the
  spec.
- **Far candidates** are a blur in the 512 by 512 colour picture.
- **The narrow colour picture** (43 degrees against the depth picture's
  70) shows only some candidates; the rest cannot be judged this way.
- **One house.** Two rooms of it.

## The spec

`spec.md` says Discover proposes "from the depth image alone". The checks
change nothing in the package. If the feature is kept, a task step
rewrites that line.

## Out of scope

- The naming prompt and model (TF39.13); only which views are sent.
- Changing what the proposer proposes.
- The can/cup detector (deprecated, 2026-12-28).

## How to Demo

**Setup**: the recordings `disc3`, `sun01`, `hard01` and `room2` on the
machine; `process/07-runs/tf42-field/` with the user's answers.

**Steps**:
1. Open `process/04-tasks/results/TF43-results.md`.
2. Read check 1: found and false alarms on the 83 tiles, beside the
   measurements' and the user's own.
3. Read check 3: the same on `room2`, which the training never saw.
4. Read check 4: the scored sheets of `room2` and `hard01`, with and
   without the filter.

**Expected output**: on tiles of a room it has not seen, the classifier
finds most of what the user calls an object with few false alarms; with
the filter on, every placed object is still kept and most of the
furniture and fragments are gone.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
