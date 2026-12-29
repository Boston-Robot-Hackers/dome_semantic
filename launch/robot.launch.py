#!/usr/bin/env python3
# robot.launch.py — dome_semantic on the physical robot: one unit per launch
# Author: Pito Salas and Claude Code
# Version: 6
# Created: 2026-11-18
# Updated: 2026-12-29
# Open Source Under MIT license
#
# Usage:
#   bl dome_semantic robot.launch.py --map_name <name>
#   bl dome_semantic robot.launch.py --map_name <name> --static_map_odom true
#   bl dome_semantic robot.launch.py --unit discovery
#   bl dome_semantic robot.launch.py --unit discovery \
#       --model_server_url http://127.0.0.1:8765 \
#       --run_folder ~/.dome/discovery_runs/<name>
#   bl dome_semantic robot.launch.py --unit discovery \
#       --object_filter false --classifier_views false
"""Start one of dome_semantic's units: `semantic_map` or `discovery`.

- `semantic_map` (the default): `semantic_map_node`, which keeps the
  can/cup detections as confirmed targets. It always gets the installed
  `config/semantic_map.yaml` and `config/class_profiles.yaml` (F34); without
  them every tracker param keeps its dataclass default, which leaves PASA
  off.
- `discovery`: `discovery_node`, Label-Free Discovery (F39). It sets its own
  low priority. A run uses one unit, never both (2026-12-20).

No OAK-D, SLAM, or Nav2. Per stack/launch_conventions.md this file starts
only dome_semantic's own nodes, one unit per call, as dome_nav's
`--unit`; dome2 combines it with other packages.
"""

from better_launch import BetterLaunch, launch_this

UNITS = ("semantic_map", "discovery")


@launch_this(ui=True)
def robot_launch(
    unit: str = "semantic_map",
    map_name: str = "",
    publish_every_n: int = 5,
    static_map_odom: bool = False,
    model_server_url: str = "",
    run_folder: str = "",
    object_filter: bool = True,
    classifier_views: bool = True,
    classifier_path: str = "",
):
    """Start one unit, plus an identity map→odom TF if asked.

    unit is "semantic_map" or "discovery".

    map_name is required by "semantic_map" because it keys persistence
    (`~/.dome/semantic_maps/<map_name>.json`); the node's own "unknown" default
    would silently share one file across maps.

    publish_every_n is passed to semantic_map_node as its param of the same
    name. "discovery" saves nothing, so it takes neither.

    model_server_url is for "discovery": the model server that names the
    objects, started separately. Empty, no picture is sent anywhere.

    run_folder is for "discovery": where the run is kept for scoring (the
    object list, and each crop sent for a name). Empty, nothing is kept.

    object_filter, classifier_views and classifier_path are for "discovery":
    with an object classifier, whether only the candidates it accepts are
    placed, and whether naming sends the views it scores highest.
    classifier_path is another classifier file than the one shipped with the
    package; with no classifier to load, both are off whatever they say.

    static_map_odom also starts an identity `map→odom` static transform, the
    no-SLAM setup for bench checks. Never combine it with SLAM: both would
    publish `map→odom`.
    """
    if unit not in UNITS:
        raise ValueError(f"unit is {unit!r}; expected one of {', '.join(UNITS)}")
    if unit == "semantic_map" and not map_name:
        raise ValueError(
            "map_name is required: bl dome_semantic robot.launch.py --map_name <name>"
        )

    bl = BetterLaunch()

    if static_map_odom:
        bl.node(
            "tf2_ros",
            "static_transform_publisher",
            name="map_odom_identity",
            cmd_args=["--frame-id", "map", "--child-frame-id", "odom"],
        )

    if unit == "discovery":
        bl.node(
            "dome_semantic",
            "discovery_node",
            name="discovery_node",
            params={
                "model_server_url": model_server_url,
                "run_folder": run_folder,
                "object_filter": object_filter,
                "classifier_views": classifier_views,
                "classifier_path": classifier_path,
            },
        )
        return

    bl.node(
        "dome_semantic",
        "semantic_map_node",
        name="semantic_map",
        params={
            "map_name": map_name,
            "publish_every_n": publish_every_n,
            "class_profile_path": bl.find("dome_semantic", "class_profiles.yaml"),
        },
        param_files=bl.find("dome_semantic", "semantic_map.yaml"),
        ros_waittime=30.0,
    )
