#!/usr/bin/env python3
# test_robot_launch — robot.launch.py wiring, checked against a fake BetterLaunch
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-11-18
# Updated: 2026-12-22
# Open Source Under MIT license

"""Runs the launch function against a fake BetterLaunch, so no process starts.

The @launch_this decorator launches immediately on import, so it is stripped
from the source before exec.
"""

import importlib.util
import inspect
import pathlib
from unittest.mock import MagicMock

import pytest
from better_launch.utils.click import DeclaredArg, get_click_options

LAUNCH_FILE = pathlib.Path(__file__).parent.parent / "launch" / "robot.launch.py"
CONFIG_DIR = pathlib.Path(__file__).parent.parent / "config"


def find_in_source_config(package: str, filename: str) -> str:
    """Stand-in for bl.find: resolve against the source tree's config/, which
    is what colcon installs to share/dome_semantic/config."""
    assert package == "dome_semantic"
    return str(CONFIG_DIR / filename)


def load_launch_function(fake_bl: MagicMock | None = None):
    src = LAUNCH_FILE.read_text().replace("@launch_this(ui=True)", "")
    spec = importlib.util.spec_from_loader("robot_launch_file", loader=None)
    module = importlib.util.module_from_spec(spec)
    # Launch files are scripts, not importable modules.
    exec(compile(src, str(LAUNCH_FILE), "exec"), module.__dict__)  # noqa: S102
    if fake_bl is not None:
        module.__dict__["BetterLaunch"] = fake_bl
    return module.__dict__["robot_launch"]


def launched_nodes(**launch_args) -> dict[str, dict]:
    """Return {node name: bl.node kwargs} for one run of the launch function."""
    fake_bl = MagicMock()
    fake_bl.return_value.find.side_effect = find_in_source_config
    load_launch_function(fake_bl)(**launch_args)
    node_calls = fake_bl.return_value.node.call_args_list
    return {call.kwargs["name"]: call.kwargs for call in node_calls}


def test_args_build_click_options():
    func = load_launch_function()
    declared = [
        DeclaredArg(name=name, ptype=param.annotation, default=param.default)
        for name, param in inspect.signature(func).parameters.items()
    ]
    get_click_options(declared)


def test_map_name_is_required():
    with pytest.raises(ValueError, match="map_name is required"):
        launched_nodes()


def test_node_gets_passed_params():
    nodes = launched_nodes(map_name="kitchen", publish_every_n=3)
    expected = {
        "map_name": "kitchen",
        "publish_every_n": 3,
        "class_profile_path": str(CONFIG_DIR / "class_profiles.yaml"),
    }
    assert nodes["semantic_map"]["params"] == expected


# Without these two files the node falls back to defaults and PASA is off.
def test_node_always_gets_tracker_config_files():
    node = launched_nodes(map_name="kitchen")["semantic_map"]
    assert node["param_files"] == str(CONFIG_DIR / "semantic_map.yaml")
    assert pathlib.Path(node["param_files"]).is_file()
    assert pathlib.Path(node["params"]["class_profile_path"]).is_file()


def test_static_map_odom_off_by_default():
    assert set(launched_nodes(map_name="kitchen")) == {"semantic_map"}


def test_static_map_odom_publishes_identity_map_to_odom():
    nodes = launched_nodes(map_name="kitchen", static_map_odom=True)
    assert nodes["map_odom_identity"]["cmd_args"] == [
        "--frame-id",
        "map",
        "--child-frame-id",
        "odom",
    ]


def test_unknown_unit_is_rejected():
    with pytest.raises(ValueError):
        launched_nodes(unit="cups", map_name="kitchen")


def test_discovery_unit_starts_only_discovery_without_a_map_name():
    fake_bl = MagicMock()
    load_launch_function(fake_bl)(unit="discovery")
    started = [call.args[:2] for call in fake_bl.return_value.node.call_args_list]
    assert started == [("dome_semantic", "discovery_node")]
    params = fake_bl.return_value.node.call_args.kwargs["params"]
    assert params["model_server_url"] == ""
