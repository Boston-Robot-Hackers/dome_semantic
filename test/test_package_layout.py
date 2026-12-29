#!/usr/bin/env python3
# test_package_layout — the package's import rule, read from the source
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license
"""Which subpackage may import which (F44), and that every import inside
the package names something that exists. Reads the source with `ast`, so it
needs neither ROS nor the modules' own dependencies."""

import ast
from pathlib import Path

import pytest

PACKAGE = "dome_semantic"
PACKAGE_ROOT = Path(__file__).parent.parent / PACKAGE

# For each part, the parts it may import. `ros` may import all of them.
MAY_IMPORT = {
    "tracker": {"tracker"},
    "model_service": {"model_service"},
    "discovery.frame": {"discovery.frame"},
    "discovery.catalogue": {"discovery.frame", "discovery.catalogue"},
    "discovery.pipeline": {"discovery.frame", "discovery.catalogue"},
    "discovery.naming": {
        "discovery.frame",
        "discovery.catalogue",
        "discovery.naming",
        "model_service",
    },
    "discovery.record": {
        "discovery.frame",
        "discovery.catalogue",
        "discovery.naming",
        "discovery.record",
        "model_service",
    },
}
ROS_PART = "ros"
ROS_MODULES = ("rclpy", "rosbag2_py", "tf2_ros", "tf2_geometry_msgs", "launch")


def module_name(path: Path) -> str:
    return ".".join(path.relative_to(PACKAGE_ROOT.parent).with_suffix("").parts)


def part_of(module: str) -> str:
    """The part a module of the package belongs to: its first folder, or
    its first two under `discovery`."""
    names = module.split(".")[1:]
    depth = 2 if names[0] == "discovery" else 1
    return ".".join(names[:depth])


def imports_of(path: Path) -> list[tuple[str, list[str]]]:
    """Out: per import statement, the module and the names taken from it."""
    found = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom):
            found.append((node.module, [alias.name for alias in node.names]))
        elif isinstance(node, ast.Import):
            found.extend((alias.name, []) for alias in node.names)
    return found


def top_level_names(path: Path) -> set[str]:
    names = set()
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            names.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign):
            names.add(node.target.id)
        elif hasattr(node, "name"):
            names.add(node.name)
    return names


def path_of(module: str) -> Path:
    """The file or folder a dotted module name of this repo stands for."""
    base = PACKAGE_ROOT.parent.joinpath(*module.split("."))
    return base if base.is_dir() else base.with_suffix(".py")


SOURCES = sorted(p for p in PACKAGE_ROOT.rglob("*.py") if p.name != "__init__.py")
TESTS = sorted(Path(__file__).parent.glob("*.py"))


@pytest.mark.parametrize("path", SOURCES, ids=module_name)
def test_a_part_imports_only_the_parts_it_may(path):
    part = part_of(module_name(path))
    if part == ROS_PART:
        return
    imported = {
        part_of(module)
        for module, _ in imports_of(path)
        if module.startswith(PACKAGE + ".")
    }
    assert imported <= MAY_IMPORT[part]


@pytest.mark.parametrize("path", SOURCES, ids=module_name)
def test_only_the_ros_part_imports_ros(path):
    if part_of(module_name(path)) == ROS_PART:
        return
    ros_imports = [
        module
        for module, _ in imports_of(path)
        if module.startswith(ROS_MODULES) or module.split(".")[0].endswith("_msgs")
    ]
    assert ros_imports == []


@pytest.mark.parametrize("path", SOURCES + TESTS, ids=lambda path: path.name)
def test_every_import_inside_the_package_exists(path):
    for module, names in imports_of(path):
        if module != PACKAGE and not module.startswith(PACKAGE + "."):
            continue
        target = path_of(module)
        assert target.exists(), module
        if target.is_dir():
            missing = [
                name for name in names if not path_of(f"{module}.{name}").exists()
            ]
        else:
            missing = sorted(set(names) - top_level_names(target))
        assert missing == [], module
