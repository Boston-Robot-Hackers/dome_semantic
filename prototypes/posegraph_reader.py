#!/usr/bin/env python3
# posegraph_reader — the corrected robot path out of a saved slam_toolbox posegraph
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-18
# Updated: 2026-12-18
# Open Source Under MIT license
"""Reads the robot's *corrected* path from the `.posegraph` slam saves.

Why it is needed
----------------
While the robot drives, slam publishes where it believes the robot is. When
it later recognises a place it has seen before, it corrects its whole past
path, but it never republishes the past: the recorded `/tf` keeps the old
beliefs. The corrected path exists only in the posegraph file. An object
seen before the correction is in the wrong place on the map unless its
sighting is re-projected through this corrected path. That is anchoring,
proof of concept 5 of F38.

What is in the file
-------------------
A boost binary archive written by Karto, the mapper inside slam_toolbox.
There is no documented reader. This module does not parse the archive; it
finds the numbers it needs by their values, which was checked on `disc1`
(2026-12-18):

- Each scan slam kept (a *key scan*, about one per half metre driven) has a
  time stamp stored as a double, seconds since 1970.
- Each key scan also has six doubles in a row: its odometry pose
  (x, y, heading) and, right after, its corrected pose (x, y, heading), both
  of the robot's `base_footprint`.

- A scan's six pose doubles come before its time stamp in the file, about
  14 000 bytes earlier (the scan's range readings lie between).

So: find every double that looks like a time inside the recording, look up
the odometry at that time in the bag, and search the stretch of file just
before the time stamp for those three numbers. The three doubles after them
are the corrected pose.

Limits
------
It leans on the file layout of one slam_toolbox build (ROS 2 Kilted). If a
key scan's odometry cannot be found exactly once, it raises: a silent guess
here would put every object in the wrong place.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from bag_reader import PoseTrack, planar_matrix

# How closely the odometry in the file must match the odometry in the bag.
# The bag's value is interpolated to the scan's time, so it is not exact.
POSITION_MATCH_M = 0.02
HEADING_MATCH_RAD = 0.05
DOUBLE_BYTES = 8
# How far before its time stamp a scan's poses can lie, in bytes. One scan
# record was about 17 800 bytes in `disc1`; the poses sat about 14 000 before
# the time.
POSE_WINDOW_BYTES = 17_000


@dataclass(frozen=True)
class KeyScan:
    """One scan slam kept, with the robot's pose before and after correction."""

    # When the scan was taken, seconds since 1970.
    stamp_s: float
    # (x_m, y_m, yaw_rad) of `base_footprint` in `odom`: wheel odometry.
    odom_pose: tuple[float, float, float]
    # (x_m, y_m, yaw_rad) of `base_footprint` in `map`, as slam finally
    # settled it, after every loop closure up to the save.
    corrected_pose: tuple[float, float, float]


def doubles_at_every_offset(data: bytes) -> list[np.ndarray]:
    """The file seen as arrays of doubles, once for each byte alignment.

    In: the whole file.
    Out: 8 arrays; array `k` reads doubles starting at byte `k`, so element
    `i` of it sits at byte `k + 8 * i`. The archive is not aligned, so a
    number can start at any byte.
    """
    views = []
    for offset in range(DOUBLE_BYTES):
        usable = len(data) - ((len(data) - offset) % DOUBLE_BYTES)
        views.append(np.frombuffer(data[offset:usable], dtype="<f8"))
    return views


def angle_difference(a_rad, b_rad):
    """The smallest signed difference between two angles, in radians."""
    return (a_rad - b_rad + np.pi) % (2 * np.pi) - np.pi


def find_pose(views: list[np.ndarray], pose: tuple[float, float, float]) -> list[int]:
    """Byte positions where three doubles in a row match a pose.

    In: the 8 views of the file, and the (x_m, y_m, yaw_rad) to look for.
    Out: the byte offset of each match's first double; usually exactly one.
    """
    x_m, y_m, yaw_rad = pose
    positions = []
    for offset, view in enumerate(views):
        # NaNs in the raw bytes compare False, which is what is wanted.
        with np.errstate(invalid="ignore"):
            is_match = (
                (np.abs(view[:-2] - x_m) < POSITION_MATCH_M)
                & (np.abs(view[1:-1] - y_m) < POSITION_MATCH_M)
                & (np.abs(angle_difference(view[2:], yaw_rad)) < HEADING_MATCH_RAD)
            )
        positions += [int(i) * DOUBLE_BYTES + offset for i in np.nonzero(is_match)[0]]
    return positions


def read_key_scans(posegraph_path: Path, base_in_odom: PoseTrack) -> list[KeyScan]:
    """Every key scan in the posegraph, in time order.

    In:
      posegraph_path  the `.posegraph` file saved with the map.
      base_in_odom    the odometry recorded in the bag for the same drive
                      (`Session.base_in_odom`). It gives both the time span
                      to look for and the odometry pose of each key scan.
    Out: one `KeyScan` per scan slam kept.

    The first scan is skipped: it is taken at the start, where the odometry
    pose is (0, 0, 0) and matches runs of zeros all over the file. Its
    correction is zero by definition, and `corrected_odom_track` adds it.
    """
    data = posegraph_path.read_bytes()
    views = doubles_at_every_offset(data)
    first_s, last_s = base_in_odom.stamps_s[0], base_in_odom.stamps_s[-1]
    # (time, byte position of that time in the file), earliest first.
    stamps = []
    for offset, view in enumerate(views):
        is_time = (view > first_s - 60) & (view < last_s + 60)
        stamps += [
            (float(view[i]), int(i) * DOUBLE_BYTES + offset)
            for i in np.nonzero(is_time)[0]
        ]
    stamps.sort()
    if not stamps:
        raise ValueError(f"no scan times from this drive in {posegraph_path}")
    key_scans = []
    for stamp_s, stamp_position in stamps[1:]:
        odom = base_in_odom.at(stamp_s)
        odom_pose = (odom[0, 3], odom[1, 3], np.arctan2(odom[1, 0], odom[0, 0]))
        # Two scans taken at nearly the same spot have the same odometry, so
        # only matches in this scan's own record count.
        positions = [
            position
            for position in find_pose(views, odom_pose)
            if 0 < stamp_position - position < POSE_WINDOW_BYTES
        ]
        if len(positions) != 1:
            raise ValueError(
                f"odometry pose of the scan at {stamp_s:.1f} found "
                f"{len(positions)} times in {posegraph_path}, expected once"
            )
        # Six doubles: the odometry pose as stored, then the corrected pose.
        stored = np.frombuffer(data, "<f8", count=6, offset=positions[0])
        key_scans.append(KeyScan(stamp_s, tuple(stored[:3]), tuple(stored[3:])))
    return key_scans


def corrected_odom_track(key_scans: list[KeyScan], start_s: float) -> PoseTrack:
    """The corrected `map -> odom` transform over time.

    In:
      key_scans  from `read_key_scans`.
      start_s    when the drive began, seconds since 1970. The correction
                 there is zero: `map` and `odom` start as the same frame.
    Out: a `PoseTrack` to use in place of the recorded `map -> odom`.
    Multiplying it by the odometry at any time gives the robot's corrected
    pose in `map` at that time.

    At a key scan the correction is exact: it is the transform that moves
    the odometry pose onto the corrected pose. Between key scans it is
    interpolated, which is sound because the correction changes slowly: it
    only absorbs the odometry's drift over half a metre of driving.
    """
    samples = [(start_s, 0.0, 0.0, 0.0)]
    for scan in key_scans:
        # corrected = correction * odom, so correction = corrected * odom^-1.
        correction = planar_matrix(*scan.corrected_pose) @ np.linalg.inv(
            planar_matrix(*scan.odom_pose)
        )
        yaw_rad = np.arctan2(correction[1, 0], correction[0, 0])
        samples.append((scan.stamp_s, correction[0, 3], correction[1, 3], yaw_rad))
    return PoseTrack(samples)
