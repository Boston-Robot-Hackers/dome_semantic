#!/usr/bin/env python3
# test_discovery_node_classifier — what the node turns on with a classifier
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-29
# Updated: 2026-12-30
# Open Source Under MIT license
"""`DiscoveryNode`'s use of the object classifier (F43). Its methods are run
on a stand-in for the node, so no node is started and `rclpy` not
initialised."""

from collections import Counter
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import Transform

from dome_semantic.discovery.frame.object_filter import (
    ACCEPTED,
    REJECTED,
    ClassifierUnavailable,
    ObjectFilter,
    Verdict,
)
from dome_semantic.discovery.pipeline import LiveTuning
from dome_semantic.ros import discovery_node
from dome_semantic.ros.discovery_node import DiscoveryNode


class FakeLogger:
    def __init__(self):
        self.lines: dict[str, list[str]] = {"info": [], "warning": [], "debug": []}

    def info(self, line):
        self.lines["info"].append(line)

    def warning(self, line):
        self.lines["warning"].append(line)

    def debug(self, line):
        self.lines["debug"].append(line)


class StandInNode:
    """What the methods under test use of a `DiscoveryNode`."""

    def __init__(self, parameters: dict, has_namer: bool):
        self.parameters = parameters
        self.namer = SimpleNamespace(by_score=False) if has_namer else None
        self.object_filter = None
        self.colour_subscriptions = 0
        self.logger = FakeLogger()

    def declare_parameter(self, name, default):
        return SimpleNamespace(value=self.parameters.get(name, default))

    def subscribe_colour(self):
        self.colour_subscriptions += 1

    def get_logger(self):
        return self.logger


@pytest.fixture
def judge(monkeypatch):
    """A classifier that loads."""
    loaded = object()
    monkeypatch.setattr(discovery_node, "load_judge", lambda path: loaded)
    return loaded


def started(has_namer: bool = True, **parameters) -> StandInNode:
    node = StandInNode(parameters, has_namer)
    DiscoveryNode.start_judging(node)
    return node


def test_a_classifier_that_cannot_load_leaves_the_filter_and_views_off(tmp_path):
    node = started(classifier_path=str(tmp_path / "none.onnx"))
    assert node.object_filter is None
    assert not node.namer.by_score
    assert node.colour_subscriptions == 0
    assert len(node.logger.lines["warning"]) == 1


def test_by_default_the_node_filters_and_chooses_views_by_score(judge):
    node = started()
    assert node.object_filter.judge is judge
    assert node.object_filter.is_filtering
    assert node.namer.by_score
    # Naming has subscribed to the colour image already.
    assert node.colour_subscriptions == 0


@pytest.mark.parametrize(
    ("has_namer", "wants_filter", "wants_views", "filtering", "by_score"),
    [
        (False, True, True, True, None),
        (True, True, False, True, False),
        (True, False, True, False, True),
        (True, False, False, None, False),
        (False, False, True, None, None),
    ],
)
def test_the_two_switches(
    judge, has_namer, wants_filter, wants_views, filtering, by_score
):
    """`filtering` None: no filter object at all, so nothing is judged."""
    node = started(has_namer, object_filter=wants_filter, classifier_views=wants_views)
    made = node.object_filter
    assert (None if made is None else made.is_filtering) == filtering
    assert (None if node.namer is None else node.namer.by_score) == by_score
    assert node.colour_subscriptions == int(made is not None and not has_namer)


def test_no_classifier_is_loaded_with_both_switches_off(monkeypatch):
    def refuse(path):
        raise ClassifierUnavailable("must not be asked")

    monkeypatch.setattr(discovery_node, "load_judge", refuse)
    node = started(object_filter=False, classifier_views=False)
    assert node.logger.lines["warning"] == []


@pytest.mark.parametrize(
    ("is_filtering", "used", "no_colour", "warnings"),
    [(True, 4, 4, 1), (True, 4, 3, 0), (True, 0, 0, 0), (False, 4, 4, 0)],
)
def test_a_filtering_node_warns_once_of_a_period_with_no_colour(
    is_filtering, used, no_colour, warnings
):
    node = StandInNode({}, has_namer=False)
    node.object_filter = ObjectFilter(None, is_filtering)
    node.has_warned_no_colour = False
    node.counts = Counter(frame_used=used, frame_no_colour=no_colour)
    for _ in range(2):
        DiscoveryNode.warn_if_no_colour(node)
    assert len(node.logger.lines["warning"]) == warnings


def test_a_frames_verdicts_are_counted_kept_and_timed():
    verdicts = [
        Verdict(1.0, 1.0, 0.0, 1.0, kind, 0.5)
        for kind in (ACCEPTED, REJECTED, REJECTED)
    ]
    kept = []
    node = StandInNode({}, has_namer=False)
    node.pipeline = SimpleNamespace(take_verdicts=lambda: verdicts)
    node.counts, node.timings_ms = Counter(), {}
    node.record = SimpleNamespace(save_verdicts=kept.extend)
    node.object_filter = SimpleNamespace(last_ms={"judge": 12.0})
    DiscoveryNode.log_verdicts(node)
    assert node.counts == {f"judged_{ACCEPTED}": 1, f"judged_{REJECTED}": 2}
    assert kept == verdicts
    assert node.timings_ms == {"judge": [12.0]}


@pytest.mark.parametrize("has_namer", [True, False])
def test_the_pipeline_cuts_naming_crops_only_when_there_is_a_namer(has_namer):
    upright = Transform()
    upright.rotation.w = 1.0
    node = StandInNode({}, has_namer)
    node.tf_buffer = SimpleNamespace(
        lookup_transform=lambda *args: SimpleNamespace(transform=upright)
    )
    node.tuning = LiveTuning()
    node.structure_map = None
    assert DiscoveryNode.start_pipeline(node, 0.0)
    assert node.pipeline.is_cropping == has_namer
