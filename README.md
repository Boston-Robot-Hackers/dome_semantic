# dome_semantic

The semantic map for the DOME robot: it keeps a list of the objects around
the robot, each with a position in the SLAM `map` frame. It is a ROS 2
package (Kilted) that runs on the robot's Raspberry Pi 5.

The package is neutral. It depends only on `dome_semantic_msgs` and TF, so
`dome_nav` never depends on it and it never depends on `dome_nav`. The lead
repo of the DOME project is `dome2`.

## What it does

It has two units. A run uses one of them, never both.

| Unit | What it does | Input | Output |
|---|---|---|---|
| `semantic_map` | Keeps the detections of known classes (cans, cups) as confirmed targets, and saves them per map | 3D detections from `dome_vision` | `SemanticTargetArray` on `/semantic/targets` |
| `discovery` | Finds whatever stands on the floor, with no list of classes | the depth camera, odometry, and the SLAM system's key scans and map | the discovered objects on `/semantic/discovered` |

Discovery can also name each object it finds. Naming is off by default. When
it is on, a small picture of each object, and nothing around it, is sent
over the internet to Roboflow's hosted models.

## Build

```bash
cd ~/ros2_ws
colcon build --packages-select dome_semantic_msgs dome_semantic
```

## Run

The launch file starts only this package's own nodes. The camera, SLAM and
the base are started by other DOME packages.

```bash
bl dome_semantic robot.launch.py --map_name <name>
bl dome_semantic robot.launch.py --unit discovery
```

To have discovery name the objects, start the model server first, with a
Roboflow API key in the environment:

```bash
ROBOFLOW_API_KEY=<key> python3 -m dome_semantic.model_service.roboflow_models
bl dome_semantic robot.launch.py --unit discovery --model_server_url http://127.0.0.1:8765
```

## Test

```bash
/usr/bin/python3 -m pytest test/
```

## Where to read more

| What | Where |
|---|---|
| What the package is meant to do | `process/02-doc/spec.md` |
| How discovery works, one document per subpackage of `dome_semantic/discovery/` | `process/06-algorithms/`, starting with `label-free-discovery-overview.md` |
| The can and cup tracker, module by module | `process/01-literate/`, starting with `00-overview.md` |
| Results of recorded and live runs | `process/04-tasks/results/` and `process/07-runs/` |

## License

MIT. See [LICENSE](LICENSE).
