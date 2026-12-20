# F38 — Open-ended object discovery: the proofs of concept

**Written 2026-12-18; closed 2026-12-20 with a yes for geometry. Follow-on: F39.**

**Priority**: not set (only the user ranks; `stack/backlog-rank.md` is untouched)

**Date Created:** 2026-12-18

**Done:** yes

**Tasks File Created:** yes

**Tests Written:** yes — by exception: carried over to TF39.11, where the ported code is tested (approved by the user, 2026-12-20)

**Test Passing:** yes — see Tests Written

**Description**: Find out, offline and on one recording, whether the robot
can catalogue the objects on the floor with no fixed list of classes. The
feature ends with a yes or a no, and, on a yes, with the features that build
it filed in the packages they belong to.

## The user's words (2026-12-18)

"We began work on a new way to detect object which is object independent.
[...] Let's build a feature for that."

## Why

- **Today's detector knows two things,** a can and a cup. A shoe or a box
  has no label, so it cannot enter the semantic map at all
  (dome2 `dome_architecture_review.md`, finding 2).
- **The class label carries four places:** the detector, the association of
  sightings, the `SemanticTarget` message and the mission's lookup. All four
  change, so it is a new chain, not a new model.
- **The direction was agreed on 2026-12-08** and written down as a design
  note. Nothing was filed, so the work appeared in no backlog and stopped
  after the dry run.

## The design

`dome2/process/02-doc/design-object-discovery.md` is the design. In short:

- **Propose from geometry:** depth points above the floor, in a size band,
  clustered. No classes.
- **Record each sighting relative to the robot pose it was seen from,** so a
  map correction moves the object with it.
- **Associate and promote** on geometry, then on appearance.
- **Describe on the VM:** a mask and an image embedding per object.
- **Label late:** "can" and "cup" become saved text queries against the
  catalogue.

## Scope

**In:**

- One recording of a room with placed objects and a ground-truth sheet.
- A `prototypes/` folder in this repo, plain Python, run on the VM, working
  offline on that recording. It is not part of the installed package.
- The six proofs of concept of the design note, each with a question that
  can fail, and each reporting power where it runs on the robot.
- A written result per proof, and one decision at the end.
- On a yes: the follow-on features filed here and in `dome_vision`,
  `dome_semantic_msgs` and `dome_mission`, and a proposal for the rank file.

**Out:**

- **Any code outside `prototypes/`** (the user, 2026-12-18: "for now don't
  change any code other than in prototypes/"). That holds in every DOME
  repo, `dm bag` included. The can/cup detector stays as it is.
- The learned one-class detector on the camera (design note, section 5).
- Tabletop objects: the lens is 0.145 m above the floor.
- Rooms, change over time, image queries.

## Decisions (TF38.0)

1. **Settled 2026-12-18:** the prototypes live in `prototypes/` in this
   repo, not in a separate scratch repo. So the feature is filed here.
2. **Settled 2026-12-18: the 5 V rail is fixed** (the user). Power is still
   logged on every robot step.
3. **Both depths are recorded:** `/oak/depth` (640x360) and
   `/oak/depth_small`, which the dry run of 2026-12-18 found to be 160x90.
4. **Changed 2026-12-18: `dm slam` starts the stack, and
   `prototypes/record_session.sh` records it,** in one bag. `dm bag` is not
   used: the user dropped the wish to keep to the `dm` commands after the
   dry run showed what it leaves out.
5. **Settled 2026-12-18: the objects have all moved.** The placing and the
   ground-truth sheet start again, just before the recording.

## How to Demo

**Setup**: the VM, with this repo, the recording, its saved map and
posegraph, and the ground-truth sheet. No robot and no network.

**Steps**:
1. Run the geometric proposer over the recording.
2. Run association and promotion over its sightings, anchored through the
   final posegraph.
3. Ask the catalogue for "a soda can", "a cup" and "a shoe".

**Expected output**: a list of objects whose count and positions can be
checked against the ground-truth sheet, and for each query a ranked list of
crops with the right object first. The results file states, per proof, the
question, the measured answer and pass or fail.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
