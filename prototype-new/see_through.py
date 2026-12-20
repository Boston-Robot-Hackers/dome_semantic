#!/usr/bin/env python3
# see_through — negative evidence: frames in which the camera sees past an object
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-20
# Updated: 2026-12-20
# Open Source Under MIT license
"""Hypothesis H1 of the merged design: an object the camera sees through is
not there.

Pure numpy, no ROS. The baseline only counts evidence *for* an object: a
sighting. Nothing ever counts against one, so a false object, once
promoted, stays. This module looks at every frame in which an object's place
was in view and asks what the depth picture shows there.

The verdict for one object in one frame
---------------------------------------
The object is a vertical cylinder on the floor: its centre, a radius, and a
height. Its place is projected into the depth picture as a window of
pixels, and each pixel with a reading is put back into the room:

- *present*: the point is above the floor cut and inside the cylinder.
- *through*: the point is further away than the cylinder's far side. The
  floor or a wall seen beyond the object's place counts here.
- *in front*: the point is nearer than the cylinder's near side.

The frame is **seen** when enough of the window is present; otherwise
**through** or **blocked** when most of the window is through or in front;
otherwise **unknown**. Blocked and unknown frames say nothing.

An object is dropped when it has more *through* frames than *seen* frames
over the whole run.

The numbers
-----------
None is fitted to a recording. The floor cut, the range band and the left
band are the proposer's own. The depth tolerance is two stereo steps at the
object's range, from the camera's focal length and its 7.5 cm baseline. The
slack on the radius is the position error measured on `disc3`. The two
shares are guesses, and are not to be tuned on `disc1` or `disc3`.
"""

from dataclasses import dataclass
from enum import Enum

import numpy as np


class Verdict(Enum):
    SEEN = "seen"
    THROUGH = "through"
    BLOCKED = "blocked"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class SeeThroughTuning:
    """Every number the verdict depends on."""

    # The proposer's floor cut: points lower than this are floor.
    floor_cut_m: float = 0.04
    # The proposer's range band, measured along the lens axis here.
    min_range_m: float = 0.3
    max_range_m: float = 2.0
    # The proposer's band of poor depth down the left side of the picture.
    left_margin_px: int = 60
    # Added to the object's radius: objects on `disc3` were found 0.04 to
    # 0.09 m from where they stood.
    position_slack_m: float = 0.05
    # The OAK-D Lite's stereo baseline, for the size of one depth step.
    stereo_baseline_m: float = 0.075
    # Depth may be off by this many steps before a point counts as in front
    # of or beyond the object.
    tolerance_steps: float = 2.0
    # A frame is seen when at least this share of the window is present.
    min_present_share: float = 0.10
    # A frame is through, or blocked, when at least this share of the window
    # is through, or in front.
    min_verdict_share: float = 0.5
    # A window with fewer readings than this is unknown.
    min_readings: int = 5


@dataclass(frozen=True)
class Cylinder:
    """Where an object is taken to stand, in `map`."""

    centre_xy_m: np.ndarray
    radius_m: float
    height_m: float


@dataclass(frozen=True)
class DepthView:
    """One depth picture and where the camera was when it took it."""

    # (rows, cols) uint16, millimetres along the lens axis, 0 = no reading.
    depth_mm: np.ndarray
    # Pinhole numbers of that picture (`fx_px`, `fy_px`, `cx_px`, `cy_px`).
    intrinsics: object
    # 4x4 pose of the camera's optical frame (z ahead, x right, y down) in
    # `map`, and its inverse.
    camera_in_map: np.ndarray
    map_in_camera: np.ndarray


def window_px(cylinder: Cylinder, view: DepthView, tuning: SeeThroughTuning):
    """The block of pixels the cylinder covers, and its centre's depth.

    Out: (row_lo, row_hi, col_lo, col_hi, centre_depth_m), or None when the
    cylinder's centre is out of the picture or outside the range band.
    """
    mid_height_m = (tuning.floor_cut_m + cylinder.height_m) / 2
    centre = view.map_in_camera @ [*cylinder.centre_xy_m, mid_height_m, 1.0]
    depth_m = centre[2]
    if not tuning.min_range_m <= depth_m <= tuning.max_range_m:
        return None
    lens = view.intrinsics
    col_px = lens.cx_px + lens.fx_px * centre[0] / depth_m
    rows, cols = view.depth_mm.shape
    if not tuning.left_margin_px <= col_px < cols:
        return None
    half_width_px = lens.fx_px * cylinder.radius_m / depth_m
    # Rows of the cylinder's top and of the floor cut, at its centre.
    ends_px = []
    for height_m in (cylinder.height_m, tuning.floor_cut_m):
        point = view.map_in_camera @ [*cylinder.centre_xy_m, height_m, 1.0]
        ends_px.append(lens.cy_px + lens.fy_px * point[1] / point[2])
    row_lo, row_hi = int(max(0, ends_px[0])), int(min(rows, ends_px[1] + 1))
    col_lo = int(max(tuning.left_margin_px, col_px - half_width_px))
    col_hi = int(min(cols, col_px + half_width_px + 1))
    if row_lo >= row_hi or col_lo >= col_hi:
        return None
    return row_lo, row_hi, col_lo, col_hi, depth_m


def pixel_points_in_map(view: DepthView, block) -> tuple[np.ndarray, np.ndarray]:
    """The readings of a block of pixels, put back into the room.

    In: the view, and (row_lo, row_hi, col_lo, col_hi).
    Out: depth along the lens axis (N,) and the points in `map` (N, 3), for
    the pixels with a reading.
    """
    row_lo, row_hi, col_lo, col_hi = block
    patch_mm = view.depth_mm[row_lo:row_hi, col_lo:col_hi]
    rows, cols = np.nonzero(patch_mm)
    depth_m = patch_mm[rows, cols] / 1000.0
    lens = view.intrinsics
    in_camera = np.stack(
        [
            (cols + col_lo - lens.cx_px) * depth_m / lens.fx_px,
            (rows + row_lo - lens.cy_px) * depth_m / lens.fy_px,
            depth_m,
            np.ones_like(depth_m),
        ]
    )
    return depth_m, (view.camera_in_map @ in_camera)[:3].T


def frame_verdict(
    cylinder: Cylinder, view: DepthView, tuning: SeeThroughTuning
) -> Verdict | None:
    """What one depth picture says about one object.

    Out: a `Verdict`, or None when the object's place was not in view.
    """
    window = window_px(cylinder, view, tuning)
    if window is None:
        return None
    *block, centre_depth_m = window
    depth_m, points = pixel_points_in_map(view, block)
    if len(depth_m) < tuning.min_readings:
        return Verdict.UNKNOWN
    # One depth step at this range: depth squared over focal length times
    # baseline, for a disparity error of one pixel.
    step_m = centre_depth_m**2 / (view.intrinsics.fx_px * tuning.stereo_baseline_m)
    tolerance_m = tuning.tolerance_steps * step_m
    off_centre_m = np.linalg.norm(points[:, :2] - cylinder.centre_xy_m, axis=1)
    is_present = (points[:, 2] >= tuning.floor_cut_m) & (
        off_centre_m <= cylinder.radius_m + tolerance_m
    )
    is_through = ~is_present & (
        depth_m > centre_depth_m + cylinder.radius_m + tolerance_m
    )
    is_in_front = depth_m < centre_depth_m - cylinder.radius_m - tolerance_m
    if is_present.mean() >= tuning.min_present_share:
        return Verdict.SEEN
    if is_through.mean() >= tuning.min_verdict_share:
        return Verdict.THROUGH
    if is_in_front.mean() >= tuning.min_verdict_share:
        return Verdict.BLOCKED
    return Verdict.UNKNOWN


def count_verdicts(
    cylinder: Cylinder, views: list[DepthView], tuning: SeeThroughTuning
) -> dict[Verdict, int]:
    """How many frames of a run gave each verdict for one object.

    Frames where the object's place was out of view are not counted.
    """
    counts = dict.fromkeys(Verdict, 0)
    for view in views:
        verdict = frame_verdict(cylinder, view, tuning)
        if verdict is not None:
            counts[verdict] += 1
    return counts


def is_seen_through(counts: dict[Verdict, int]) -> bool:
    """Whether an object is dropped: more frames see through it than see it."""
    return counts[Verdict.THROUGH] > counts[Verdict.SEEN]
