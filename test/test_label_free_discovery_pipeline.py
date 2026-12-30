#!/usr/bin/env python3
# test_label_free_discovery_pipeline — the live discovery pipeline on a synthetic depth stream
# Author: Pito Salas and Claude Code
# Version: 7
# Created: 2026-12-21
# Updated: 2026-12-30
"""TF39.4's test, one level below ROS: a fake robot drives past one small
box on an empty floor, the camera's depth images are rendered by ray
casting, and the pipeline must end with one promoted object at the box.

Also the map's verdicts as the pipeline applies them: an object on a long
wall is ruled out, one in unknown space too, and a later map that no
longer rules it out clears it.

The box is a vertical cylinder, so it looks the same from every side.
"""

import io
from dataclasses import replace

import numpy as np
import pytest
from PIL import Image

from dome_semantic.discovery.catalogue.placement import KeyScan, planar_matrix
from dome_semantic.discovery.catalogue.status import status_of
from dome_semantic.discovery.catalogue.structure import StructureMap
from dome_semantic.discovery.frame.crops import ColourFrame
from dome_semantic.discovery.frame.object_filter import (
    ACCEPTED,
    NO_COLOUR,
    NOT_SHOWN,
    REJECTED,
    ObjectFilter,
)
from dome_semantic.discovery.frame.proposer import (
    Intrinsics,
    ProposerTuning,
    propose,
)
from dome_semantic.discovery.pipeline import (
    LabelFreeDiscoveryPipeline,
    LiveTuning,
)

# The OAK-D Lite's full depth image.
INTRINSICS = Intrinsics(fx_px=457.7, fy_px=457.7, cx_px=320.0, cy_px=180.0)
ROWS, COLS = 360, 640
CAMERA_HEIGHT_M = 0.25
# Optical frame (x right, y down, z ahead) in base_footprint (x ahead, y left,
# z up), level, at the lens height.
CAMERA_IN_BASE = np.array(
    [
        [0.0, 0.0, 1.0, 0.0],
        [-1.0, 0.0, 0.0, 0.0],
        [0.0, -1.0, 0.0, CAMERA_HEIGHT_M],
        [0.0, 0.0, 0.0, 1.0],
    ]
)
BOX_XY_M = np.array([1.2, 0.0])
BOX_RADIUS_M = 0.06
BOX_HEIGHT_M = 0.12
# Two places at least 0.5 m apart, both facing the box: two viewpoints.
ROBOT_POSES = [(0.0, 0.0, 0.0), (0.3, 0.6, float(np.arctan2(-0.6, 0.9)))]
FRAMES_PER_POSE = 3


def render_depth_mm(
    robot_pose: tuple[float, float, float],
    box_xy_m: np.ndarray | None = BOX_XY_M,
    box_height_m: float = BOX_HEIGHT_M,
) -> np.ndarray:
    """The depth image the camera sees from a robot pose: the box, else the
    floor within 3 m, else no reading. With `box_xy_m` None, the floor alone."""
    rows, cols = np.mgrid[0:ROWS, 0:COLS]
    in_camera = np.stack(
        [
            (cols - INTRINSICS.cx_px) / INTRINSICS.fx_px,
            (rows - INTRINSICS.cy_px) / INTRINSICS.fy_px,
            np.ones((ROWS, COLS)),
        ],
        axis=-1,
    )
    # Ray directions in the robot's frame, scaled so that t is the depth.
    ray = in_camera @ CAMERA_IN_BASE[:3, :3].T
    depth_m = np.full((ROWS, COLS), np.inf)
    is_down = ray[..., 2] < 0
    depth_m[is_down] = CAMERA_HEIGHT_M / -ray[..., 2][is_down]
    if box_xy_m is not None:
        box_in_base = np.linalg.inv(planar_matrix(*robot_pose)) @ [*box_xy_m, 0, 1]
        depth_m = np.minimum(depth_m, box_depth_m(ray, box_in_base[:2], box_height_m))
    depth_m[depth_m > 3.0] = 0.0
    return np.round(depth_m * 1000).astype(np.uint16)


def box_depth_m(
    ray: np.ndarray, box_xy_m: np.ndarray, box_height_m: float
) -> np.ndarray:
    """Where each ray first meets the cylinder's side or top, inf if never."""
    to_box = -box_xy_m
    a = ray[..., 0] ** 2 + ray[..., 1] ** 2
    b = 2 * (ray[..., 0] * to_box[0] + ray[..., 1] * to_box[1])
    c = to_box @ to_box - BOX_RADIUS_M**2
    disc = b**2 - 4 * a * c
    with np.errstate(invalid="ignore", divide="ignore"):
        side_t = (-b - np.sqrt(disc)) / (2 * a)
        side_z = CAMERA_HEIGHT_M + side_t * ray[..., 2]
        top_t = (box_height_m - CAMERA_HEIGHT_M) / ray[..., 2]
        top_xy = top_t[..., None] * ray[..., :2] - box_xy_m
    on_side = (disc >= 0) & (side_t > 0) & (side_z >= 0) & (side_z <= box_height_m)
    on_top = (top_t > 0) & (np.hypot(top_xy[..., 0], top_xy[..., 1]) <= BOX_RADIUS_M)
    return np.minimum(
        np.where(on_side, side_t, np.inf), np.where(on_top, top_t, np.inf)
    )


def drive_past_box() -> LabelFreeDiscoveryPipeline:
    """The fake robot's run: frames from each pose, a key scan after each.
    Odometry is exact, so slam's pose equals the odometry pose."""
    pipeline = LabelFreeDiscoveryPipeline(0.0, CAMERA_IN_BASE, LiveTuning())
    stamp_s = 0.0
    for pose in ROBOT_POSES:
        depth_mm = render_depth_mm(pose)
        for _ in range(FRAMES_PER_POSE):
            stamp_s += 0.5
            pipeline.add_frame(stamp_s, planar_matrix(*pose), depth_mm, INTRINSICS)
        stamp_s += 0.5
        pipeline.add_key_scan(KeyScan(stamp_s, pose, pose))
    return pipeline


@pytest.fixture(scope="module")
def driven() -> LabelFreeDiscoveryPipeline:
    return drive_past_box()


def test_one_box_gives_one_promoted_object_at_the_box(driven):
    promoted = [tracked for tracked in driven.objects if tracked.is_promoted]
    assert len(promoted) == 1
    assert np.linalg.norm(promoted[0].xy_m - BOX_XY_M) < BOX_RADIUS_M + 0.03
    assert promoted[0].viewpoint_count == 2
    assert status_of(promoted[0]) == "promoted"


def grid_map(cells: dict[tuple[int, int], int]) -> StructureMap:
    """A 4 m square map of free cells at 5 cm, origin (-1, -2), with the
    given (row, col) cells set to an occupancy value."""
    values = np.zeros((80, 80), dtype=np.int8)
    for (row, col), value in cells.items():
        values[row, col] = value
    return StructureMap.from_grid(values, 0.05, (-1.0, -2.0))


# The box's cell, and a 1 m wall through it, along y. Around the box, in
# the unknown test, a band of 5 rows from one edge of the map to the other:
# its centre lands within a cell or two of it.
BOX_CELL = (40, 44)
WALL = {(row, BOX_CELL[1]): 100 for row in range(30, 50)}


def test_a_wall_under_the_object_rules_it_out_and_a_later_map_clears_it():
    pipeline = drive_past_box()
    pipeline.take_decisions()
    pipeline.set_map(grid_map(WALL))
    (box,) = [tracked for tracked in pipeline.objects if tracked.is_promoted]
    assert status_of(box) == "wall"
    pipeline.set_map(grid_map({}))
    assert status_of(box) == "promoted"
    kinds = [d.kind for d in pipeline.take_decisions() if d.object_id == box.object_id]
    assert kinds == ["wall", "cleared"]


def test_an_object_in_unknown_space_is_ruled_out():
    pipeline = drive_past_box()
    around_box = {
        (BOX_CELL[0] + row, col): -1 for row in range(-2, 3) for col in range(80)
    }
    pipeline.set_map(grid_map(around_box))
    (box,) = [tracked for tracked in pipeline.objects if tracked.is_promoted]
    assert status_of(box) == "unknown"


class RednessJudge:
    """An object if the tile has more red in it than blue."""

    def scores(self, tiles: np.ndarray) -> np.ndarray:
        red = (tiles[..., 0] > 180) & (tiles[..., 2] < 80)
        blue = (tiles[..., 2] > 180) & (tiles[..., 0] < 80)
        return np.where(red.sum(axis=(1, 2)) > blue.sum(axis=(1, 2)), 0.9, 0.1)


def three_patches_mm() -> np.ndarray:
    """Three things 1 m ahead: left of the axis, right of it, and further
    left than the colour picture sees."""
    depth_mm = np.zeros((ROWS, COLS), dtype=np.uint16)
    for left_col in (90, 250, 360):
        depth_mm[190:300, left_col : left_col + 40] = 1000
    return depth_mm


def half_red_frame() -> ColourFrame:
    """A 512 px colour picture, red left of its middle and blue right of it."""
    pixels = np.zeros((512, 512, 3), dtype=np.uint8)
    pixels[:, :256] = (255, 0, 0)
    pixels[:, 256:] = (0, 0, 255)
    jpeg = io.BytesIO()
    Image.fromarray(pixels).save(jpeg, "JPEG", quality=95)
    return ColourFrame(jpeg.getvalue(), Intrinsics(650.0, 650.0, 256.0, 256.0))


def pipeline_after_a_frame(
    object_filter: ObjectFilter | None,
    colour: ColourFrame | None,
    is_cropping: bool = True,
) -> LabelFreeDiscoveryPipeline:
    pipeline = LabelFreeDiscoveryPipeline(
        0.0, CAMERA_IN_BASE, LiveTuning(), object_filter, is_cropping
    )
    pose = planar_matrix(0.0, 0.0, 0.0)
    proposed = pipeline.add_frame(1.0, pose, three_patches_mm(), INTRINSICS, colour)
    assert proposed == 3
    return pipeline


def held_by_side(pipeline: LabelFreeDiscoveryPipeline) -> list:
    """The held sightings from left to right."""
    return sorted(pipeline.held_sightings, key=lambda held: -held.in_base_xy_m[1])


def test_a_filtering_pipeline_holds_only_the_accepted_candidates():
    pipeline = pipeline_after_a_frame(ObjectFilter(RednessJudge()), half_red_frame())
    [held] = pipeline.held_sightings
    assert held.in_base_xy_m[1] > 0  # the red, left one
    assert held.crop.score == pytest.approx(0.9)
    # The depth picture votes on objects whatever was held from it.
    assert len(pipeline.held_views) == 1


def test_a_pipeline_that_is_not_cropping_still_filters_but_cuts_no_crop():
    pipeline = pipeline_after_a_frame(
        ObjectFilter(RednessJudge()), half_red_frame(), is_cropping=False
    )
    [held] = pipeline.held_sightings
    assert held.in_base_xy_m[1] > 0  # the red, left one
    assert held.crop is None
    assert [v.kind for v in pipeline.take_verdicts()].count(ACCEPTED) == 1


def test_without_colour_a_filtering_pipeline_holds_nothing():
    pipeline = pipeline_after_a_frame(ObjectFilter(RednessJudge()), None)
    assert pipeline.held_sightings == []
    assert len(pipeline.held_views) == 1
    assert [v.kind for v in pipeline.take_verdicts()] == [NO_COLOUR] * 3


def test_a_filter_that_is_not_filtering_holds_all_and_scores_them():
    object_filter = ObjectFilter(RednessJudge(), is_filtering=False)
    pipeline = pipeline_after_a_frame(object_filter, half_red_frame())
    unshown, red, blue = held_by_side(pipeline)
    assert unshown.crop is None
    assert red.crop.score == pytest.approx(0.9)
    assert blue.crop.score == pytest.approx(0.1)


def test_with_no_filter_all_are_held_unjudged():
    pipeline = pipeline_after_a_frame(None, half_red_frame())
    _, red, blue = held_by_side(pipeline)
    assert len(pipeline.held_sightings) == 3
    assert (red.crop.score, blue.crop.score) == (None, None)
    assert pipeline.take_verdicts() == []


def test_each_verdict_is_handed_over_once():
    pipeline = pipeline_after_a_frame(ObjectFilter(RednessJudge()), half_red_frame())
    pipeline.add_frame(
        2.0, planar_matrix(0, 0, 0), three_patches_mm(), INTRINSICS, half_red_frame()
    )
    verdicts = pipeline.take_verdicts()
    assert [v.stamp_s for v in verdicts] == [1.0] * 3 + [2.0] * 3
    by_side = sorted(verdicts[:3], key=lambda v: -v.y_m)
    assert [v.kind for v in by_side] == [NOT_SHOWN, ACCEPTED, REJECTED]
    assert by_side[0].score is None
    assert all(v.range_m == pytest.approx(np.hypot(v.x_m, v.y_m)) for v in verdicts)
    assert pipeline.take_verdicts() == []


def frames_then_key_scan(
    pipeline: LabelFreeDiscoveryPipeline, start_s: float, depth_mm, count: int
) -> float:
    """`count` frames from the first pose, then a key scan there. Out: its stamp."""
    pose = ROBOT_POSES[0]
    for k in range(count):
        frame_s = start_s + 0.5 * (k + 1)
        pipeline.add_frame(frame_s, planar_matrix(*pose), depth_mm, INTRINSICS)
    scan_s = start_s + 0.5 * (count + 1)
    pipeline.add_key_scan(KeyScan(scan_s, pose, pose))
    return scan_s


def test_a_box_taken_away_is_dropped_and_restored_when_it_is_seen_again():
    pipeline = drive_past_box()
    [box] = pipeline.objects
    pipeline.take_decisions()
    floor_only = render_depth_mm(ROBOT_POSES[0], box_xy_m=None)
    seen_before = box.hit_frames
    stamp_s = frames_then_key_scan(pipeline, 10.0, floor_only, seen_before + 2)
    assert box.hit_frames == seen_before
    assert box.miss_frames == seen_before + 2
    assert status_of(box) == "dropped"
    assert [d.kind for d in pipeline.take_decisions()] == ["dropped"]
    # Dropped, not forgotten: it is still the same promoted object.
    assert box.is_promoted

    with_box = render_depth_mm(ROBOT_POSES[0])
    frames_then_key_scan(pipeline, stamp_s, with_box, 2)
    assert box.hit_frames == box.miss_frames
    assert status_of(box) == "promoted"
    assert "restored" in [d.kind for d in pipeline.take_decisions()]
    assert len(pipeline.objects) == 1


def test_a_standing_robot_places_what_it_holds_after_idle_s():
    pipeline = LabelFreeDiscoveryPipeline(0.0, CAMERA_IN_BASE, LiveTuning(idle_s=10.0))
    pose = ROBOT_POSES[0]
    pipeline.add_key_scan(KeyScan(1.0, pose, pose))
    depth_mm = render_depth_mm(pose)
    for frame_s in (2.0, 3.0):
        pipeline.add_frame(frame_s, planar_matrix(*pose), depth_mm, INTRINSICS)
    assert not pipeline.place_if_idle(10.9)
    assert pipeline.objects == []
    assert pipeline.place_if_idle(11.0)
    [box] = pipeline.objects
    assert len(box.sightings) == 2
    assert pipeline.held_sightings == [] and pipeline.held_views == []
    # Nothing new is held, so there is nothing more to place.
    assert not pipeline.place_if_idle(30.0)


def candidates_of(depth_mm: np.ndarray, **changed) -> list:
    tuning = replace(ProposerTuning(), **changed)
    return propose(depth_mm, INTRINSICS, CAMERA_IN_BASE, tuning)


def test_the_proposer_finds_the_box_where_it_stands_and_as_tall_as_it_is():
    [box] = candidates_of(render_depth_mm(ROBOT_POSES[0]))
    # Only the near side is seen, so the centre is short of the true one.
    assert BOX_XY_M[0] - BOX_RADIUS_M <= box.x_m <= BOX_XY_M[0]
    assert box.y_m == pytest.approx(0.0, abs=0.02)
    assert box.height_m == pytest.approx(BOX_HEIGHT_M, abs=0.02)
    assert box.width_m == pytest.approx(2 * BOX_RADIUS_M, abs=0.03)


def test_the_floor_alone_gives_no_candidate():
    assert candidates_of(render_depth_mm(ROBOT_POSES[0], box_xy_m=None)) == []


@pytest.mark.parametrize(
    "changed",
    [
        {"min_height_m": BOX_HEIGHT_M + 0.03},
        {"max_range_m": BOX_XY_M[0] - 0.2},
        {"min_range_m": BOX_XY_M[0] + 0.2},
        {"min_size_m": 2 * BOX_RADIUS_M + 0.1},
        {"max_size_m": BOX_HEIGHT_M - 0.05},
        {"min_points": 10**6},
    ],
)
def test_each_cut_of_the_proposer_removes_the_box(changed):
    assert candidates_of(render_depth_mm(ROBOT_POSES[0]), **changed) == []


def test_a_box_lower_than_the_floor_cut_is_not_proposed():
    low = render_depth_mm(ROBOT_POSES[0], box_height_m=0.03)
    assert candidates_of(low) == []
    assert len(candidates_of(low, min_height_m=0.01)) == 1


def test_a_box_in_the_poor_left_band_of_the_image_is_not_proposed():
    at_left = render_depth_mm(ROBOT_POSES[0], box_xy_m=np.array([1.2, 0.7]))
    assert candidates_of(at_left) == []
    assert len(candidates_of(at_left, left_margin_px=0)) == 1
