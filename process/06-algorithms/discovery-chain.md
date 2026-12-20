---
system: "Depth images, the robot's odometry, slam's key scans and the lidar occupancy grid go in; a catalogue of the objects standing on the floor comes out, with no fixed list of classes"
touches: []
checked: "9528cba"
---

# The label-free discovery chain

## Abstract

The robot is to list the objects on the floor around it without being told
in advance what kinds of object to look for. A detector trained on fixed
classes cannot do this: it reports only the classes it knows. The chain
instead treats anything compact that rises from the floor as a candidate,
whatever it is, and relies on geometry and persistence to tell objects
from noise.

**Approach.** Each depth image is turned into points above the floor,
projected onto a top-down grid and grouped by connected-component
labelling [1]. Each group within a size band is a candidate. Candidates
are placed on the map through slam_toolbox's key scans [2], grouped into
objects by nearest-neighbour gating [3], and promoted once seen from two
viewpoints. Objects lying on long pieces of the occupancy grid [4] are
flagged as walls. Depth frames that see past an object's place vote
against it, and an object with more such votes than votes for it is
dropped.

**Inputs and outputs.** The inputs are the depth camera's images, the
robot's odometry, the key scans of the SLAM system and its occupancy grid.
The output is a catalogue of objects in the map frame, each with a centre,
size, height, promotion, wall flag and vote counts, intended for the
mission layer, which does not yet consume it.

## The chain

```mermaid
flowchart LR
    D[depth image] --> P[proposer]
    P -->|candidates, relative to the robot| L[placement]
    O[odometry] --> L
    K[key scans] --> L
    D --> L
    L -->|placed sightings| A[association and promotion]
    A --> C[(catalogue)]
    G[occupancy grid] --> W[wall check]
    C --> W
    L -->|placed depth frames| H[hit and miss votes]
    C --> H
    W --> C
    H --> C
```

| Stage | Inputs | Outputs | Doc |
|---|---|---|---|
| Proposer | one depth image; the camera's fixed pose on the robot | candidates relative to the robot: centre on the floor, size, height | [Proposing candidates from a depth image](proposing-candidates.md) |
| Placement | candidates and depth frames, each with its time and the robot's odometry pose; key scans | sightings and depth frames placed in the map frame | [Placing sightings on the map](placing-sightings-on-the-map.md) |
| Association and promotion | placed sightings, in time order | the catalogue: tracked objects with centre, size, viewpoints and promotion | [From sightings to a catalogue](from-sightings-to-a-catalogue.md) |
| Wall check | each promoted object's centre; the occupancy grid | whether the object lies on a wall | [From sightings to a catalogue](from-sightings-to-a-catalogue.md) |
| Hit and miss votes | placed depth frames; the catalogue | hit and miss counts per object; dropped when misses outnumber hits | [From sightings to a catalogue](from-sightings-to-a-catalogue.md) |

## References

[1] A. Rosenfeld and J. L. Pfaltz, "Sequential operations in digital
picture processing," *Journal of the ACM* 13(4), 471–494, 1966.

[2] S. Macenski and I. Jambrecic, "SLAM Toolbox: SLAM for the dynamic
world," *Journal of Open Source Software* 6(61), 2783, 2021.

[3] Y. Bar-Shalom and T. E. Fortmann, *Tracking and Data Association*,
Academic Press, 1988.

[4] A. Elfes, "Using occupancy grids for mobile robot perception and
navigation," *Computer* 22(6), 46–57, 1989.
