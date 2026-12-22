#!/usr/bin/env python3
# test_discovery_parts — the map verdict, the saved medians, and the message
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-21
# Updated: 2026-12-22
"""Unit tests for the pieces of label-free discovery changed in TF39.4:
`StructureMap.verdict`, the medians `TrackedObject` keeps until a sighting
is added, `ObjectCatalogue.settle` counting only objects with new
sightings, and the conversions in `discovery_messages`."""

import numpy as np
from dome_semantic_msgs.msg import DiscoveredObject

from dome_semantic.discovery.objects import (
    AssociationTuning,
    ObjectCatalogue,
    Sighting,
    TrackedObject,
)
from dome_semantic.discovery.structure import StructureMap, StructureTuning
from dome_semantic.discovery_messages import object_markers, object_message, time_msg
from dome_semantic.model_service.wire import Naming

# 1 m square at 10 cm, origin (0, 0): a 0.6 m wall along row 2, a 0.2 m
# stub at row 7, and an unknown cell at (5, 5).
VALUES = np.zeros((10, 10), dtype=np.int8)
VALUES[2, 1:7] = 100
VALUES[7, 1:3] = 100
VALUES[5, 5] = -1
MAP = StructureMap.from_grid(VALUES, 0.1, (0.0, 0.0))


def verdict(x_m: float, y_m: float) -> str | None:
    return MAP.verdict(np.array([x_m, y_m]), StructureTuning())


def test_verdict_by_place():
    assert verdict(0.35, 0.25) == "wall"
    assert verdict(0.15, 0.75) is None  # the stub is shorter than 0.40 m
    assert verdict(0.55, 0.55) == "unknown"
    assert verdict(0.85, 0.55) is None
    assert verdict(1.5, 0.5) == "unknown"  # off the grid
    assert verdict(-0.1, 0.5) == "unknown"


def test_occupied_threshold():
    values = np.array([[64, 65], [0, -1]], dtype=np.int8)
    grid = StructureMap.from_grid(values, 1.0, (0.0, 0.0))
    assert grid.piece_length_m.tolist() == [1.0]
    assert grid.is_unknown.tolist() == [[False, False], [False, True]]


def sighting(stamp_s: float, xy_m, robot_xy_m, size_m: float) -> Sighting:
    return Sighting(stamp_s, np.array(xy_m), np.array(robot_xy_m), size_m, 0.2)


def test_size_follows_new_sightings():
    tracked = TrackedObject(0)
    tracked.add(sighting(0.0, [1.0, 0.0], [0.0, 0.0], 0.1))
    assert tracked.size_m == 0.1
    tracked.add(sighting(1.0, [1.0, 0.0], [0.0, 0.0], 0.3))
    tracked.add(sighting(2.0, [1.0, 0.0], [0.0, 0.0], 0.3))
    assert tracked.size_m == 0.3


def test_settle_promotes_when_a_second_viewpoint_arrives():
    tuning = AssociationTuning()
    catalogue = ObjectCatalogue(tuning)
    for k in range(tuning.min_sightings):
        catalogue.add(sighting(k, [1.0, 0.0], [0.0, 0.0], 0.1))
    catalogue.settle()
    (tracked,) = catalogue.objects
    assert not tracked.is_promoted
    catalogue.settle()
    assert tracked.viewpoint_count == 1
    catalogue.add(sighting(9.0, [1.0, 0.0], [0.0, 1.0], 0.1))
    catalogue.settle()
    assert tracked.viewpoint_count == 2
    assert tracked.is_promoted


def test_time_msg_splits_seconds():
    stamp = time_msg(12.25)
    assert (stamp.sec, stamp.nanosec) == (12, 250_000_000)


def promoted_object() -> TrackedObject:
    tracked = TrackedObject(4)
    tracked.add(sighting(10.0, [1.0, 2.0], [0.0, 0.0], 0.1))
    tracked.add(sighting(11.5, [1.2, 2.2], [0.0, 1.0], 0.1))
    tracked.is_promoted, tracked.viewpoint_count = True, 2
    tracked.hit_frames, tracked.miss_frames = 7, 1
    return tracked


def test_object_message_carries_status_place_and_times():
    tracked = promoted_object()
    message = object_message(tracked)
    assert message.status == DiscoveredObject.STATUS_PROMOTED
    assert (message.center.x, message.center.y) == (1.1, 2.1)
    assert message.sighting_count == 2
    assert (message.first_seen.sec, message.last_seen.sec) == (10, 11)
    tracked.structure = "wall"
    assert object_message(tracked).status == DiscoveredObject.STATUS_WALL


def test_a_name_goes_out_with_the_object_and_its_label():
    tracked = promoted_object()
    can = Naming("can", "A soda can.", None, "")
    message = object_message(tracked, can)
    assert (message.name, message.description) == ("can", "A soda can.")
    assert object_message(tracked).name == ""
    _, label = object_markers(tracked, time_msg(0.0), can)
    assert "can" in label.text.split()


def test_only_non_candidates_get_a_label():
    tracked = promoted_object()
    assert len(object_markers(tracked, time_msg(0.0))) == 2
    tracked.is_promoted = False
    assert len(object_markers(tracked, time_msg(0.0))) == 1
