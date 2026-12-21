#!/usr/bin/env python3
# discovery_node — label-free object discovery live, shown as RViz markers
# Author: Pito Salas and Claude Code
# Version: 4
# Created: 2026-12-20
# Updated: 2026-12-21
"""A first, rough cut of F39's discovery node (part of TF39.4).

Feeds `discovery.live_chain.LiveChain` from the robot and publishes every
object it holds, with its status and counts, as a `DiscoveredObjectArray`
on `/semantic/discovered`, after each placement and each new map. It also
draws them on `/semantic/discovered/markers` in `map`:
- grey: sighted, not promoted; green: promoted; red: removed by H1;
  orange: ruled out by slam's map (on a wall, or in unknown space).
- over each promoted, removed or ruled-out object, its id and hit/miss frames
  ("12 30/4") in black, at 1.2 m. Ids stay with an object for the run.

Telemetry, in the log: every 10 s one summary line (frames in, used, and
why the rest were not; key scans; placements; decisions; timings; what is
held; the catalogue's size), and one line per decision as it is made: an
object new, joined, promoted, dropped by H1, restored, ruled out by the map
("wall", "unknown"), or cleared. A warning comes
once when depth frames arrive without the camera info.

Inputs: `/oak/depth` (16UC1 mm), `/oak/depth_small/camera_info` (the full
picture's pinhole numbers are scaled up from it, as `prototypes/bag_reader`
does), slam's `/pose` (one message per key scan) and `/map`, and TF (`odom ->
base_footprint`, `base_footprint -> camera_link`).

Frames before slam's first key scan are skipped: the correction before it
is not known when the node starts after slam. Not yet here: launch
integration, tests.
"""

import os
import threading
import time
from collections import Counter

import numpy as np
import rclpy
import tf2_ros
from dome_semantic_msgs.msg import DiscoveredObject, DiscoveredObjectArray
from geometry_msgs.msg import Point, PoseWithCovarianceStamped
from nav_msgs.msg import OccupancyGrid
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from rclpy.time import Time
from scipy.spatial.transform import Rotation
from sensor_msgs.msg import CameraInfo, Image
from std_msgs.msg import ColorRGBA
from threadpoolctl import threadpool_limits
from visualization_msgs.msg import Marker, MarkerArray

from dome_semantic.discovery import see_through
from dome_semantic.discovery.live_chain import LiveChain, LiveTuning, status_of
from dome_semantic.discovery.objects import Decision, TrackedObject
from dome_semantic.discovery.placement import KeyScan, planar_matrix
from dome_semantic.discovery.proposer import Intrinsics
from dome_semantic.discovery.structure import StructureMap

DEPTH_TOPIC = "/oak/depth"
SMALL_INFO_TOPIC = "/oak/depth_small/camera_info"
KEY_SCAN_TOPIC = "/pose"
MAP_TOPIC = "/map"
OBJECTS_TOPIC = "/semantic/discovered"
MARKER_TOPIC = "/semantic/discovered/markers"
SCHEMA_VERSION = 1
# slam latches its map: a late subscriber still gets the last one.
MAP_QOS = QoSProfile(
    depth=1,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    reliability=ReliabilityPolicy.RELIABLE,
)
# odometry TF lags the camera by up to about 150 ms.
TF_WAIT = Duration(seconds=0.3)
# Above anything the proposer keeps (1 m), so no cylinder hides a label.
LABEL_HEIGHT_M = 1.2
# Pale and mostly see-through, so the black labels read against them.
GREY = ColorRGBA(r=0.8, g=0.8, b=0.8, a=0.25)
GREEN = ColorRGBA(r=0.6, g=0.9, b=0.6, a=0.35)
RED = ColorRGBA(r=1.0, g=0.6, b=0.6, a=0.35)
ORANGE = ColorRGBA(r=1.0, g=0.75, b=0.4, a=0.35)
BLACK = ColorRGBA(r=0.0, g=0.0, b=0.0, a=1.0)
TEXT_HEIGHT_M = 0.12
# Below the stack: at normal priority this node delayed rosbridge, and with
# it the pad's /joy, enough for the robot to stutter.
NICENESS = 10
REPORT_PERIOD_S = 10.0
# Frames arriving this long with no camera info is a stall worth a warning.
NO_INFO_WARN_S = 5.0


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


def label_marker(tracked, header) -> Marker:
    """The object's id and its hit/miss frames, in black, above everything."""
    label = Marker(ns="labels", type=Marker.TEXT_VIEW_FACING, id=tracked.object_id)
    label.header, label.color = header, BLACK
    label.text = f"{tracked.object_id} {tracked.hit_frames}/{tracked.miss_frames}"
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


def time_msg(seconds: float):
    return Time(nanoseconds=round(seconds * 1e9)).to_msg()


def object_message(tracked: TrackedObject) -> DiscoveredObject:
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
    )


def decision_line(decision: Decision, tracked: TrackedObject | None) -> str:
    """One decision and, if the object still exists, where it is and its counts."""
    line = f"decision: {decision.kind} #{decision.object_id}"
    if decision.other_id is not None:
        line += f" took in #{decision.other_id}"
    if tracked is None:
        return f"{line} (since joined into another)"
    x_m, y_m = tracked.xy_m
    return (
        f"{line} at ({x_m:.2f}, {y_m:.2f}) size={tracked.size_m:.2f} m "
        f"sightings={len(tracked.sightings)} viewpoints={tracked.viewpoint_count} "
        f"hits/misses={tracked.hit_frames}/{tracked.miss_frames}"
    )


DECISION_KINDS = (
    "new",
    "joined",
    "promoted",
    "dropped",
    "restored",
    "wall",
    "unknown",
    "cleared",
)


def report_line(counts: Counter, timings_ms: dict, chain: LiveChain | None) -> str:
    """One summary of a report period: what came in, what was used, what is held,
    and the catalogue. Counts are for the period; held and objects are now."""
    frames = (
        f"frames in={counts['frame_in']} used={counts['frame_used']} "
        f"thinned={counts['frame_thinned']} no_chain={counts['frame_no_chain']} "
        f"no_info={counts['frame_no_info']} no_tf={counts['frame_no_tf']}"
    )
    scans = (
        f"scans in={counts['scan_in']} added={counts['scan_added']} "
        f"no_tf={counts['scan_no_tf']} stale={counts['scan_stale']}"
    )
    placed = (
        f"placed key={counts['place_key']} idle={counts['place_idle']} "
        f"sightings={counts['placed_sightings']} views={counts['placed_views']}"
    )
    times = " ".join(
        f"{name}_ms={max(values):.0f}/{sum(values) / len(values):.0f}"
        for name, values in sorted(timings_ms.items())
    )
    decided = " ".join(
        f"{kind}={counts[f'decision_{kind}']}" for kind in DECISION_KINDS
    )
    line = (
        f"{frames} | proposed={counts['proposed']} | {scans} | "
        f"maps={counts['map_in']} | {placed} | "
        f"decisions {decided} | markers={counts['markers']} | "
        f"max/mean {times or 'none'}"
    )
    if chain is None:
        return f"{line} | no chain yet"
    objects = chain.objects
    promoted = sum(tracked.is_promoted for tracked in objects)
    dropped = sum(
        see_through.is_dropped(tracked.hit_frames, tracked.miss_frames)
        for tracked in objects
    )
    ruled_out = Counter(tracked.structure for tracked in objects)
    return (
        f"{line} | held sightings={len(chain.held_sightings)} "
        f"views={len(chain.held_views)} | objects={len(objects)} "
        f"promoted={promoted} dropped={dropped} wall={ruled_out['wall']} "
        f"unknown={ruled_out['unknown']}"
    )


class DiscoveryNode(Node):
    def __init__(self):
        super().__init__("discovery_node")
        self.every_n = self.declare_parameter("every_n", 5).value
        self.tuning = LiveTuning(idle_s=self.declare_parameter("idle_s", 10.0).value)
        self.tf_buffer = tf2_ros.Buffer()
        # TF on its own node and thread, so it keeps arriving while a callback
        # waits for a transform (as in semantic_map_node; not spin_thread=True,
        # whose thread would also run this node's callbacks).
        self.tf_node = rclpy.create_node(
            f"{self.get_name()}_tf_listener", use_global_arguments=False
        )
        self.tf_listener = tf2_ros.TransformListener(self.tf_buffer, self.tf_node)
        self.tf_executor = SingleThreadedExecutor()
        self.tf_executor.add_node(self.tf_node)
        threading.Thread(target=self.spin_tf, daemon=True).start()
        self.small_info: CameraInfo | None = None
        self.chain: LiveChain | None = None
        self.structure_map: StructureMap | None = None
        self.frame_count = 0
        self.counts: Counter = Counter()
        self.timings_ms: dict[str, list[float]] = {}
        self.first_frame_wall_s: float | None = None
        self.has_warned_no_info = False
        self.create_timer(REPORT_PERIOD_S, self.report)
        self.markers = self.create_publisher(MarkerArray, MARKER_TOPIC, 1)
        self.objects = self.create_publisher(DiscoveredObjectArray, OBJECTS_TOPIC, 1)
        self.create_subscription(
            CameraInfo, SMALL_INFO_TOPIC, self.take_info, qos_profile_sensor_data
        )
        # The camera publishes best effort.
        self.create_subscription(
            Image, DEPTH_TOPIC, self.take_depth, qos_profile_sensor_data
        )
        self.create_subscription(
            PoseWithCovarianceStamped, KEY_SCAN_TOPIC, self.take_key_scan, 10
        )
        self.create_subscription(OccupancyGrid, MAP_TOPIC, self.take_map, MAP_QOS)
        self.get_logger().info("waiting for slam's first key scan on /pose")

    def spin_tf(self) -> None:
        """Deliver TF; daemon and never joined, as in semantic_map_node."""
        try:
            self.tf_executor.spin()
        except ExternalShutdownException:
            pass

    def destroy_node(self) -> None:
        self.tf_executor.shutdown()
        self.tf_node.destroy_node()
        super().destroy_node()

    def take_info(self, info: CameraInfo) -> None:
        if self.small_info is None:
            self.get_logger().info(
                f"first camera info: {info.width}x{info.height} on {SMALL_INFO_TOPIC}"
            )
        self.small_info = info

    def time_ms(self, name: str, started_s: float) -> None:
        self.timings_ms.setdefault(name, []).append(
            (time.monotonic() - started_s) * 1000
        )

    def report(self) -> None:
        """Log the period's summary, then start a new period."""
        self.get_logger().info(report_line(self.counts, self.timings_ms, self.chain))
        self.counts = Counter()
        self.timings_ms = {}

    def warn_if_no_info(self) -> None:
        """Warn once when frames come but the camera info does not."""
        now_s = time.monotonic()
        if self.first_frame_wall_s is None:
            self.first_frame_wall_s = now_s
        if self.has_warned_no_info or now_s - self.first_frame_wall_s < NO_INFO_WARN_S:
            return
        self.has_warned_no_info = True
        self.get_logger().warning(
            f"depth frames arrive but no camera info on {SMALL_INFO_TOPIC} after "
            f"{NO_INFO_WARN_S:.0f} s: every frame is skipped"
        )

    def held_counts(self) -> tuple[int, int]:
        return len(self.chain.held_sightings), len(self.chain.held_views)

    def count_placement(
        self, kind: str, held_before: tuple[int, int], started_s: float
    ) -> None:
        """Count a placement that just ran and what it took off the held lists."""
        self.time_ms("place", started_s)
        sightings_now, views_now = self.held_counts()
        self.counts[f"place_{kind}"] += 1
        self.counts["placed_sightings"] += held_before[0] - sightings_now
        self.counts["placed_views"] += held_before[1] - views_now
        self.log_decisions()

    def log_decisions(self) -> None:
        by_id = {tracked.object_id: tracked for tracked in self.chain.objects}
        for decision in self.chain.take_decisions():
            self.counts[f"decision_{decision.kind}"] += 1
            tracked = by_id.get(decision.object_id)
            self.get_logger().info(decision_line(decision, tracked))

    def base_in_odom(self, stamp) -> tuple[float, float, float] | None:
        """The robot's floor pose in `odom` at a stamp, or None if TF lacks it."""
        try:
            found = self.tf_buffer.lookup_transform(
                "odom", "base_footprint", Time.from_msg(stamp), TF_WAIT
            )
        except (
            tf2_ros.LookupException,
            tf2_ros.ExtrapolationException,
            tf2_ros.ConnectivityException,
        ) as error:
            self.get_logger().warning(f"no odom pose at a stamp: {error}")
            return None
        return floor_pose(found.transform.translation, found.transform.rotation)

    def start_chain(self, start_s: float) -> bool:
        """Make the chain at the first key scan, once the camera's pose is known."""
        try:
            found = self.tf_buffer.lookup_transform(
                "base_footprint", "camera_link", Time(), TF_WAIT
            )
        except (
            tf2_ros.LookupException,
            tf2_ros.ExtrapolationException,
            tf2_ros.ConnectivityException,
        ) as error:
            self.get_logger().warning(f"no camera pose yet: {error}")
            return False
        self.chain = LiveChain(start_s, full_matrix(found.transform), self.tuning)
        if self.structure_map is not None:
            self.chain.set_map(self.structure_map)
        self.get_logger().info("first key scan: discovery started")
        return True

    def take_key_scan(self, pose: PoseWithCovarianceStamped) -> None:
        self.counts["scan_in"] += 1
        scan_s = stamp_s(pose.header)
        odom_pose = self.base_in_odom(pose.header.stamp)
        if odom_pose is None:
            self.counts["scan_no_tf"] += 1
            return
        if self.chain is None and not self.start_chain(scan_s - 1e-3):
            return
        if scan_s <= self.chain.track.last_stamp_s:
            self.counts["scan_stale"] += 1
            self.get_logger().warning(
                f"key scan at {scan_s:.3f} is not after the last one placed; skipped"
            )
            return
        map_pose = floor_pose(pose.pose.pose.position, pose.pose.pose.orientation)
        scan = KeyScan(scan_s, odom_pose, map_pose)
        self.counts["scan_added"] += 1
        held_before, started_s = self.held_counts(), time.monotonic()
        self.chain.add_key_scan(scan)
        self.count_placement("key", held_before, started_s)
        self.publish_state()

    def take_map(self, grid: OccupancyGrid) -> None:
        """Judge every object against slam's newest map."""
        self.counts["map_in"] += 1
        origin = grid.info.origin
        if abs(origin.orientation.z) > 1e-6 or abs(origin.orientation.x) > 1e-6:
            raise ValueError(f"{MAP_TOPIC}'s origin is rotated; expected none")
        started_s = time.monotonic()
        values = np.array(grid.data, dtype=np.int8).reshape(
            grid.info.height, grid.info.width
        )
        self.structure_map = StructureMap.from_grid(
            values, grid.info.resolution, (origin.position.x, origin.position.y)
        )
        if self.chain is None:
            return
        self.chain.set_map(self.structure_map)
        self.time_ms("map", started_s)
        self.log_decisions()
        self.publish_state()

    def take_depth(self, depth: Image) -> None:
        self.frame_count += 1
        self.counts["frame_in"] += 1
        if self.small_info is None:
            self.counts["frame_no_info"] += 1
            self.warn_if_no_info()
            return
        if self.chain is None:
            self.counts["frame_no_chain"] += 1
            return
        if self.frame_count % self.every_n:
            self.counts["frame_thinned"] += 1
            return
        if depth.encoding != "16UC1":
            raise ValueError(f"depth encoding is {depth.encoding}, expected 16UC1")
        odom_pose = self.base_in_odom(depth.header.stamp)
        if odom_pose is None:
            self.counts["frame_no_tf"] += 1
            return
        depth_mm = np.frombuffer(depth.data, np.uint16).reshape(
            depth.height, depth.width
        )
        frame_s = stamp_s(depth.header)
        started_s = time.monotonic()
        self.counts["proposed"] += self.chain.add_frame(
            frame_s,
            planar_matrix(*odom_pose),
            depth_mm,
            depth_intrinsics(self.small_info, depth.width),
        )
        self.time_ms("frame", started_s)
        self.counts["frame_used"] += 1
        held_before, started_s = self.held_counts(), time.monotonic()
        if self.chain.place_if_idle(frame_s):
            self.count_placement("idle", held_before, started_s)
            self.publish_state()

    def publish_state(self) -> None:
        """Every object, as the message and as markers."""
        stamp = self.get_clock().now().to_msg()
        found = DiscoveredObjectArray(
            objects=[object_message(tracked) for tracked in self.chain.objects]
        )
        found.header.frame_id, found.header.stamp = "map", stamp
        self.objects.publish(found)
        self.publish_markers(stamp)

    def publish_markers(self, stamp) -> None:
        array = MarkerArray(markers=[Marker(action=Marker.DELETEALL)])
        for tracked in self.chain.objects:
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
            array.markers.append(body)
            if colour is not GREY:
                array.markers.append(label_marker(tracked, body.header))
        self.markers.publish(array)
        self.counts["markers"] += 1


def main() -> None:
    """Run at low priority, with one maths thread: the matrices are 4x4, and
    OpenBLAS's thread per core only competed with the rest of the stack."""
    os.nice(NICENESS)
    threadpool_limits(limits=1, user_api="blas")
    rclpy.init()
    node = DiscoveryNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
