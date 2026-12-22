#!/usr/bin/env python3
# test_discovery_node — the discovery node starts, with naming off and on
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-22
# Updated: 2026-12-22
# Open Source Under MIT license
"""Naming sends pictures out of the house, so it must be off, and the colour
picture not even read, unless a model server is named."""

import pytest
import rclpy

from dome_semantic.discovery_node import COLOUR_TOPIC, DiscoveryNode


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
    assert not reads_colour(node)


def test_naming_reads_the_colour_picture_and_asks_that_server(started):
    node = started("-p", "model_server_url:=http://127.0.0.1:1")
    assert node.namer.client.base_url == "http://127.0.0.1:1"
    assert reads_colour(node)
