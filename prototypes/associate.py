#!/usr/bin/env python3
# associate — joins per-frame sightings into objects, and promotes the solid ones
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-18
# Updated: 2026-12-18
# Open Source Under MIT license
"""Association and promotion for F38: from sightings to objects.

Pure numpy, no ROS. The proposer says "something is here" once per frame,
with no memory. This module decides which of those sightings are the same
thing, and which things have been seen well enough to be called objects.

How it works
------------
1. Sightings are taken in time order. Each one joins the nearest existing
   object if that object's centre is within the object's gate; otherwise it
   starts a new object. An object's centre is the mean of its sightings so
   far.
2. When all sightings are placed, two objects whose centres are closer than
   the smaller one's gate are joined, until no such pair is left.
3. An object is *promoted* when it has at
   least `min_sightings` sightings from at least `min_viewpoints` different
   viewpoints. One glimpse, or many glimpses from one spot, is not enough:
   depth noise and odd reflections repeat from one spot but not from two.

What a viewpoint is
-------------------
Where the robot stood when it saw the thing. Two sightings count as
different viewpoints when the robot's positions are at least
`viewpoint_distance_m` apart, or the directions from the object to the
robot differ by at least `viewpoint_angle_deg`.

The gate grows with the object
------------------------------
An object's gate is its own size, held between `gate_m` and `max_gate_m`.
A fixed gate smaller than the object cannot hold it together: each side of
a 0.3 m box, seen from a different direction, lands more than 0.2 m from
the last. "Nearest" is measured in gates, so a small object next to a large
one is not outbid by distance alone. The upper limit keeps a wall or a
piece of furniture from taking in the things that stand beside it.

The joining step uses the *smaller* object's gate. With the larger one's, a
can joined the wall end 0.3 m behind it.

Geometry only
-------------
Nothing here looks at colour or shape. Two things closer together than the
gate are one object to it. The design adds appearance later, once an
embedding exists; this is the geometric half.

Positions are (x, y) in metres in the `map` frame throughout.
"""

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class AssociationTuning:
    """The numbers association depends on. Starting values from the design."""

    # The smallest gate: a sighting joins an object whose centre is within
    # this distance, whatever the object's size. Too wide merges neighbours;
    # too narrow splits one object in two when the robot's pose is off.
    gate_m: float = 0.20
    # The largest gate, for objects bigger than this.
    max_gate_m: float = 0.40
    # Promotion: at least this many sightings...
    min_sightings: int = 5
    # ...from at least this many different viewpoints.
    min_viewpoints: int = 2
    # Two robot positions this far apart are different viewpoints.
    viewpoint_distance_m: float = 0.5
    # So are two directions of view this far apart, seen from the object.
    viewpoint_angle_deg: float = 30.0


@dataclass(frozen=True)
class Sighting:
    """One candidate from one frame, placed on the map."""

    # When the frame was taken, seconds since 1970.
    stamp_s: float
    # Where the candidate is: (x, y) in `map`.
    map_xy_m: np.ndarray
    # Where the robot was when it saw it: (x, y) in `map`.
    robot_xy_m: np.ndarray
    # The candidate's largest dimension and its height, from the proposer.
    size_m: float
    height_m: float


@dataclass
class TrackedObject:
    """A group of sightings taken to be one thing."""

    sightings: list = field(default_factory=list)
    # Sum of the sightings' positions, so the centre is cheap to keep current.
    xy_sum_m: np.ndarray = field(default_factory=lambda: np.zeros(2))
    # Filled in by `associate` at the end.
    viewpoint_count: int = 0
    is_promoted: bool = False

    @property
    def xy_m(self) -> np.ndarray:
        """The object's centre: the mean position of its sightings."""
        return self.xy_sum_m / len(self.sightings)

    @property
    def size_m(self) -> float:
        """The median of the sightings' sizes: robust to a few merged ones."""
        return float(np.median([s.size_m for s in self.sightings]))

    @property
    def height_m(self) -> float:
        return float(np.median([s.height_m for s in self.sightings]))

    @property
    def spread_m(self) -> float:
        """How tightly the sightings agree: RMS distance from the centre."""
        offsets = np.array([s.map_xy_m for s in self.sightings]) - self.xy_m
        return float(np.sqrt((offsets**2).sum(axis=1).mean()))

    def add(self, sighting: Sighting) -> None:
        self.sightings.append(sighting)
        self.xy_sum_m = self.xy_sum_m + sighting.map_xy_m


def count_viewpoints(tracked: TrackedObject, tuning: AssociationTuning) -> int:
    """How many different viewpoints an object was seen from.

    In: an object with its sightings, and the tuning's two viewpoint limits.
    Out: the number of viewpoints, at least 1.

    The first sighting is a viewpoint. Each later one is a new viewpoint
    only if it differs from every viewpoint kept so far, by distance or by
    direction. So ten sightings from one spot count once.
    """
    kept_xy_m = []
    kept_bearing_rad = []
    for sighting in tracked.sightings:
        # Direction from the object to the robot, as an angle on the map.
        to_robot = sighting.robot_xy_m - tracked.xy_m
        bearing_rad = np.arctan2(to_robot[1], to_robot[0])
        is_new = True
        for xy_m, kept_rad in zip(kept_xy_m, kept_bearing_rad, strict=True):
            turn_rad = abs((bearing_rad - kept_rad + np.pi) % (2 * np.pi) - np.pi)
            is_far = np.linalg.norm(sighting.robot_xy_m - xy_m) >= (
                tuning.viewpoint_distance_m
            )
            is_turned = np.degrees(turn_rad) >= tuning.viewpoint_angle_deg
            if not (is_far or is_turned):
                is_new = False
                break
        if is_new:
            kept_xy_m.append(sighting.robot_xy_m)
            kept_bearing_rad.append(bearing_rad)
    return len(kept_xy_m)


def gate_for(tracked: TrackedObject, tuning: AssociationTuning) -> float:
    """An object's gate in metres: its size, held within the tuning's limits."""
    return min(tuning.max_gate_m, max(tuning.gate_m, tracked.size_m))


def find_overlapping_pair(objects: list[TrackedObject], tuning: AssociationTuning):
    """The first two objects closer together than the smaller one's gate.

    Out: the pair as (kept, absorbed), or None when no two overlap.
    """
    for i, kept in enumerate(objects):
        for absorbed in objects[i + 1 :]:
            limit_m = min(gate_for(kept, tuning), gate_for(absorbed, tuning))
            if np.linalg.norm(kept.xy_m - absorbed.xy_m) <= limit_m:
                return kept, absorbed
    return None


def join_overlapping(objects: list[TrackedObject], tuning: AssociationTuning) -> None:
    """Join overlapping objects in place, until no two overlap.

    Joining moves a centre and can change a size, so the search starts
    again after each join.
    """
    while (pair := find_overlapping_pair(objects, tuning)) is not None:
        kept, absorbed = pair
        for sighting in absorbed.sightings:
            kept.add(sighting)
        kept.sightings.sort(key=lambda s: s.stamp_s)
        objects.remove(absorbed)


def associate(
    sightings: list[Sighting], tuning: AssociationTuning
) -> list[TrackedObject]:
    """Group sightings into objects and mark the promoted ones.

    In:
      sightings  every candidate of a run, already placed on the map, in any
                 order; they are sorted by time here.
      tuning     the gate's limits and the promotion rule.
    Out: every object, promoted or not, each with `viewpoint_count` and
    `is_promoted` set. Unpromoted ones are kept so a caller can see what was
    turned down.
    """
    objects: list[TrackedObject] = []
    for sighting in sorted(sightings, key=lambda s: s.stamp_s):
        nearest = None
        # Distance as a fraction of the object's gate; 1 is the gate itself.
        nearest_gates = 1.0
        for tracked in objects:
            distance_m = float(np.linalg.norm(tracked.xy_m - sighting.map_xy_m))
            gates = distance_m / gate_for(tracked, tuning)
            if gates <= nearest_gates:
                nearest, nearest_gates = tracked, gates
        if nearest is None:
            nearest = TrackedObject()
            objects.append(nearest)
        nearest.add(sighting)
    join_overlapping(objects, tuning)
    for tracked in objects:
        tracked.viewpoint_count = count_viewpoints(tracked, tuning)
        tracked.is_promoted = (
            len(tracked.sightings) >= tuning.min_sightings
            and tracked.viewpoint_count >= tuning.min_viewpoints
        )
    return objects
