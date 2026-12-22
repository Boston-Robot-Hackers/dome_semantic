---
system: "Depth Images, the robot's odometry, the SLAM system's Key Scans and the lidar Occupancy Grid go in; a Catalog of the Objects standing on the floor comes out, with no fixed list of classes"
version: 2
date: 2026-12-21
checked: "0ad70bb"
---

# The Label-Free Discovery Chain

## Abstract

The robot is to list the physical objects on the floor around it without
being told in advance what kinds of object to look for. A detector trained
on fixed classes cannot do this: it reports only the classes it knows. The
chain instead treats anything compact that rises from the floor as a
*Candidate*, whatever it is, and relies on geometry and persistence to
tell objects from noise.

**Approach.** Each *Depth Image* (one image from the depth camera, a
distance at every pixel) is turned into points above the floor, projected
onto a top-down grid and grouped by connected-component labeling [1]. Each
group within a size band is a Candidate. Candidates are placed on the map
through the *Key Scans* of slam_toolbox [2], the lidar scans it keeps in
its pose graph; a placed Candidate is a *Sighting*. Sightings are grouped
into *Objects* by nearest-neighbor gating [3], and an Object is promoted
once seen from two Viewpoints. Objects lying on long occupied pieces of
the *Occupancy Grid* [4] are flagged as walls. *Depth Frames*, Depth
Images placed on the map, that see past an Object's place vote against it,
and an Object with more such votes than votes for it is dropped.

**Inputs and outputs.** The inputs are the depth camera's Depth Images,
the robot's odometry, the Key Scans of the SLAM system and its Occupancy
Grid. The output is the *Catalog*: the list of Objects in the map frame,
each with a center, size, height, promotion, wall flag and vote counts,
intended for the mission layer, which does not yet consume it.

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
    G[Occupancy Grid] --> W[Wall Check]
    C --> W
    L -->|Depth Frames| H[Hit and Miss Votes]
    C --> H
    W --> C
    H --> C
```

| Stage | Inputs | Outputs | Doc |
|---|---|---|---|
| Proposer | one Depth Image; the camera's fixed pose on the robot | Candidates relative to the robot: center on the floor, size, height | [Proposing Candidates from a Depth Image](proposing-candidates.md) |
| Placement | Candidates and Depth Images, each with its time and the robot's odometry pose; Key Scans | Sightings and Depth Frames, placed in the map frame | [Placing Sightings on the Map](placing-sightings-on-the-map.md) |
| Association and Promotion | Sightings, in time order | the Catalog: Objects with center, size, Viewpoint count and promotion | [From Sightings to a Catalog](from-sightings-to-a-catalog.md) |
| Wall Check | each promoted Object's center; the Occupancy Grid | whether the Object lies on a wall | [From Sightings to a Catalog](from-sightings-to-a-catalog.md) |
| Hit and Miss Votes | Depth Frames; the Catalog | Hit and Miss counts per Object; dropped when Misses outnumber Hits | [From Sightings to a Catalog](from-sightings-to-a-catalog.md) |

While the robot drives, the first, second, third and fifth stages run in
that order after each Key Scan. The Wall Check is not yet applied while
the robot drives.

## References

[1] A. Rosenfeld and J. L. Pfaltz, "Sequential operations in digital
picture processing," *Journal of the ACM* 13(4), 471–494, 1966.

[2] S. Macenski and I. Jambrecic, "SLAM Toolbox: SLAM for the dynamic
world," *Journal of Open Source Software* 6(61), 2783, 2021.

[3] Y. Bar-Shalom and T. E. Fortmann, *Tracking and Data Association*,
Academic Press, 1988.

[4] A. Elfes, "Using occupancy grids for mobile robot perception and
navigation," *Computer* 22(6), 46–57, 1989.
