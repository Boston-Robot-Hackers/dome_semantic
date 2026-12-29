#!/usr/bin/env python3
# placement — sightings placed on the map once slam's key scans bracket them
# Author: Pito Salas and Claude Code
# Version: 5
# Created: 2026-12-20
# Updated: 2026-12-29
# Open Source Under MIT license
"""Label-free discovery, step 2: where on the map a sighting is.

Pure numpy, no ROS. The robot's pose in `map` as published while driving is
off by up to 0.27 m between slam's key scans: `map -> odom` holds the last
scan's correction while odometry drifts (TF39.1). At a key scan slam's pose
is right, so each correction is known exactly there and is spread over the
odometry between two key scans.

So a sighting is held, with the robot's odometry pose at its stamp, until a
key scan later than it arrives; then it is placed. A depth frame, for the
see-through check, waits the same way. At the start of a run
`map` and `odom` are one frame, so the correction there is zero.

All poses are on the floor: (x_m, y_m, yaw_rad), or 4x4 matrices that take
a point in the posed frame to its parent.
"""

from dataclasses import dataclass

import numpy as np

from dome_semantic.discovery.catalogue.objects import Sighting
from dome_semantic.discovery.catalogue.see_through import DepthView
from dome_semantic.discovery.frame.crops import ObjectCrop


def planar_matrix(x_m: float, y_m: float, yaw_rad: float) -> np.ndarray:
    """A 4x4 transform for a pose on the floor."""
    cos_yaw, sin_yaw = np.cos(yaw_rad), np.sin(yaw_rad)
    matrix = np.eye(4)
    matrix[:2, :2] = [[cos_yaw, -sin_yaw], [sin_yaw, cos_yaw]]
    matrix[:2, 3] = [x_m, y_m]
    return matrix


@dataclass(frozen=True)
class KeyScan:
    """One scan slam kept: the robot's odometry pose and slam's pose for it."""

    # Seconds since 1970: the scan's own stamp.
    stamp_s: float
    # (x_m, y_m, yaw_rad) of `base_footprint` in `odom`, at `stamp_s`.
    odom_pose: tuple[float, float, float]
    # (x_m, y_m, yaw_rad) of `base_footprint` in `map`, from slam.
    map_pose: tuple[float, float, float]


@dataclass(frozen=True)
class HeldSighting:
    """A candidate from one frame, waiting for the next key scan."""

    stamp_s: float
    # 4x4 pose of `base_footprint` in `odom` at `stamp_s`.
    base_in_odom: np.ndarray
    # The candidate's centre on the floor, in `base_footprint`: (x_m, y_m).
    in_base_xy_m: np.ndarray
    size_m: float
    height_m: float
    crop: ObjectCrop | None = None


@dataclass(frozen=True)
class HeldView:
    """A depth frame, waiting for the next key scan."""

    stamp_s: float
    base_in_odom: np.ndarray
    # (rows, cols) uint16 millimetres, and its pinhole numbers.
    depth_mm: np.ndarray
    intrinsics: object


class CorrectionTrack:
    """The `map -> odom` correction over time, from slam's key scans."""

    def __init__(self, start_s: float):
        """In: when the run began, where the correction is zero."""
        self.stamps_s = [start_s]
        self.corrections = [(0.0, 0.0, 0.0)]

    @property
    def last_stamp_s(self) -> float:
        return self.stamps_s[-1]

    def add(self, scan: KeyScan) -> None:
        """Take one more key scan; scans must come in time order."""
        if scan.stamp_s <= self.last_stamp_s:
            raise ValueError(
                f"key scan at {scan.stamp_s:.3f} is not after {self.last_stamp_s:.3f}"
            )
        # map_pose = correction * odom_pose, so correction = map_pose * odom^-1.
        correction = planar_matrix(*scan.map_pose) @ np.linalg.inv(
            planar_matrix(*scan.odom_pose)
        )
        yaw_rad = np.arctan2(correction[1, 0], correction[0, 0])
        # Unwrapped against the last one, so interpolation takes the short way.
        last_yaw_rad = self.corrections[-1][2]
        yaw_rad = last_yaw_rad + np.angle(np.exp(1j * (yaw_rad - last_yaw_rad)))
        self.stamps_s.append(scan.stamp_s)
        self.corrections.append((correction[0, 3], correction[1, 3], yaw_rad))

    def hold(self, stamp_s: float) -> None:
        """Keep the last correction until `stamp_s`, with no key scan.

        For a robot that stands still slam adds no key scans; the correction
        only absorbs drift while driving, so holding it is exact there.
        """
        if stamp_s <= self.last_stamp_s:
            raise ValueError(
                f"hold to {stamp_s:.3f} is not after {self.last_stamp_s:.3f}"
            )
        self.stamps_s.append(stamp_s)
        self.corrections.append(self.corrections[-1])

    def at(self, stamp_s: float) -> np.ndarray:
        """The 4x4 correction at `stamp_s`, interpolated between key scans."""
        x_m, y_m, yaw_rad = (
            np.interp(stamp_s, self.stamps_s, column)
            for column in zip(*self.corrections, strict=True)
        )
        return planar_matrix(x_m, y_m, yaw_rad)


def split_ready(held: list, track: CorrectionTrack) -> tuple[list, list]:
    """(ready, still held): ready once a key scan is no earlier than the stamp."""
    ready = [item for item in held if item.stamp_s <= track.last_stamp_s]
    waiting = [item for item in held if item.stamp_s > track.last_stamp_s]
    return ready, waiting


def place_ready(
    held: list[HeldSighting], track: CorrectionTrack
) -> tuple[list[Sighting], list[HeldSighting]]:
    """Place the sightings that a key scan now follows.

    In: the held sightings, in any order, and the track so far.
    Out: (placed, still held).
    """
    ready, waiting = split_ready(held, track)
    placed = []
    for item in ready:
        base_in_map = track.at(item.stamp_s) @ item.base_in_odom
        centre = base_in_map @ [*item.in_base_xy_m, 0.0, 1.0]
        placed.append(
            Sighting(
                item.stamp_s,
                centre[:2],
                base_in_map[:2, 3],
                item.size_m,
                item.height_m,
                item.crop,
            )
        )
    return placed, waiting


def place_ready_views(
    held: list[HeldView], track: CorrectionTrack, camera_in_base: np.ndarray
) -> tuple[list[DepthView], list[HeldView]]:
    """Place the depth frames that a key scan now follows.

    In: the held frames, the track so far, and the camera's 4x4 pose in
    `base_footprint`. Out: (placed, still held).
    """
    ready, waiting = split_ready(held, track)
    placed = []
    for item in ready:
        camera_in_map = track.at(item.stamp_s) @ item.base_in_odom @ camera_in_base
        placed.append(
            DepthView(
                item.depth_mm,
                item.intrinsics,
                camera_in_map,
                np.linalg.inv(camera_in_map),
            )
        )
    return placed, waiting
