#!/usr/bin/env python3
# test_see_through — the see-through verdict with a capped number of readings
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license
"""A window larger than `max_readings` is sampled evenly, and gives the
verdict the whole window gives."""

from dataclasses import replace

import numpy as np
import pytest

from dome_semantic.discovery.catalogue.see_through import (
    Cylinder,
    DepthView,
    FrameVerdict,
    SeeThroughTuning,
    frame_verdict,
    pixel_points_in_map,
    window_px,
)
from dome_semantic.discovery.frame.proposer import Intrinsics

# The camera 0.15 m up at the origin of `map`, looking along x.
CAMERA_IN_MAP = np.array(
    [
        [0.0, 0.0, 1.0, 0.0],
        [-1.0, 0.0, 0.0, 0.0],
        [0.0, -1.0, 0.0, 0.15],
        [0.0, 0.0, 0.0, 1.0],
    ]
)
LENS = Intrinsics(fx_px=450.0, fy_px=450.0, cx_px=320.0, cy_px=180.0)
# 1 m ahead: its window is about 180 by 117 pixels.
CYLINDER = Cylinder(np.array([1.0, 0.0]), 0.2, 0.3)
TUNING = SeeThroughTuning()


def view_at(depth_m: float) -> DepthView:
    depth_mm = np.full((360, 640), int(depth_m * 1000), dtype=np.uint16)
    return DepthView(depth_mm, LENS, CAMERA_IN_MAP, np.linalg.inv(CAMERA_IN_MAP))


def test_a_large_window_is_sampled_over_its_whole_height():
    view = view_at(1.0)
    block = window_px(CYLINDER, view, TUNING)[:4]
    _, all_points = pixel_points_in_map(view, block, 10**9)
    _, points = pixel_points_in_map(view, block, TUNING.max_readings)
    assert len(all_points) > 10 * TUNING.max_readings
    assert TUNING.max_readings / 2 < len(points) <= TUNING.max_readings
    assert points[:, 2].min() == pytest.approx(all_points[:, 2].min(), abs=0.01)
    assert points[:, 2].max() == pytest.approx(all_points[:, 2].max(), abs=0.01)


def test_a_window_within_the_cap_keeps_every_reading():
    view = view_at(1.0)
    _, points = pixel_points_in_map(view, (100, 110, 300, 320), TUNING.max_readings)
    assert len(points) == 200


@pytest.mark.parametrize(
    ("depth_m", "expected"),
    [(1.0, FrameVerdict.HIT), (1.8, FrameVerdict.MISS), (0.5, FrameVerdict.BLOCKED)],
)
def test_the_sampled_window_gives_the_whole_window_verdict(depth_m, expected):
    view = view_at(depth_m)
    uncapped = replace(TUNING, max_readings=10**9)
    assert frame_verdict(CYLINDER, view, TUNING) is expected
    assert frame_verdict(CYLINDER, view, uncapped) is expected
