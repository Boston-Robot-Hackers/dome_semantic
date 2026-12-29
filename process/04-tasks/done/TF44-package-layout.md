# TF44 Package layout: one subpackage per Subsystem (F44)

**Date Created:** 2026-12-29

## Status

| Step | Title | Status |
|---|---|---|
| TF44.0 | `tracker/` | done (2026-12-29) |
| TF44.1 | `discovery/` subpackages and `pipeline.py` | done (2026-12-29) |
| TF44.2 | `status_of` out of the orchestrator; `FrameVerdict` | done (2026-12-29) |
| TF44.3 | `ros/` | done (2026-12-29) |
| TF44.4 | Packaging, tests' imports and docs that name a path | done (2026-12-29) |
| TF44.5 | Tests: the import rule | done (2026-12-29) |
| TF44.6 | Explainers: four Subsystems and the overview | done (2026-12-29); the figure is in `img/`, accepted by the user (2026-12-29) |
| TF44.7 | Run the full suite where ROS is installed | done (2026-12-29): on the Pi with ROS sourced and the base stack running, `/usr/bin/python3 -m pytest test/`: all 20 test files imported, 401 passed, 0 failed |

## TF44.0 — `tracker/`

**Description**: Move the ten tracker modules listed in F44 into
`dome_semantic/tracker/`, with `git mv`, and fix every import.

**Test**: the existing tracker tests pass unchanged apart from imports.

## TF44.1 — `discovery/` subpackages and `pipeline.py`

**Description**: Move the discovery modules into `frame/`, `catalogue/`,
`naming/` and `record/`; rename `label_free_discovery_pipeline.py` to
`pipeline.py`; move `models/` under `frame/`.

**Test**: the existing discovery tests pass unchanged apart from imports;
`load_judge` still finds the shipped classifier.

## TF44.2 — `status_of` out of the orchestrator; `FrameVerdict`

**Description**: `dropped` and `status_of` move to
`discovery/catalogue/status.py`, so `naming`, `run_record`, `telemetry` and
`discovery_messages` no longer import the pipeline. `see_through.Verdict`
becomes `FrameVerdict`: `object_filter.Verdict` is a different record.

**Test**: covered by the existing `status_of` tests and by TF44.5.

## TF44.3 — `ros/`

**Description**: Move both nodes, `discovery_messages`, `tf_adapter`,
`tracker_params` and `telemetry` into `dome_semantic/ros/`. The two
`console_scripts` keep their names.

**Test**: the node tests, which need ROS (TF44.7).

**Added while doing it**: `model_service/time_h0.py` reads a recording with
`rclpy`, so it moved to `ros/` too. It is now run as `python3 -m
dome_semantic.ros.time_h0`.

## TF44.4 — Packaging, tests' imports and docs that name a path

**Description**: `setup.py` (`package_data`, entry points), the tests'
imports and patch targets, `README.md`, `spec.md`, `notes.md` and
`current.md` where they name a module path.

**Test**: none of its own; the suite and `ruff check`.

## TF44.5 — Tests: the import rule

**Description**: One test reads every module's imports and fails on any
that breaks F44's import rule.

**Test**: is the test.

**Done**: `test/test_package_layout.py`. It also checks that every import
inside the package, in the source and in the tests, names a module and a
name that exist. That covers the 8 test files that cannot be imported
without ROS. On the Mac: 328 passed, the same 8 files not importable as
before the move (196 passed then, before the 132 layout cases).

## TF44.6 — Explainers: four Subsystems and the overview

**Description**: Merge the seven discovery explainers into the four of
F44's table, by `.claude/algorithm.md`; rewrite the overview; build the
PDFs; remove the docs and PDFs they replace.

**Test**: not feasible; checked by reading against the source.

**State**: written and checked by script (anchors, links, listing line
numbers, paths). Pages: *Finding Candidates in a Frame* 16 without its missing figure, *Building the
Catalog* 24, *Naming Objects* 12, *Scoring a Run* 7, overview 2.

- Checked against commit `11a16f9`, the commit of the move.
- `img/judging-candidates-tiles-room2.png` is now in the repo (the user:
  "figure is ok", 2026-12-29). The PDF of *Finding Candidates in a Frame*
  is still not built: no Node.js on the Pi.

## TF44.7 — Run the full suite where ROS is installed

**Description**: This machine has no ROS: 8 of the 20 test files cannot be
imported here. Run `colcon test` on the VM or the robot.

**Test**: is the test run.
