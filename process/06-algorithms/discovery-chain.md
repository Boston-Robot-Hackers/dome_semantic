---
system: "Depth Images, color pictures, the robot's odometry, the SLAM system's Key Scans and the lidar Occupancy Grid go in; a Catalog of the Objects standing on the floor comes out, with no fixed list of classes, each named from a color picture when naming is on"
version: 4
last_update: 2026-12-22
---

# The Label-Free Discovery Chain

*Version 4. Last updated 2026-12-22.*

## Abstract

The robot is to list the physical objects on the floor around it without
being told in advance what kinds of object to look for. A detector trained
on fixed classes cannot do this: it reports only the classes it knows. The
chain instead treats anything compact that rises from the floor as a
*Candidate*, whatever it is, and relies on geometry and persistence to
tell objects from noise.

**Approach.** Each *Depth Image* (one image from the depth camera, a
distance at every pixel) is turned into points above the floor, projected
onto a top-down grid and grouped by connected-component labeling. Each
group within a size band is a Candidate. Candidates are placed on the map
through the *Key Scans* of slam_toolbox, the lidar scans it keeps in
its pose graph; a placed Candidate is a *Sighting*. Sightings are grouped
into *Objects* by nearest-neighbor gating, and an Object is promoted
once seen from two Viewpoints. Objects lying on long occupied pieces of
the *Occupancy Grid* are flagged as walls. *Depth Frames*, Depth
Images placed on the map, that see past an Object's place vote against it,
and an Object with more such votes than votes for it is dropped. When
naming is on, each promoted Object is cut out of a color picture and a
vision-language model gives it a name.

**Inputs and outputs.** The inputs are the depth camera's Depth Images,
the color camera's pictures, the robot's odometry, the Key Scans of the
SLAM system and its Occupancy Grid. The output is the *Catalog*: the list
of Objects in the map frame, each with a center, size, height, promotion,
Map Ruling, vote counts and, when naming is on, a name. It is intended for
the mission layer, which does not yet consume it.

## The chain

```mermaid
flowchart LR
    D[Depth Image] --> P[Proposer]
    P -->|Candidates, relative to the robot| L[Placement]
    O[odometry] --> L
    K[Key Scans] --> L
    D --> L
    L -->|Sightings| A[Association and Promotion]
    A --> C[(Catalog)]
    G[Occupancy Grid] --> X[Checking Objects]
    L -->|Depth Frames| X
    C --> X
    X -->|Map Ruling, Hit and Miss counts| C
    P -->|Candidates| N[Naming Objects]
    I[color picture] --> N
    C -->|promoted Objects| N
    N -->|names| C
```

| Mechanism | Inputs | Outputs | Doc |
|---|---|---|---|
| Proposer | one Depth Image; the camera's fixed pose on the robot | Candidates relative to the robot: center on the floor, size, height | [Proposing Candidates from a Depth Image](proposing-candidates.md) |
| Placement | Candidates and Depth Images, each with its time and the robot's odometry pose; Key Scans | Sightings and Depth Frames, placed in the map frame | [Placing Sightings on the Map](placing-sightings-on-the-map.md) |
| Association and Promotion | Sightings, in time order | the Catalog: Objects with center, size, height, Viewpoint count and promotion | [From Sightings to a Catalog](from-sightings-to-a-catalog.md) |
| Checking Objects: the Map Check and the Hit and Miss Votes | the Catalog; the Occupancy Grid; Depth Frames | each Object's Map Ruling (on a wall, in unknown space, or neither) and its Hit and Miss counts; dropped when Misses outnumber Hits | [Checking Objects against the Map and the Camera](checking-objects.md) |
| Naming Objects | Candidates with the color picture taken alongside their Depth Image; the Catalog's promoted Objects | a name and a one-sentence description for each Object | [Naming Objects](naming-objects.md) |

While the robot drives, the Proposer runs on each Depth Image. After each
Key Scan, Placement releases a batch; its Sightings are associated, its
Depth Frames vote, and the Map Check judges every Object, in that order.
Naming is off unless turned on, and then asks about each promoted Object
once, in the background.
