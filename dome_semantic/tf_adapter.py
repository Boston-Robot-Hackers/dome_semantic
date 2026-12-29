#!/usr/bin/env python3
# tf_adapter — transforms 3D points between TF frames using an injected tf2 Buffer
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-17
# Updated: 2026-12-29
# Open Source Under MIT license

"""Point transform adapter, ported from dome_vision_ros (F33 T03).

Retargeted to `map` instead of `odom` (F33 G1: map is the frame of record).
Two behavior changes from the original: (1) the transform lookup now uses
the observation's own stamp instead of time-zero/"latest available" - F33
G1 calls for transforming "at observation time", and using the real stamp
is what that means. (2) the original caught a blind `except Exception`;
narrowed here to the three tf2 exceptions this codebase already catches
everywhere else a TF lookup can fail (see dome_nav's explorer_manager_node.py,
this package's own semantic_map_node.py) - a genuine bug elsewhere in this
method should still surface instead of being silently mapped to "transform
unavailable".

The lookup waits up to TF_WAIT_S for the stamp's transform: detections are
stamped when the camera took the image, about 120 ms before they arrive, but
odometry TF lags 10-150 ms, so it may still be missing. The wait polls the
buffer from the calling callback, so TF messages must reach the buffer on
another thread meanwhile: a TF listener on its own node and executor thread
(as `semantic_map_node` does), or a MultiThreadedExecutor.
"""

import tf2_geometry_msgs  # noqa: F401  registers PointStamped with tf2
import tf2_ros
from geometry_msgs.msg import PointStamped
from rclpy.duration import Duration

TF_WAIT_S = 0.2


class TFAdapter:
    """Transforms a 3D point from source_frame to target_frame via tf2.

    Accepts a tf2_ros.Buffer at construction so the buffer can be mocked in
    tests without a running ROS2 daemon. Returns None on any transform failure
    so callers can decide whether to drop or fallback the observation.
    """

    def __init__(self, tf_buffer, source_frame: str, target_frame: str):
        self.tf_buffer = tf_buffer
        self.source_frame = source_frame
        self.target_frame = target_frame

    def transform(self, xyz: tuple, stamp) -> "tuple[float, float, float] | None":
        """Return xyz transformed to target_frame at `stamp`, or None if unavailable."""
        point = PointStamped()
        point.header.frame_id = self.source_frame
        point.header.stamp = stamp
        point.point.x = float(xyz[0])
        point.point.y = float(xyz[1])
        point.point.z = float(xyz[2])
        try:
            result = self.tf_buffer.transform(
                point, self.target_frame, timeout=Duration(seconds=TF_WAIT_S)
            )
            return (result.point.x, result.point.y, result.point.z)
        except (
            tf2_ros.LookupException,
            tf2_ros.ConnectivityException,
            tf2_ros.ExtrapolationException,
        ):
            return None
