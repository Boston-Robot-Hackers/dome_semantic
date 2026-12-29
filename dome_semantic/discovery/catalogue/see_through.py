#!/usr/bin/env python3
# see_through — frames in which the camera sees past an object's place
# Author: Pito Salas and Claude Code
# Version: 5
# Created: 2026-12-20
# Updated: 2026-12-29
# Open Source Under MIT license
"""Label-Free Discovery, step 5 (H1): an object the camera sees through is
not there.

Pure numpy, no ROS; ported from `prototype-new/see_through.py`, same numbers.
Sightings only count evidence for an object; this counts evidence against.
The object is a vertical cylinder on the floor, projected into a depth
picture as a window of pixels. Each reading in the window is put back into
the room: *present* if above the floor cut and inside the cylinder,
*through* if beyond its far side, *in front* if nearer than its near side.

The frame is a **hit** when enough of the window is present (the camera
saw the object); otherwise a **miss** or **blocked** when most of it is
through or in front; otherwise **unknown**. An object is dropped when it
has more miss frames than hit frames.

Offline every frame of a recording is counted against an object's final
place (`count_verdicts`). Live, each frame votes once it is placed, on every
object as it stands then (`add_votes`); the object keeps the two counts, and
joined objects add theirs. **Removal is a verdict, not a deletion:** a
removed object keeps its sightings and votes, so it comes back if hit
frames catch up, and its noise does not start a new object.

None of the numbers is fitted to a recording: the floor cut, range band and
left band are the proposer's, the depth tolerance is two stereo steps at the
object's range, and the radius slack is the position error seen on `disc3`.
"""

from dataclasses import dataclass
from enum import Enum

import numpy as np

from dome_semantic.discovery.catalogue.objects import TrackedObject


class FrameVerdict(Enum):
    HIT = "hit"
    MISS = "miss"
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
    # A frame is a hit when at least this share of the window is present.
    min_present_share: float = 0.10
    # A frame is a miss, or blocked, when at least this share of the window
    # is through, or in front.
    min_verdict_share: float = 0.5
    # A window with fewer readings than this is unknown.
    min_readings: int = 5
    # At most this many of a window's readings are put back into the room,
    # spread evenly over it: a near, large object fills tens of thousands
    # of pixels, and the shares do not need them all.
    max_readings: int = 1500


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


def cylinder_for(tracked: TrackedObject, tuning: SeeThroughTuning) -> Cylinder:
    """The cylinder an object is checked against: its size, with slack."""
    return Cylinder(
        tracked.xy_m, tracked.size_m / 2 + tuning.position_slack_m, tracked.height_m
    )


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


def pixel_points_in_map(
    view: DepthView, block, max_readings: int
) -> tuple[np.ndarray, np.ndarray]:
    """The readings of a block of pixels, put back into the room.

    In: the view, (row_lo, row_hi, col_lo, col_hi), and the most readings
    to use.
    Out: depth along the lens axis (N,) and the points in `map` (N, 3), for
    the pixels with a reading; every k-th of them, in row order, when there
    are more than `max_readings`.
    """
    row_lo, row_hi, col_lo, col_hi = block
    patch_mm = view.depth_mm[row_lo:row_hi, col_lo:col_hi]
    rows, cols = np.nonzero(patch_mm)
    every = -(-len(rows) // max_readings)
    if every > 1:
        rows, cols = rows[::every], cols[::every]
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
) -> FrameVerdict | None:
    """What one depth picture says about one object.

    Out: a `FrameVerdict`, or None when the object's place was not in view.
    """
    window = window_px(cylinder, view, tuning)
    if window is None:
        return None
    *block, centre_depth_m = window
    depth_m, points = pixel_points_in_map(view, block, tuning.max_readings)
    if len(depth_m) < tuning.min_readings:
        return FrameVerdict.UNKNOWN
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
        return FrameVerdict.HIT
    if is_through.mean() >= tuning.min_verdict_share:
        return FrameVerdict.MISS
    if is_in_front.mean() >= tuning.min_verdict_share:
        return FrameVerdict.BLOCKED
    return FrameVerdict.UNKNOWN


def count_verdicts(
    cylinder: Cylinder, views: list[DepthView], tuning: SeeThroughTuning
) -> dict[FrameVerdict, int]:
    """How many frames of a run gave each verdict for one object.

    Frames where the object's place was out of view are not counted.
    """
    counts = dict.fromkeys(FrameVerdict, 0)
    for view in views:
        verdict = frame_verdict(cylinder, view, tuning)
        if verdict is not None:
            counts[verdict] += 1
    return counts


def add_votes(
    objects: list[TrackedObject], view: DepthView, tuning: SeeThroughTuning
) -> None:
    """One frame's votes: each object in view gains a hit or a miss frame.

    Blocked and unknown frames say nothing either way, and are not kept.
    """
    for tracked in objects:
        verdict = frame_verdict(cylinder_for(tracked, tuning), view, tuning)
        if verdict is FrameVerdict.HIT:
            tracked.hit_frames += 1
        elif verdict is FrameVerdict.MISS:
            tracked.miss_frames += 1


def is_dropped(hit_frames: int, miss_frames: int) -> bool:
    """Whether an object is dropped: more miss frames than hit frames."""
    return miss_frames > hit_frames
