#!/usr/bin/env python3
# bag_reader — reads a recorded session: depth, RGB, camera geometry, robot pose
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-18
# Updated: 2026-12-18
# Open Source Under MIT license
"""Reads one object-discovery recording (F38) for the offline prototypes.

The only module here that imports ROS. Everything else works on what this
module hands out: numpy arrays and plain numbers.

What a recording is
-------------------
A folder made by `record_session.sh`: a rosbag2 in mcap format, cut into
10-second files. This module uses five of its topics:

- `/oak/depth`: the 640x360 depth image, 16-bit, millimetres.
- `/oak/image/compressed`: the 512x512 colour picture, JPEG.
- `/oak/depth_small/camera_info`: intrinsics of the reduced depth image, from
  which the full image's are worked out. `/oak/depth` has no info of its own.
- `/oak/camera_info`: intrinsics of the colour picture.
- `/tf` and `/tf_static`: where the robot was, and where the camera sits on it.

How it reads
------------
The bag is read twice. The first pass takes the small topics (transforms and
camera info) into memory. The second pass streams the pictures, so a long
recording never has to fit in memory.

Each depth frame is paired with the colour frame of the same time stamp and
with the robot's pose in the `map` frame at that stamp.

Frames
------
- `map`: fixed to the room; starts where the robot started, x ahead of it.
- `odom`: the wheel odometry's own frame. It drifts; `map -> odom` is the
  correction slam publishes, and it jumps when slam closes a loop.
- `base_footprint`: the robot, on the floor under its centre; x ahead,
  y left, z up.
- `camera_link`: the camera's optical frame; z ahead, x right, y down. Depth
  and colour share it: depth points projected with the colour intrinsics
  land on the right objects in the colour picture, within about 20 pixels
  (checked on `disc1`, 2026-12-18).

The robot moves on a floor, so `map -> odom` and `odom -> base_footprint`
are kept as (x, y, yaw) and interpolated between samples. The fixed
`base_footprint -> camera_link` chain is a full 3D transform.

Which pose is this
------------------
`Frame.base_in_map` is the pose as slam believed it *at that moment*. Before
a loop closure it can be tens of centimetres off. Positions that must stay
right after the map corrects itself have to be re-projected through the
final posegraph; that is TF38.7, not this module.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import cv2
import numpy as np
import rosbag2_py
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import CameraInfo, CompressedImage, Image
from tf2_msgs.msg import TFMessage

DEPTH_TOPIC = "/oak/depth"
RGB_TOPIC = "/oak/image/compressed"
SMALL_INFO_TOPIC = "/oak/depth_small/camera_info"
RGB_INFO_TOPIC = "/oak/camera_info"
# The fixed links from the robot's floor point to the camera, in order.
CAMERA_CHAIN = ("base_footprint", "base_link", "camera_link")


@dataclass(frozen=True)
class Intrinsics:
    """The pinhole model of one image, in pixels. Tied to that image's size."""

    # Focal length across and down the image.
    fx_px: float
    fy_px: float
    # The pixel where the lens axis meets the image (column, row).
    cx_px: float
    cy_px: float


@dataclass(frozen=True)
class Frame:
    """One moment of the recording."""

    # When the camera took the pictures, in seconds since 1970.
    stamp_s: float
    # (360, 640) uint16: distance along the lens axis in millimetres, 0 where
    # the camera has no reading.
    depth_mm: np.ndarray
    # The colour picture as recorded, still compressed; `rgb()` decodes it.
    rgb_jpeg: bytes
    # 4x4 pose of `base_footprint` in `map` as slam believed it at `stamp_s`.
    base_in_map: np.ndarray

    def rgb(self) -> np.ndarray:
        """The colour picture as a (512, 512, 3) array, blue-green-red order.

        Decoded on demand: most frames are only used for their depth.
        """
        picture = cv2.imdecode(np.frombuffer(self.rgb_jpeg, np.uint8), cv2.IMREAD_COLOR)
        if picture is None:
            raise ValueError(f"colour picture at {self.stamp_s:.3f} does not decode")
        return picture


class PoseTrack:
    """A planar transform over time, interpolated between its samples."""

    def __init__(self, samples: list[tuple[float, float, float, float]]):
        """In: (stamp_s, x_m, y_m, yaw_rad) tuples, in any order, at least one."""
        if not samples:
            raise ValueError("no transform samples in the recording")
        ordered = np.array(sorted(samples))
        self.stamps_s = ordered[:, 0]
        self.x_m = ordered[:, 1]
        self.y_m = ordered[:, 2]
        # Unwrapped so that interpolating across +180/-180 degrees does not
        # swing the long way round.
        self.yaw_rad = np.unwrap(ordered[:, 3])

    def at(self, stamp_s: float) -> np.ndarray:
        """The 4x4 transform at `stamp_s`, in seconds since 1970.

        Between two samples it is interpolated linearly. Before the first
        sample or after the last it is held at that sample, not extrapolated.
        """
        yaw_rad = np.interp(stamp_s, self.stamps_s, self.yaw_rad)
        return planar_matrix(
            np.interp(stamp_s, self.stamps_s, self.x_m),
            np.interp(stamp_s, self.stamps_s, self.y_m),
            yaw_rad,
        )


def planar_matrix(x_m: float, y_m: float, yaw_rad: float) -> np.ndarray:
    """A 4x4 transform for a pose on the floor.

    In: position in metres, and yaw in radians, counter-clockwise from x.
    Out: the matrix that takes a point in the posed frame to its parent.
    """
    cos_yaw, sin_yaw = np.cos(yaw_rad), np.sin(yaw_rad)
    matrix = np.eye(4)
    matrix[:2, :2] = [[cos_yaw, -sin_yaw], [sin_yaw, cos_yaw]]
    matrix[:2, 3] = [x_m, y_m]
    return matrix


def transform_matrix(transform) -> np.ndarray:
    """A full 3D transform as a 4x4 matrix.

    In: a `geometry_msgs/Transform`: a translation in metres and a unit
    quaternion (x, y, z, w).
    Out: the matrix that takes a point in the child frame to the parent.
    """
    q = transform.rotation
    x, y, z, w = q.x, q.y, q.z, q.w
    matrix = np.eye(4)
    # The standard quaternion-to-rotation-matrix formula.
    matrix[:3, :3] = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    t = transform.translation
    matrix[:3, 3] = [t.x, t.y, t.z]
    return matrix


def planar_sample(stamped) -> tuple[float, float, float, float]:
    """One sample for a `PoseTrack`.

    In: a `geometry_msgs/TransformStamped` between two frames on the floor.
    Out: (stamp_s, x_m, y_m, yaw_rad). Height, roll and pitch are dropped.
    """
    q = stamped.transform.rotation
    # Yaw from a quaternion; exact when roll and pitch are zero.
    yaw_rad = np.arctan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
    t = stamped.transform.translation
    return (stamp_seconds(stamped.header.stamp), t.x, t.y, yaw_rad)


def stamp_seconds(stamp) -> float:
    """A ROS time stamp (`sec`, `nanosec`) as seconds since 1970."""
    return stamp.sec + stamp.nanosec * 1e-9


def open_reader(bag_dir: Path, topics: list[str]) -> rosbag2_py.SequentialReader:
    """A reader over the bag that returns only the named topics, in time order.

    In: the recording's folder, and the topic names wanted.
    """
    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=str(bag_dir), storage_id="mcap"),
        # Empty strings: hand the messages back in the format they were
        # stored in, with no conversion.
        rosbag2_py.ConverterOptions("", ""),
    )
    reader.set_filter(rosbag2_py.StorageFilter(topics=topics))
    return reader


def info_intrinsics(info: CameraInfo) -> Intrinsics:
    """The four pinhole numbers out of a `CameraInfo`'s 3x3 matrix `k`."""
    return Intrinsics(info.k[0], info.k[4], info.k[2], info.k[5])


class Session:
    """One recording: its geometry, its pose tracks, and its frames.

    Creating it reads the transforms and camera info (a few seconds).
    `frames()` then streams the pictures.
    """

    def __init__(self, bag_dir: Path):
        """In: the folder of a recording made by `record_session.sh`."""
        self.bag_dir = Path(bag_dir)
        # The two moving transforms, as lists of samples to be sorted later.
        planar = {("map", "odom"): [], ("odom", "base_footprint"): []}
        # Every fixed transform, keyed by (parent, child).
        static = {}
        infos = {SMALL_INFO_TOPIC: None, RGB_INFO_TOPIC: None}
        reader = open_reader(self.bag_dir, ["/tf", "/tf_static", *infos])
        while reader.has_next():
            topic, data, _ = reader.read_next()
            if topic in infos:
                # Camera info repeats with every frame; the first is enough.
                if infos[topic] is None:
                    infos[topic] = deserialize_message(data, CameraInfo)
                continue
            for stamped in deserialize_message(data, TFMessage).transforms:
                key = (stamped.header.frame_id, stamped.child_frame_id)
                if topic == "/tf_static":
                    static[key] = transform_matrix(stamped.transform)
                elif key in planar:
                    planar[key].append(planar_sample(stamped))
        for topic, info in infos.items():
            if info is None:
                raise ValueError(f"{topic} is not in {self.bag_dir}")
        self.small_info = infos[SMALL_INFO_TOPIC]
        # Intrinsics of the 512x512 colour picture.
        self.rgb_intrinsics = info_intrinsics(infos[RGB_INFO_TOPIC])
        self.odom_in_map = PoseTrack(planar[("map", "odom")])
        self.base_in_odom = PoseTrack(planar[("odom", "base_footprint")])
        # Multiply the fixed links together: floor point -> body -> camera.
        self.camera_in_base = np.eye(4)
        for parent, child in pairwise(CAMERA_CHAIN):
            self.camera_in_base = self.camera_in_base @ static[(parent, child)]

    def base_in_map(self, stamp_s: float) -> np.ndarray:
        """The robot's 4x4 pose in `map` at `stamp_s` (seconds since 1970).

        slam's correction at that moment, times the odometry at that moment.
        """
        return self.odom_in_map.at(stamp_s) @ self.base_in_odom.at(stamp_s)

    def depth_intrinsics(self, depth_width_px: int) -> Intrinsics:
        """Intrinsics of the full depth image, from the reduced image's info.

        In: the width of the depth image in pixels (640 for `/oak/depth`).
        Out: its focal length and centre.

        The reduced image keeps one pixel per block of `factor`, at the
        block's centre, so going back up the principal point is scaled and
        then shifted by (factor - 1) / 2. This undoes `reduce_intrinsics` in
        `dome_vision`.
        """
        factor = depth_width_px / self.small_info.width
        small = info_intrinsics(self.small_info)
        block_centre_px = (factor - 1) / 2
        return Intrinsics(
            small.fx_px * factor,
            small.fy_px * factor,
            small.cx_px * factor + block_centre_px,
            small.cy_px * factor + block_centre_px,
        )

    def frames(self, every_n: int = 1) -> Iterator[Frame]:
        """Depth frames that have a colour frame of the same stamp.

        In: `every_n`, keep one frame in this many. The camera gives 10 a
        second, so 5 means 2 a second. 1 keeps them all.
        Out: `Frame` objects in time order, one at a time.

        A depth frame with no colour frame of exactly the same stamp is
        skipped (4 of 2813 in `disc1`).
        """
        # Half-pairs waiting for their partner, keyed by time stamp. Depth
        # and colour of one moment arrive next to each other, in either order.
        pending: dict[tuple[int, int], dict] = {}
        paired = 0
        reader = open_reader(self.bag_dir, [DEPTH_TOPIC, RGB_TOPIC])
        while reader.has_next():
            topic, data, _ = reader.read_next()
            kind = Image if topic == DEPTH_TOPIC else CompressedImage
            message = deserialize_message(data, kind)
            stamp = message.header.stamp
            pair = pending.setdefault((stamp.sec, stamp.nanosec), {})
            pair[topic] = message
            if len(pair) < 2:
                continue
            del pending[(stamp.sec, stamp.nanosec)]
            paired += 1
            if (paired - 1) % every_n == 0:
                yield self.make_frame(pair)

    def make_frame(self, pair: dict) -> Frame:
        """A `Frame` from one depth message and its colour message.

        In: a dict with the two messages, keyed by topic name.
        """
        depth = pair[DEPTH_TOPIC]
        if depth.encoding != "16UC1":
            raise ValueError(f"depth encoding is {depth.encoding}, expected 16UC1")
        stamp_s = stamp_seconds(depth.header.stamp)
        # The message holds the image as raw bytes, row after row.
        depth_mm = np.frombuffer(depth.data, np.uint16).reshape(
            depth.height, depth.width
        )
        return Frame(
            stamp_s, depth_mm, bytes(pair[RGB_TOPIC].data), self.base_in_map(stamp_s)
        )
