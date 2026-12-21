#!/usr/bin/env python3
# objects — sightings joined into objects, and the solid ones promoted
# Author: Pito Salas and Claude Code
# Version: 5
# Created: 2026-12-20
# Updated: 2026-12-21
# Open Source Under MIT license
"""Label-free discovery, step 3: which sightings are the same thing.

Pure numpy, no ROS; ported from F38's `prototypes/associate.py`, same numbers.

1. Each sighting, in time order, joins the nearest object whose centre is
   within that object's gate; otherwise it starts a new object. The centre
   is the mean of the object's sightings.
2. Two objects closer than the smaller one's gate are joined, until no such
   pair is left. With the larger one's gate, a can joined the wall end
   0.3 m behind it.
3. An object is promoted at `min_sightings` sightings from `min_viewpoints`
   viewpoints: noise repeats from one spot, not from two.

The gate is the object's own size, held between `gate_m` and `max_gate_m`:
a fixed small gate splits a 0.3 m box seen from different sides, and the
upper limit keeps a wall from taking in what stands beside it. "Nearest" is
measured in gates: each distance is divided by that object's gate, so
closeness is judged against the object's size. Of a large object and a
small one at similar distances, the large one takes the sighting.

Two sightings are different viewpoints when the robot stood at least
`viewpoint_distance_m` apart, or looked from directions at least
`viewpoint_angle_deg` apart, seen from the object.

Positions are (x, y) in metres in `map`.

Every object keeps the id it was made with; a join keeps the first
object's id. The catalogue records each decision (`Decision`) as it is
made, for the node to report.
"""

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class AssociationTuning:
    """The numbers association depends on."""

    # The gate's limits.
    gate_m: float = 0.20
    max_gate_m: float = 0.40
    # Promotion: this many sightings from this many viewpoints.
    min_sightings: int = 5
    min_viewpoints: int = 2
    # What makes two viewpoints different.
    viewpoint_distance_m: float = 0.5
    viewpoint_angle_deg: float = 30.0


@dataclass(frozen=True, eq=False)
class Sighting:
    """One candidate from one frame, placed on the map."""

    stamp_s: float
    # Where the candidate is, and where the robot was: (x, y) in `map`.
    map_xy_m: np.ndarray
    robot_xy_m: np.ndarray
    # The candidate's largest dimension and its height.
    size_m: float
    height_m: float


@dataclass(frozen=True)
class Decision:
    """One thing the catalogue decided, for telemetry."""

    # "new", "joined", "promoted"; H1 adds "dropped" and "restored"; the
    # map adds "wall", "unknown", and "cleared" when it no longer rules one out.
    kind: str
    object_id: int
    # For "joined": the id of the object taken in.
    other_id: int | None = None


@dataclass(eq=False)
class TrackedObject:
    """A group of sightings taken to be one thing."""

    object_id: int
    sightings: list[Sighting] = field(default_factory=list)
    # Sum of the sightings' positions, so the centre is cheap to keep current.
    xy_sum_m: np.ndarray = field(default_factory=lambda: np.zeros(2))
    viewpoint_count: int = 0
    is_promoted: bool = False
    # H1: depth frames that saw the object (hits), and that saw through
    # its place (misses).
    hit_frames: int = 0
    miss_frames: int = 0
    # "wall" or "unknown" while the lidar map rules the object out.
    structure: str | None = None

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

    def add(self, sighting: Sighting) -> None:
        self.sightings.append(sighting)
        self.xy_sum_m = self.xy_sum_m + sighting.map_xy_m


def count_viewpoints(tracked: TrackedObject, tuning: AssociationTuning) -> int:
    """How many different viewpoints an object was seen from, at least 1.

    Each sighting is a new viewpoint only if it differs, by distance or by
    direction, from every viewpoint kept so far.
    """
    kept_xy_m = []
    kept_bearing_rad = []
    for sighting in tracked.sightings:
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


class ObjectCatalogue:
    """Every object so far; sightings are added as they are placed."""

    def __init__(self, tuning: AssociationTuning):
        self.tuning = tuning
        self.objects: list[TrackedObject] = []
        self.decisions: list[Decision] = []
        self.next_id = 0

    def add(self, sighting: Sighting) -> None:
        """Join the sighting to the nearest object in gates, or start one."""
        nearest = None
        # Distance as a fraction of the object's gate; 1 is the gate itself.
        nearest_gates = 1.0
        for tracked in self.objects:
            distance_m = float(np.linalg.norm(tracked.xy_m - sighting.map_xy_m))
            gates = distance_m / gate_for(tracked, self.tuning)
            if gates <= nearest_gates:
                nearest, nearest_gates = tracked, gates
        if nearest is None:
            nearest = TrackedObject(self.next_id)
            self.next_id += 1
            self.objects.append(nearest)
            self.decisions.append(Decision("new", nearest.object_id))
        nearest.add(sighting)

    def overlapping_pair(self) -> tuple[int, int] | None:
        """Indices of the first two objects closer than the smaller one's gate."""
        for i, kept in enumerate(self.objects):
            for j in range(i + 1, len(self.objects)):
                absorbed = self.objects[j]
                limit_m = min(
                    gate_for(kept, self.tuning), gate_for(absorbed, self.tuning)
                )
                if np.linalg.norm(kept.xy_m - absorbed.xy_m) <= limit_m:
                    return i, j
        return None

    def settle(self) -> None:
        """Join overlapping objects, then mark which are promoted.

        Joining moves a centre and can change a size, so the search starts
        again after each join.
        """
        while (pair := self.overlapping_pair()) is not None:
            kept, absorbed = self.objects[pair[0]], self.objects.pop(pair[1])
            for sighting in absorbed.sightings:
                kept.add(sighting)
            kept.hit_frames += absorbed.hit_frames
            kept.miss_frames += absorbed.miss_frames
            kept.sightings.sort(key=lambda s: s.stamp_s)
            self.decisions.append(
                Decision("joined", kept.object_id, absorbed.object_id)
            )
        for tracked in self.objects:
            was_promoted = tracked.is_promoted
            tracked.viewpoint_count = count_viewpoints(tracked, self.tuning)
            tracked.is_promoted = (
                len(tracked.sightings) >= self.tuning.min_sightings
                and tracked.viewpoint_count >= self.tuning.min_viewpoints
            )
            if tracked.is_promoted and not was_promoted:
                self.decisions.append(Decision("promoted", tracked.object_id))
