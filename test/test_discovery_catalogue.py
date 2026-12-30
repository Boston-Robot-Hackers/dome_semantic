#!/usr/bin/env python3
# test_discovery_catalogue — placing sightings on the map, and grouping them
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-30
# Updated: 2026-12-30
# Open Source Under MIT license
"""`placement`: a held sighting is placed with slam's correction at its own
time, once a key scan follows it. `objects`: which sightings are one object,
which are two, and when two objects are joined. `see_through.is_dropped`."""

import math

import numpy as np
import pytest

from dome_semantic.discovery.catalogue.objects import (
    AssociationTuning,
    ObjectCatalogue,
    Sighting,
)
from dome_semantic.discovery.catalogue.placement import (
    CorrectionTrack,
    HeldSighting,
    KeyScan,
    place_ready,
    planar_matrix,
)
from dome_semantic.discovery.catalogue.see_through import is_dropped

TUNING = AssociationTuning()


def seen_at(x_m: float, stamp_s: float = 0.0, size_m: float = 0.1) -> Sighting:
    """A sighting on the x axis, seen from the origin."""
    return Sighting(stamp_s, np.array([x_m, 0.0]), np.zeros(2), size_m, 0.1)


def catalogue_of(*sightings: Sighting) -> ObjectCatalogue:
    catalogue = ObjectCatalogue(TUNING)
    for sighting in sightings:
        catalogue.add(sighting)
    return catalogue


def held_at(stamp_s: float, in_base_xy_m=(1.0, 0.0)) -> HeldSighting:
    """A candidate 1 m ahead of a robot whose odometry says it is at the origin."""
    return HeldSighting(
        stamp_s, planar_matrix(0.0, 0.0, 0.0), np.array(in_base_xy_m), 0.1, 0.1
    )


def test_sightings_within_the_gate_are_one_object_and_beyond_it_another():
    catalogue = catalogue_of(
        seen_at(1.0), seen_at(1.0 + TUNING.gate_m - 0.02), seen_at(2.0)
    )
    assert [len(tracked.sightings) for tracked in catalogue.objects] == [2, 1]
    assert [d.kind for d in catalogue.decisions] == ["new", "new"]


def test_two_things_apart_stay_two_when_settled():
    catalogue = catalogue_of(*[seen_at(x_m) for x_m in (1.0, 1.5) * 3])
    catalogue.settle()
    assert [len(tracked.sightings) for tracked in catalogue.objects] == [3, 3]
    assert "joined" not in [d.kind for d in catalogue.decisions]


def test_a_sighting_goes_to_the_nearer_of_two_objects():
    catalogue = catalogue_of(seen_at(1.0), seen_at(1.3), seen_at(1.2))
    first, second = catalogue.objects
    assert (len(first.sightings), len(second.sightings)) == (1, 2)


def test_a_larger_object_has_a_wider_gate_up_to_the_limit():
    reach_m = 0.3
    small = catalogue_of(seen_at(1.0, size_m=0.1), seen_at(1.0 + reach_m))
    large = catalogue_of(seen_at(1.0, size_m=0.35), seen_at(1.0 + reach_m))
    assert (len(small.objects), len(large.objects)) == (2, 1)
    huge = catalogue_of(
        seen_at(1.0, size_m=1.0), seen_at(1.0 + TUNING.max_gate_m + 0.05)
    )
    assert len(huge.objects) == 2


def test_objects_that_grow_together_are_joined_with_their_votes():
    catalogue = catalogue_of(seen_at(1.0, stamp_s=1.0), seen_at(1.25, stamp_s=2.0))
    first, second = catalogue.objects
    first.hit_frames, first.miss_frames = 3, 1
    second.hit_frames, second.miss_frames = 2, 4
    catalogue.settle()
    assert len(catalogue.objects) == 2
    # Nearer the first, and pulls its centre to within a gate of the second.
    catalogue.add(seen_at(1.11, stamp_s=0.5))
    catalogue.decisions.clear()
    catalogue.settle()
    [joined] = catalogue.objects
    assert joined.object_id == first.object_id
    assert [s.stamp_s for s in joined.sightings] == [0.5, 1.0, 2.0]
    assert (joined.hit_frames, joined.miss_frames) == (5, 5)
    [decision] = catalogue.decisions
    assert (decision.kind, decision.object_id, decision.other_id) == (
        "joined",
        first.object_id,
        second.object_id,
    )


def test_five_sightings_from_one_place_are_not_promoted():
    catalogue = catalogue_of(*[seen_at(1.0, stamp_s=k) for k in range(5)])
    catalogue.settle()
    [tracked] = catalogue.objects
    assert (tracked.viewpoint_count, tracked.is_promoted) == (1, False)


def test_an_object_is_dropped_only_when_misses_outnumber_hits():
    assert not is_dropped(hit_frames=0, miss_frames=0)
    assert not is_dropped(hit_frames=3, miss_frames=3)
    assert is_dropped(hit_frames=3, miss_frames=4)


def test_a_sighting_waits_for_a_key_scan_no_earlier_than_itself():
    track = CorrectionTrack(0.0)
    held = [held_at(1.0), held_at(3.0)]
    placed, waiting = place_ready(held, track)
    assert (placed, len(waiting)) == ([], 2)
    track.add(KeyScan(2.0, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
    placed, waiting = place_ready(held, track)
    assert [s.stamp_s for s in placed] == [1.0]
    assert [h.stamp_s for h in waiting] == [3.0]


def test_a_sighting_is_placed_with_the_correction_at_its_own_time():
    # slam finds the robot 0.2 m to the left of where odometry has it at 2 s.
    track = CorrectionTrack(0.0)
    track.add(KeyScan(2.0, (0.0, 0.0, 0.0), (0.0, 0.2, 0.0)))
    placed, _ = place_ready([held_at(1.0), held_at(2.0)], track)
    half, whole = placed
    assert half.map_xy_m == pytest.approx([1.0, 0.1])
    assert half.robot_xy_m == pytest.approx([0.0, 0.1])
    assert whole.map_xy_m == pytest.approx([1.0, 0.2])


def test_a_correction_that_turns_the_robot_turns_what_it_saw():
    track = CorrectionTrack(0.0)
    track.add(KeyScan(1.0, (0.0, 0.0, 0.0), (0.0, 0.0, math.pi / 2)))
    [placed], _ = place_ready([held_at(1.0)], track)
    assert placed.map_xy_m == pytest.approx([0.0, 1.0], abs=1e-9)


def test_the_correction_is_slams_pose_over_the_odometry_pose():
    # Odometry and slam agree: wherever the robot is, the correction is zero.
    track = CorrectionTrack(0.0)
    track.add(KeyScan(1.0, (2.0, 1.0, 0.5), (2.0, 1.0, 0.5)))
    assert track.at(1.0) == pytest.approx(np.eye(4), abs=1e-9)


def test_a_held_correction_stays_as_it_was():
    track = CorrectionTrack(0.0)
    track.add(KeyScan(1.0, (0.0, 0.0, 0.0), (0.0, 0.2, 0.0)))
    track.hold(5.0)
    assert track.last_stamp_s == 5.0
    assert track.at(4.0)[:2, 3] == pytest.approx([0.0, 0.2])


def test_key_scans_and_holds_must_move_forward_in_time():
    track = CorrectionTrack(0.0)
    track.add(KeyScan(2.0, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
    with pytest.raises(ValueError):
        track.add(KeyScan(2.0, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
    with pytest.raises(ValueError):
        track.hold(1.0)
