import os
import pathlib

import pytest

# Tests that start a node must not reach a robot stack running on this
# machine: they use their own ROS domain and stay on this host. Set before
# rclpy is imported by any test.
TEST_DOMAIN_ID = "96"
os.environ["ROS_DOMAIN_ID"] = TEST_DOMAIN_ID
os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"


@pytest.fixture(autouse=True)
def set_repo_root_cwd():
    """Run every test with cwd = package root so relative paths like
    'examples/configs/class_profiles.yaml' resolve correctly."""
    repo_root = pathlib.Path(__file__).parent.parent
    original = os.getcwd()
    os.chdir(repo_root)
    yield
    os.chdir(original)
