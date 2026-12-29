---
system: "Inputs: Depth Images, color images, the robot's odometry, the SLAM system's KeyScans and the lidar Occupancy Grid. Outputs: an ObjectCatalogue of the TrackedObjects standing on the floor, with no fixed list of classes, each named from a color image when naming is on."
version: 6
last_update: 2026-12-29
---

# Label-Free Discovery: Overview

*Version 6. Last updated 2026-12-29.*

## Abstract

The robot is to list the physical objects on the floor around it without
being told in advance what kinds of object to look for. A detector trained
on fixed classes cannot do this: it reports only the classes it knows.
Label-free discovery instead treats anything compact that rises from the
floor as a *Candidate*, whatever it is, and relies on a trained
object-or-not classifier, geometry and persistence to tell objects from
noise.

**Approach.** Each *Depth Image* (one image from the depth camera, a
distance at every pixel) is turned into points above the floor, projected
onto a top-down grid and grouped by connected-component labeling. Each
group within a size band is a Candidate. With the object filter on, as it is
by default when a classifier is installed, the classifier judges each
Candidate on a masked tile of the color image, and only the accepted
Candidates go on. These are placed on the map through the *KeyScans* of
slam_toolbox, the lidar scans it keeps in its pose graph; a placed Candidate
is a *Sighting*. Sightings are grouped into *TrackedObjects* by
nearest-neighbor gating, and a TrackedObject is promoted once it has five
Sightings from two Viewpoints. TrackedObjects that lie on long occupied
pieces of the *Occupancy Grid*, or in space the lidar has not seen, are
ruled out. *DepthViews*, Depth Images placed on the map, that see past a
TrackedObject's place vote against it, and a TrackedObject with more such
votes than votes for it is dropped. When naming is on, each promoted
TrackedObject is cut out of a color image and a vision-language model gives
it a name.

**Inputs and outputs.** The inputs are the depth camera's Depth Images, the
color camera's images, the robot's odometry, the KeyScans of the SLAM system
and its Occupancy Grid. The output is the *ObjectCatalogue*: the list of
TrackedObjects in the map frame, each with a center, size, height,
promotion, Map Ruling, vote counts and, when naming is on, a name. It is
intended for the mission layer, which does not yet consume it.

## How the Mechanisms connect

```mermaid
flowchart LR
    D[Depth Image] --> P[Proposer]
    P -->|Candidates with their pixels| J[Judging Candidates]
    D --> J
    I[color image] --> J
    J -->|accepted Candidates| L[Placement]
    O[odometry] --> L
    K[KeyScans] --> L
    D --> L
    L -->|Sightings| A[Association and Promotion]
    A --> C[(ObjectCatalogue)]
    G[Occupancy Grid] --> X[Checking Objects]
    L -->|DepthViews| X
    C --> X
    X -->|Map Ruling, Hit and Miss counts| C
    J -->|Candidates and scores| N[Naming Objects]
    I --> N
    C -->|promoted TrackedObjects| N
    N -->|names| C
    C -->|saved object list| S[Scoring a Run]
```

| Mechanism | Inputs | Outputs | Doc |
|---|---|---|---|
| Proposer | one Depth Image; the camera's fixed pose on the robot | Candidates relative to the robot: center on the floor, size, height, each with its depth pixels | *Proposing Candidates from a Depth Image* |
| Judging Candidates | the Candidates of one Depth Image with their pixels; the Depth Image; the color image | a verdict and score per Candidate; the accepted Candidates (all of them with the filter off) | *Judging Candidates* |
| Placement | the Candidates passed on and Depth Images, each with its time and the robot's odometry pose; KeyScans | Sightings and DepthViews, placed in the map frame | *Placing Sightings on the Map* |
| Association and Promotion | Sightings, in time order | the ObjectCatalogue: TrackedObjects with center, size, height, Viewpoint count and promotion | *From Sightings to a Catalog* |
| Checking Objects: the Map Check and the Hit and Miss Votes | the ObjectCatalogue; the Occupancy Grid; DepthViews | each TrackedObject's Map Ruling (on a wall, in unknown space, or neither) and its Hit and Miss counts; dropped when Misses outnumber Hits | *Checking Objects against the Map and the Camera* |
| Naming Objects | Candidates with the color image taken alongside their Depth Image; the promoted TrackedObjects | a name and a one-sentence description for each TrackedObject | *Naming Objects* |
| Scoring a Run | the object list a run saved; an Answer Sheet of the room and the robot's start pose on it | an outcome and a name verdict for each sheet row, and the false objects | *Scoring a Run* |

While the robot drives, the Proposer and then Judging Candidates run on each
Depth Image used. After each KeyScan, Placement releases a batch; its
Sightings are associated, its DepthViews vote, and the Map Check judges every
TrackedObject, in that order. Naming is off unless turned on. It then asks in
the background about each TrackedObject once it is promoted, and once more
if its name came from one view and two views come to exist. Scoring a Run is
not part of the running robot: it reads the saved object list afterwards.
