#!/usr/bin/env python3
# discovery_node — label-free object discovery live, shown as RViz markers
# Author: Pito Salas and Claude Code
# Version: 14
# Created: 2026-12-20
# Updated: 2026-12-30
# Open Source Under MIT license
"""The robot's node for Label-Free Discovery.

Feeds `discovery.pipeline.LabelFreeDiscoveryPipeline` from the robot and publishes every
object it holds, with its status and counts, as a `DiscoveredObjectArray`
on `/semantic/discovered`, after each placement and each new map. It also
draws them on `/semantic/discovered/markers` in `map`, coloured by status
(`discovery_messages`). Ids stay with an object for the run.

Parameters that set the pace: `every_n` (default 5) uses one depth image in
that many; `idle_s` (default 10.0) is how long with no key scan before what
is held is placed anyway.

Telemetry, in the log (`discovery.telemetry`): every 10 s one summary
line, and one line per decision as it is made. A warning comes once when
depth frames arrive without the camera info.

Naming is off unless the `model_server_url` param is set, since it sends
images of the house to a hosted model. With it, the colour image is read
too, one or two views of each promoted object go to that server
(`discovery.naming`), and the name is published with the object.

With an object classifier (`discovery.frame.object_filter.load_judge`: the
`classifier_path` param, or the one shipped when it is empty), each
candidate is judged from the colour image:

- `object_filter` (default on): only accepted candidates are placed. The
  colour image is then read whether or not naming is on; with naming off
  no candidate is cut out of it for naming. A warning comes
  once when a whole report period's frames had no colour image, since none
  of their candidates is placed.
- `classifier_views` (default on): with naming on, the views sent are the
  highest-scoring ones.

With no classifier, both are off and the node says so once.

With the `run_folder` param set, the run is kept there for scoring
(`discovery.run_record`): the object list at every report and once more at
shutdown, each candidate's verdict, and each crop sent with its answer.

Inputs: `/oak/depth` (16UC1 mm), `/oak/depth_small/camera_info` (the full
image's pinhole numbers are scaled up from it), slam's `/pose` (one message
per key scan) and `/map`, and TF (`odom -> base_footprint`, `base_footprint
-> camera_link`). When the colour image is read: `/oak/image/compressed` and
`/oak/camera_info`.

Frames before slam's first key scan are skipped: the correction before it
is not known when the node starts after slam. Started by `robot.launch.py
--unit discovery`.
"""

import os
import threading
import time
from collections import Counter, deque
from pathlib import Path

import numpy as np
import rclpy
import tf2_ros
from dome_semantic_msgs.msg import DiscoveredObjectArray
from geometry_msgs.msg import PoseWithCovarianceStamped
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
from sensor_msgs.msg import CameraInfo, CompressedImage, Image
from threadpoolctl import threadpool_limits
from visualization_msgs.msg import Marker, MarkerArray

from dome_semantic.discovery.catalogue.placement import KeyScan, planar_matrix
from dome_semantic.discovery.catalogue.structure import StructureMap
from dome_semantic.discovery.frame.crops import ColourFrame
from dome_semantic.discovery.frame.object_filter import (
    ClassifierUnavailable,
    ObjectFilter,
    load_judge,
)
from dome_semantic.discovery.naming.naming import ObjectNamer
from dome_semantic.discovery.pipeline import (
    LabelFreeDiscoveryPipeline,
    LiveTuning,
)
from dome_semantic.discovery.record.run_record import RunRecord
from dome_semantic.model_service.client import ModelClient
from dome_semantic.ros.discovery_messages import (
    colour_intrinsics,
    depth_intrinsics,
    floor_pose,
    full_matrix,
    object_markers,
    object_message,
    stamp_s,
)
from dome_semantic.ros.telemetry import (
    decision_line,
    naming_line,
    report_line,
    verdicts_line,
)

DEPTH_TOPIC = "/oak/depth"
SMALL_INFO_TOPIC = "/oak/depth_small/camera_info"
COLOUR_TOPIC = "/oak/image/compressed"
COLOUR_INFO_TOPIC = "/oak/camera_info"
KEY_SCAN_TOPIC = "/pose"
MAP_TOPIC = "/map"
OBJECTS_TOPIC = "/semantic/discovered"
MARKER_TOPIC = "/semantic/discovered/markers"
# slam latches its map: a late subscriber still gets the last one.
MAP_QOS = QoSProfile(
    depth=1,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    reliability=ReliabilityPolicy.RELIABLE,
)
# odometry TF lags the camera by up to about 150 ms.
TF_WAIT = Duration(seconds=0.3)
# Below the stack: at normal priority this node delayed rosbridge, and with
# it the pad's /joy, enough for the robot to stutter.
NICENESS = 10
REPORT_PERIOD_S = 10.0
# Frames arriving this long with no camera info is a stall worth a warning.
NO_INFO_WARN_S = 5.0
NAMING_PERIOD_S = 1.0
# Colour pictures kept until their depth frame comes, which is just after.
COLOUR_FRAMES_KEPT = 15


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
        self.pipeline: LabelFreeDiscoveryPipeline | None = None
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
        self.colour_info: CameraInfo | None = None
        self.colour_pictures: deque[CompressedImage] = deque(maxlen=COLOUR_FRAMES_KEPT)
        self.namer: ObjectNamer | None = None
        self.record: RunRecord | None = None
        run_folder = self.declare_parameter("run_folder", "").value
        if run_folder:
            self.record = RunRecord(Path(run_folder).expanduser())
            self.get_logger().info(f"the run is kept in {self.record.folder}")
        server_url = self.declare_parameter("model_server_url", "").value
        if server_url:
            self.start_naming(server_url)
        self.object_filter: ObjectFilter | None = None
        self.has_warned_no_colour = False
        self.start_judging()
        self.get_logger().info("waiting for slam's first key scan on /pose")

    def start_naming(self, server_url: str) -> None:
        self.namer = ObjectNamer(ModelClient(server_url))
        self.subscribe_colour()
        self.create_timer(NAMING_PERIOD_S, self.update_names)
        self.get_logger().info(f"naming on: crops go to {server_url}")

    def start_judging(self) -> None:
        """Set up the object filter and the choice of views, if wanted and
        there is a classifier."""
        wants_filter = self.declare_parameter("object_filter", True).value
        wants_views = self.declare_parameter("classifier_views", True).value
        classifier_path = self.declare_parameter("classifier_path", "").value
        if not (wants_filter or wants_views):
            return
        try:
            judge = load_judge(classifier_path)
        except ClassifierUnavailable as error:
            self.get_logger().warning(
                f"no object classifier ({error}): the object filter and the "
                f"choice of views are off"
            )
            return
        is_choosing_views = wants_views and self.namer is not None
        if is_choosing_views:
            self.namer.by_score = True
        if wants_filter or is_choosing_views:
            self.object_filter = ObjectFilter(judge, wants_filter)
            if self.namer is None:
                self.subscribe_colour()
        self.get_logger().info(
            f"object classifier loaded: filter {'on' if wants_filter else 'off'}, "
            f"choice of views {'on' if is_choosing_views else 'off'}"
        )

    def subscribe_colour(self) -> None:
        self.create_subscription(
            CameraInfo,
            COLOUR_INFO_TOPIC,
            self.take_colour_info,
            qos_profile_sensor_data,
        )
        self.create_subscription(
            CompressedImage,
            COLOUR_TOPIC,
            self.take_colour,
            qos_profile_sensor_data,
        )

    def take_colour_info(self, info: CameraInfo) -> None:
        self.colour_info = info

    def take_colour(self, picture: CompressedImage) -> None:
        self.colour_pictures.append(picture)

    def update_names(self) -> None:
        """Take the names that have come, and ask for the ones missing."""
        if self.pipeline is None:
            return
        results = self.namer.update(self.pipeline.objects)
        for result in results:
            self.get_logger().info(naming_line(result))
            if self.record is not None:
                self.record.save_naming(result)
        if any(result.naming is not None for result in results):
            self.publish_state()

    def colour_frame(self, stamp) -> ColourFrame | None:
        """The colour picture with a depth frame's stamp; the camera gives both
        the same one. None when nothing reads it, or when it did not come."""
        if self.namer is None and self.object_filter is None:
            return None
        picture = next(
            (p for p in self.colour_pictures if p.header.stamp == stamp), None
        )
        if picture is None or self.colour_info is None:
            self.counts["frame_no_colour"] += 1
            return None
        return ColourFrame(bytes(picture.data), colour_intrinsics(self.colour_info))

    def spin_tf(self) -> None:
        """Deliver TF; daemon and never joined, as in semantic_map_node."""
        try:
            self.tf_executor.spin()
        except ExternalShutdownException:
            pass

    def destroy_node(self) -> None:
        if self.namer is not None:
            self.namer.close()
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
        self.warn_if_no_colour()
        self.get_logger().info(report_line(self.counts, self.timings_ms, self.pipeline))
        self.save_object_list()
        self.counts = Counter()
        self.timings_ms = {}

    def save_object_list(self) -> None:
        """Keep the objects as they stand, when there is a run folder and
        discovery has started."""
        if self.record is None or self.pipeline is None:
            return
        names = {} if self.namer is None else self.namer.names
        self.record.save_objects(self.pipeline.objects, names)

    def warn_if_no_colour(self) -> None:
        """Warn once when the filter is on and a whole report period's frames
        had no colour image: none of their candidates is placed."""
        is_filtering = self.object_filter and self.object_filter.is_filtering
        used = self.counts["frame_used"]
        if not is_filtering or self.has_warned_no_colour or not used:
            return
        if self.counts["frame_no_colour"] < used:
            return
        self.has_warned_no_colour = True
        self.get_logger().warning(
            f"no colour image on {COLOUR_TOPIC} with {COLOUR_INFO_TOPIC} for any "
            f"frame used: the object filter places nothing"
        )

    def log_verdicts(self) -> None:
        """Count, log, keep and time what the classifier said about a frame."""
        verdicts = self.pipeline.take_verdicts()
        if not verdicts:
            return
        self.counts.update(f"judged_{verdict.kind}" for verdict in verdicts)
        self.get_logger().debug(verdicts_line(verdicts))
        if self.record is not None:
            self.record.save_verdicts(verdicts)
        for name, spent_ms in self.object_filter.last_ms.items():
            self.timings_ms.setdefault(name, []).append(spent_ms)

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
        return len(self.pipeline.held_sightings), len(self.pipeline.held_views)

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
        by_id = {tracked.object_id: tracked for tracked in self.pipeline.objects}
        for decision in self.pipeline.take_decisions():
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

    def start_pipeline(self, start_s: float) -> bool:
        """Make the pipeline at the first key scan, once the camera's pose is known."""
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
        self.pipeline = LabelFreeDiscoveryPipeline(
            start_s,
            full_matrix(found.transform),
            self.tuning,
            self.object_filter,
            is_cropping=self.namer is not None,
        )
        if self.structure_map is not None:
            self.pipeline.set_map(self.structure_map)
        self.get_logger().info("first key scan: discovery started")
        return True

    def take_key_scan(self, pose: PoseWithCovarianceStamped) -> None:
        self.counts["scan_in"] += 1
        scan_s = stamp_s(pose.header)
        odom_pose = self.base_in_odom(pose.header.stamp)
        if odom_pose is None:
            self.counts["scan_no_tf"] += 1
            return
        if self.pipeline is None and not self.start_pipeline(scan_s - 1e-3):
            return
        if scan_s <= self.pipeline.track.last_stamp_s:
            self.counts["scan_stale"] += 1
            self.get_logger().warning(
                f"key scan at {scan_s:.3f} is not after the last one placed; skipped"
            )
            return
        map_pose = floor_pose(pose.pose.pose.position, pose.pose.pose.orientation)
        scan = KeyScan(scan_s, odom_pose, map_pose)
        self.counts["scan_added"] += 1
        held_before, started_s = self.held_counts(), time.monotonic()
        self.pipeline.add_key_scan(scan)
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
        if self.pipeline is None:
            return
        self.pipeline.set_map(self.structure_map)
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
        if self.pipeline is None:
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
        self.counts["proposed"] += self.pipeline.add_frame(
            frame_s,
            planar_matrix(*odom_pose),
            depth_mm,
            depth_intrinsics(self.small_info, depth.width),
            self.colour_frame(depth.header.stamp),
        )
        self.time_ms("frame", started_s)
        self.log_verdicts()
        self.counts["frame_used"] += 1
        held_before, started_s = self.held_counts(), time.monotonic()
        if self.pipeline.place_if_idle(frame_s):
            self.count_placement("idle", held_before, started_s)
            self.publish_state()

    def publish_state(self) -> None:
        """Every object, as the message and as markers."""
        stamp = self.get_clock().now().to_msg()
        found = DiscoveredObjectArray(
            objects=[
                object_message(tracked, self.naming_of(tracked))
                for tracked in self.pipeline.objects
            ]
        )
        found.header.frame_id, found.header.stamp = "map", stamp
        self.objects.publish(found)
        self.publish_markers(stamp)

    def naming_of(self, tracked):
        return None if self.namer is None else self.namer.names.get(tracked.object_id)

    def publish_markers(self, stamp) -> None:
        array = MarkerArray(markers=[Marker(action=Marker.DELETEALL)])
        for tracked in self.pipeline.objects:
            array.markers.extend(
                object_markers(tracked, stamp, self.naming_of(tracked))
            )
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
        # The timer's last save may be a whole report period old.
        node.save_object_list()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
