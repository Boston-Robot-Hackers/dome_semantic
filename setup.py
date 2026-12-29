from glob import glob

from setuptools import find_packages, setup

package_name = "dome_semantic"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    # The object classifier, beside the module that loads it.
    package_data={"dome_semantic.discovery.frame": ["models/*.onnx"]},
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
        ("share/" + package_name + "/config", glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    # colcon test runs pytest only if it is declared here.
    extras_require={"test": ["pytest"]},
    zip_safe=True,
    maintainer="pitosalas",
    maintainer_email="pitosalas@gmail.com",
    description="Semantic map (confirmed object tracking) for the DOME robot.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "semantic_map_node = dome_semantic.ros.semantic_map_node:main",
            "discovery_node = dome_semantic.ros.discovery_node:main",
        ],
    },
)
