---
system: "Inputs: Depth Images, color images, the robot's odometry, the SLAM system's KeyScans and the lidar Occupancy Grid. Outputs: an ObjectCatalogue of the TrackedObjects standing on the floor, with no fixed list of classes, each named from a color image when naming is on."
version: 9
last_update: 2026-12-29
---

# Label-Free Discovery: Overview

*Version 9. Last updated 2026-12-29.*

## Abstract

The robot is to list the physical objects on the floor around it without
being told in advance what kinds of object to look for. A detector trained
on fixed classes cannot do this: it reports only the classes it knows.
Label-Free Discovery instead treats anything compact that rises from the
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
votes than votes for it is dropped. Each Candidate is cut out of the color
image taken with its Depth Image, as it is found. When naming is on, a
vision-language model gives each promoted TrackedObject a name from one or
two of those cuts.

**Inputs and outputs.** The inputs are the depth camera's Depth Images, the
color camera's images, the robot's odometry, the KeyScans of the SLAM system
and its Occupancy Grid. The output is the *ObjectCatalogue*: the list of
TrackedObjects in the map frame, each with a center, size, height,
promotion, Map Ruling, vote counts and, when naming is on, a name. It is
intended for the mission layer, which does not yet consume it.

## How the Subsystems connect

```mermaid
%%{init: {'themeVariables': {'fontSize': '24px'}, 'flowchart': {'rankSpacing': 28, 'nodeSpacing': 24, 'padding': 10, 'wrappingWidth': 420}}}%%
flowchart TD
    D([Depth Image]) --> F[Finding Candidates<br>in a Frame]
    I([color image]) --> F
    F -->|accepted Candidates<br>with ObjectCrops| B[Building the Catalog]
    D --> B
    O([odometry]) --> B
    K([KeyScans]) --> B
    G([Occupancy Grid]) --> B
    B --> C[(ObjectCatalogue)]
    C -->|promoted TrackedObjects<br>with ObjectCrops| N[Naming Objects]
    N -->|names| C
    C -->|saved object list| S[Scoring a Run]
    A([Answer Sheet<br>and start pose]) --> S
    classDef subsystem fill:#1f3a5f,stroke:#1f3a5f,color:#ffffff,font-weight:bold
    classDef data fill:#ffffff,stroke:#888888,color:#222222
    class F,B,N,S subsystem
    class D,I,O,K,G,A,C data
```

*Dark boxes are the Subsystems. White shapes are what passes between them:
rounded for an input, a cylinder for the ObjectCatalogue, and a label on an
arrow for what one Subsystem hands the next.*

| Subsystem and its doc | Inputs | Outputs |
|---|---|---|
| *Finding Candidates in a Frame* | one Depth Image; the color image taken with it; the camera's fixed pose on the robot; a trained classifier | the accepted Candidates relative to the robot, each with its ObjectCrop and score; a verdict per Candidate |
| *Building the Catalog* | accepted Candidates with their ObjectCrops; Depth Images; odometry; KeyScans; the Occupancy Grid | the ObjectCatalogue: TrackedObjects with promotion, Map Ruling, Hit and Miss counts and status |
| *Naming Objects* | the promoted TrackedObjects, whose Sightings carry ObjectCrops with scores | a name and a one-sentence description for each TrackedObject |
| *Scoring a Run* | the object list a run saved; an Answer Sheet of the room and the robot's start pose on it | an outcome and a name verdict for each sheet row, and the false objects |

While the robot drives, *Finding Candidates in a Frame* runs on each Depth
Image used, and *Building the Catalog* holds what it gives. After each
KeyScan, or after a time without one (as when the robot stands still), a batch
is placed on the map: its Sightings are associated, its DepthViews vote, and
the Map Check judges every TrackedObject, in that order. The Map Check also
runs when a new Occupancy Grid arrives. Naming is off unless turned on. It
then asks in the background about each TrackedObject once it is promoted, and
once more if its name came from one view and two views come to exist. Scoring
a Run is not part of the running robot: it reads the saved object list
afterwards.
