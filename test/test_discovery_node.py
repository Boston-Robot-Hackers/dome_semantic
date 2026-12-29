#!/usr/bin/env python3
# test_discovery_node — the discovery node starts, with naming off and on
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-22
# Updated: 2026-12-29
# Open Source Under MIT license
"""Naming sends pictures out of the house, so it must be off, and the colour
picture not even read, unless a model server is named.

The object list is saved once more at shutdown; that test runs `main` with
`rclpy` and the node faked, so it starts no node."""

import json
from types import SimpleNamespace

import pytest
import rclpy

from dome_semantic.discovery.record.run_record import RunRecord
from dome_semantic.ros import discovery_node
from dome_semantic.ros.discovery_node import COLOUR_TOPIC, DiscoveryNode


@pytest.fixture
def started():
    """Starts one node with the given ROS arguments; destroyed afterwards."""
    nodes = []

    def start(*ros_args: str) -> DiscoveryNode:
        rclpy.init(args=["--ros-args", *ros_args])
        nodes.append(DiscoveryNode())
        return nodes[0]

    yield start
    for node in nodes:
        node.destroy_node()
    rclpy.shutdown()


def reads_colour(node: DiscoveryNode) -> bool:
    return COLOUR_TOPIC in [
        subscription.topic_name for subscription in node.subscriptions
    ]


def test_naming_is_off_unless_a_server_is_named(started):
    node = started()
    assert node.namer is None


def test_no_colour_image_is_read_with_naming_and_the_filter_off(started):
    node = started("-p", "object_filter:=false")
    assert not reads_colour(node)


def test_naming_reads_the_colour_picture_and_asks_that_server(started):
    node = started("-p", "model_server_url:=http://127.0.0.1:1")
    assert node.namer.client.base_url == "http://127.0.0.1:1"
    assert reads_colour(node)


def run_main_until_interrupted(monkeypatch, record, pipeline) -> None:
    """Run `main` as it goes on Ctrl-C, with the node holding these."""

    class InterruptedNode:
        def __init__(self):
            self.record, self.pipeline, self.namer = record, pipeline, None

        def __getattr__(self, name):
            return getattr(DiscoveryNode, name).__get__(self)

        def destroy_node(self):
            pass

    def interrupt(node):
        raise KeyboardInterrupt

    fake_rclpy = SimpleNamespace(init=lambda: None, spin=interrupt, ok=lambda: False)
    monkeypatch.setattr(discovery_node, "rclpy", fake_rclpy)
    monkeypatch.setattr(discovery_node, "DiscoveryNode", InterruptedNode)
    monkeypatch.setattr(discovery_node.os, "nice", lambda niceness: None)
    monkeypatch.setattr(discovery_node, "threadpool_limits", lambda **limits: None)
    discovery_node.main()


@pytest.mark.parametrize("has_chain", [True, False])
def test_shutdown_saves_the_object_list_once_discovery_has_started(
    monkeypatch, tmp_path, has_chain
):
    pipeline = SimpleNamespace(objects=[]) if has_chain else None
    run_main_until_interrupted(monkeypatch, RunRecord(tmp_path), pipeline)
    saved = tmp_path / "objects.json"
    assert saved.exists() == has_chain
    if has_chain:
        assert json.loads(saved.read_text()) == {"objects": []}
