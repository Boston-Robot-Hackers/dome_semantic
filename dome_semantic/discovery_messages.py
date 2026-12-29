#!/usr/bin/env python3
# discovery_messages — discovery's objects to and from ROS messages
# Author: Pito Salas and Claude Code
# Version: 4
# Created: 2026-12-21
# Updated: 2026-12-29
# Open Source Under MIT license
"""Conversions for `discovery_node`, kept out of the node so they can be
tested without a running ROS graph: message types only, no rclpy.

Inputs: TF poses and transforms, the reduced depth camera info and the colour
camera info. Outputs: pinhole numbers, the `DiscoveredObject` message and the
RViz markers; the last two are keyed on
`label_free_discovery_pipeline.status_of`, so the two always agree:
- grey: a candidate; green: promoted; red: removed by H1; orange: ruled out
  by slam's map (on a wall, or in unknown space).
- over each object that is not a candidate, its id and hit/miss frames
  ("12 30/4", or "12 can 30/4" once it has a name) in black, at 1.2 m.
"""

import numpy as np
from builtin_interfaces.msg import Time as TimeMsg
from dome_semantic_msgs.msg import DiscoveredObject
from geometry_msgs.msg import Point
from scipy.spatial.transform import Rotation
from sensor_msgs.msg import CameraInfo
from std_msgs.msg import ColorRGBA
from visualization_msgs.msg import Marker

from dome_semantic.discovery.label_free_discovery_pipeline import status_of
from dome_semantic.discovery.objects import TrackedObject
from dome_semantic.discovery.proposer import Intrinsics
from dome_semantic.model_service.wire import Naming

SCHEMA_VERSION = 1
# Above anything the proposer keeps (1 m), so no cylinder hides a label.
LABEL_HEIGHT_M = 1.2
# Pale and mostly see-through, so the black labels read against them.
GREY = ColorRGBA(r=0.8, g=0.8, b=0.8, a=0.25)
GREEN = ColorRGBA(r=0.6, g=0.9, b=0.6, a=0.35)
RED = ColorRGBA(r=1.0, g=0.6, b=0.6, a=0.35)
ORANGE = ColorRGBA(r=1.0, g=0.75, b=0.4, a=0.35)
BLACK = ColorRGBA(r=0.0, g=0.0, b=0.0, a=1.0)
TEXT_HEIGHT_M = 0.12


def stamp_s(header) -> float:
    return header.stamp.sec + header.stamp.nanosec * 1e-9


def floor_pose(position, quaternion) -> tuple[float, float, float]:
    """(x_m, y_m, yaw_rad) on the floor, from a position and a quaternion."""
    yaw_rad = Rotation.from_quat(
        [quaternion.x, quaternion.y, quaternion.z, quaternion.w]
    ).as_euler("xyz")[2]
    return position.x, position.y, float(yaw_rad)


def full_matrix(transform) -> np.ndarray:
    """A TF transform as a 4x4 matrix, in 3D."""
    rotation = transform.rotation
    matrix = np.eye(4)
    matrix[:3, :3] = Rotation.from_quat(
        [rotation.x, rotation.y, rotation.z, rotation.w]
    ).as_matrix()
    matrix[:3, 3] = [
        transform.translation.x,
        transform.translation.y,
        transform.translation.z,
    ]
    return matrix


def colour_intrinsics(info: CameraInfo) -> Intrinsics:
    return Intrinsics(info.k[0], info.k[4], info.k[2], info.k[5])


def depth_intrinsics(small_info: CameraInfo, depth_width_px: int) -> Intrinsics:
    """The full depth picture's pinhole numbers, from the reduced one's.

    The reduced picture keeps each block's centre pixel, so the centre is
    scaled and then shifted by (factor - 1) / 2 (`reduce_intrinsics` in
    dome_vision, undone).
    """
    factor = depth_width_px / small_info.width
    block_centre_px = (factor - 1) / 2
    return Intrinsics(
        small_info.k[0] * factor,
        small_info.k[4] * factor,
        small_info.k[2] * factor + block_centre_px,
        small_info.k[5] * factor + block_centre_px,
    )


def label_marker(tracked, header, naming: Naming | None) -> Marker:
    """The object's id, its name if it has one, and its hit/miss frames, in
    black, above everything."""
    label = Marker(ns="labels", type=Marker.TEXT_VIEW_FACING, id=tracked.object_id)
    label.header, label.color = header, BLACK
    title = f"{tracked.object_id} {naming.name}" if naming else tracked.object_id
    label.text = f"{title} {tracked.hit_frames}/{tracked.miss_frames}"
    label.pose.position.x, label.pose.position.y = map(float, tracked.xy_m)
    label.pose.position.z = LABEL_HEIGHT_M
    label.pose.orientation.w = 1.0
    label.scale.z = TEXT_HEIGHT_M
    return label


STATUS_COLOUR = {
    "wall": ORANGE,
    "unknown": ORANGE,
    "dropped": RED,
    "promoted": GREEN,
    "candidate": GREY,
}
STATUS_CODE = {
    "wall": DiscoveredObject.STATUS_WALL,
    "unknown": DiscoveredObject.STATUS_UNKNOWN,
    "dropped": DiscoveredObject.STATUS_DROPPED,
    "promoted": DiscoveredObject.STATUS_PROMOTED,
    "candidate": DiscoveredObject.STATUS_CANDIDATE,
}


def time_msg(seconds: float) -> TimeMsg:
    sec, nanosec = divmod(round(seconds * 1e9), 1_000_000_000)
    return TimeMsg(sec=sec, nanosec=nanosec)


def object_message(
    tracked: TrackedObject, naming: Naming | None = None
) -> DiscoveredObject:
    """One object as sent. Sightings are kept in time order (placed in order,
    re-sorted after a join), so the first and last are the first and last
    seen."""
    x_m, y_m = map(float, tracked.xy_m)
    return DiscoveredObject(
        schema_version=SCHEMA_VERSION,
        status=STATUS_CODE[status_of(tracked)],
        object_id=tracked.object_id,
        center=Point(x=x_m, y=y_m),
        size_m=tracked.size_m,
        height_m=tracked.height_m,
        sighting_count=len(tracked.sightings),
        viewpoint_count=tracked.viewpoint_count,
        hit_frames=tracked.hit_frames,
        miss_frames=tracked.miss_frames,
        first_seen=time_msg(tracked.sightings[0].stamp_s),
        last_seen=time_msg(tracked.sightings[-1].stamp_s),
        name=naming.name if naming else "",
        description=naming.description if naming else "",
    )


def object_markers(
    tracked: TrackedObject, stamp: TimeMsg, naming: Naming | None = None
) -> list[Marker]:
    """The object as a cylinder in its status colour, with a label unless it
    is only a candidate."""
    colour = STATUS_COLOUR[status_of(tracked)]
    body = Marker(
        ns="objects", type=Marker.CYLINDER, id=tracked.object_id, color=colour
    )
    body.header.frame_id, body.header.stamp = "map", stamp
    body.pose.position.x, body.pose.position.y = map(float, tracked.xy_m)
    body.pose.position.z = tracked.height_m / 2
    body.pose.orientation.w = 1.0
    body.scale.x = body.scale.y = max(tracked.size_m, 0.05)
    body.scale.z = max(tracked.height_m, 0.02)
    if colour is GREY:
        return [body]
    return [body, label_marker(tracked, body.header, naming)]
