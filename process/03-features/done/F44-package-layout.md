# F44 — Package layout: one subpackage per Subsystem

**Priority**: Medium

**Date Created:** 2026-12-29

**Done:** yes

**Tasks File Created:** yes

**Tests Written:** yes

**Test Passing:** yes

**Description**: Reorganize `dome_semantic/` into subpackages chosen for
cohesion and decoupling, and redraw the explainers in
`process/06-algorithms/` to match: one Subsystem per subpackage. No change
of behaviour.

## Why

- The root mixes the label-based tracker, both ROS nodes and discovery's
  message adapters. The tracker and discovery share no data.
- `discovery/` is 14 files in one folder. The explainers cut it into 7
  Subsystems, finer than the code: the orchestrator file appears in 6 of
  the 7 *Where it lives* tables, `objects.py` in 3.
- Four modules import the orchestrator only to get `status_of`.

## Layout

```
dome_semantic/
  tracker/        world_tracker, association, targets, target_merge,
                  class_profiles, size_estimate, embedding_similarity,
                  geometry, tracker_config, semantic_persistence
  discovery/
    pipeline.py   the order of the steps (was label_free_discovery_pipeline.py)
    frame/        proposer, tiles, object_filter, onnx_judge, crops, models/
    catalogue/    placement, objects, see_through, structure, status
    naming/       naming
    record/       run_record, scoring
  model_service/  unchanged
  ros/            semantic_map_node, discovery_node, discovery_messages,
                  tf_adapter, tracker_params, telemetry, time_h0
```

## Import rule

- `frame` imports no other part of the package.
- `catalogue` may import `frame`.
- `naming` may import `frame`, `catalogue` and `model_service`.
- `record` may import `frame`, `catalogue`, `naming` and `model_service`.
- `pipeline` may import `frame` and `catalogue`.
- `tracker` and `model_service` import no other part of the package.
- Only `ros/` imports `rclpy` or a ROS message package, and nothing imports
  `ros/`.

## Explainers

| Subpackage | Explainer | Replaces |
|---|---|---|
| `discovery/frame` | *Finding Candidates in a Frame* | proposing-candidates, judging-candidates, the Cropping stage of naming-objects |
| `discovery/catalogue` | *Building the Catalog* | placing-sightings-on-the-map, from-sightings-to-a-catalog, checking-objects |
| `discovery/naming` | *Naming Objects* | naming-objects, less Cropping |
| `discovery/record` | *Scoring a Run* | scoring-a-run |

The overview is rewritten for the four. The tracker gets no explainer in
this feature.

## Decisions

- **D1. Page limit: taken as recommended.** *Building the Catalog* has five
  stages and may pass the 10-page soft limit; it is not split again.
- **D2. Nodes: taken as recommended.** They move to `ros/`. The executables
  keep their names, so launch files do not change.
- **D3. `record/`: taken as recommended.** `run_record` and `scoring` share
  the saved-objects file and stay together.
- **D5. Taken (2026-12-29):** the docs' word for one of these is
  *Subsystem*, not *Mechanism*, and `.claude/algorithm.md` now defines it
  as one subpackage.
- **Dropped from the proposal:** passing `ACCEPT_SCORE` into `naming`.
  `naming` may import `frame` under the rule, so the import stays.
- **Left alone:** the two `Intrinsics` classes (`tracker/geometry.py`,
  `discovery/frame/proposer.py`). Merging them would couple the tracker to
  discovery.

## How to Demo

**Setup**: a built workspace with ROS.

**Steps**:
1. `colcon test --packages-select dome_semantic`
2. `ros2 run dome_semantic discovery_node` and `ros2 run dome_semantic
   semantic_map_node` start as before.

**Expected output**: every test passes, the layering test included; both
nodes start under their old names.

## Process Gate

The user approved the proposal and asked for it to be implemented
(2026-12-29).
