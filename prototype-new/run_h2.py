#!/usr/bin/env python3
# run_h2 — the baseline's association beside association by footprints
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-20
# Updated: 2026-12-20
# Open Source Under MIT license
"""Hypothesis H2 of the merged design, on one recording.

    PYTHONPATH=../prototypes:$PYTHONPATH python3 run_h2.py <bag_dir> <posegraph>
        <truth.csv> [--map map.yaml] [--picture out.png] [--every N]

It reuses `run_h1.py`'s cache of depth pictures, so the bag is read only for
its transforms.

1. Run the proposer again over the cached depth pictures, keeping each
   candidate's footprint (`footprints.py`). Check it gives the same
   candidates as the baseline's proposer. Cached in `cache/`.
2. Place the candidates through the corrected path.
3. Associate them twice: the baseline's gate, and footprint overlap.
4. Print the baseline's report for the gate, for footprints as the union
   of their cells, and for footprints as their core (`footprints.py`).
   With `--picture`, write `<stem>_gate.png`, `<stem>_union.png` and
   `<stem>_core.png`: each promoted object's footprint in its own colour,
   numbered as in the report. `--shares` adds one line for each other core
   share, to show how much the result depends on that guess.
"""

import argparse
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
from associate import AssociationTuning, associate
from bag_reader import Session
from footprints import (
    FootprintTuning,
    associate_footprints,
    map_cells,
    propose_with_footprints,
)
from posegraph_reader import corrected_odom_track, read_key_scans
from proposer import ProposerTuning
from run_h1 import CACHE_DIR, base_in_map_at, load_cache, sightings_from
from score_objects import (
    PICTURE_HALF_M,
    PICTURE_PX_PER_M,
    draw_grid,
    draw_walls,
    pixel,
    report,
    unlisted_objects,
    wall_mark,
)
from score_proposer import MATCH_RADIUS_M, read_truth
from structure_map import StructureMap


def build_footprints(cache: dict, session: Session, tuning: ProposerTuning) -> dict:
    """Every candidate of the cached frames, with its footprint, as arrays.

    Out: the same `cand_*` arrays as the depth cache, plus `cell_start` (C+1,)
    and `cells_xy_m` (K, 2): candidate c's cell centres, in the robot's
    frame, are rows cell_start[c] to cell_start[c+1].
    """
    intrinsics = session.depth_intrinsics(cache["depth_mm"].shape[2])
    rows, cells, starts = [], [], [0]
    for stamp_s, depth_mm in zip(cache["stamps_s"], cache["depth_mm"], strict=True):
        for found, cell_xy_m in propose_with_footprints(
            depth_mm, intrinsics, session.camera_in_base, tuning
        ):
            rows.append((stamp_s, found.x_m, found.y_m, found.size_m, found.height_m))
            cells.append(cell_xy_m)
            starts.append(starts[-1] + len(cell_xy_m))
    table = np.array(rows).reshape(-1, 5)
    return {
        "cand_stamp_s": table[:, 0],
        "cand_x_m": table[:, 1],
        "cand_y_m": table[:, 2],
        "cand_size_m": table[:, 3],
        "cand_height_m": table[:, 4],
        "cell_start": np.array(starts),
        "cells_xy_m": np.concatenate(cells) if cells else np.zeros((0, 2)),
    }


def load_footprints(cache: dict, session: Session, every_n: int) -> dict:
    """The footprint cache for this recording, built if missing."""
    path = CACHE_DIR / f"{session.bag_dir.name}-every{every_n}-footprints.npz"
    if not path.exists():
        np.savez(path, **build_footprints(cache, session, ProposerTuning()))
    return dict(np.load(path))


def check_same_candidates(cache: dict, footprints: dict) -> None:
    """Stop if the footprint proposer's candidates differ from the baseline's."""
    for key in ("cand_stamp_s", "cand_x_m", "cand_y_m", "cand_size_m"):
        if not np.allclose(cache[key], footprints[key]):
            raise SystemExit(f"footprint proposer differs from the baseline in {key}")
    print(f"Same {len(cache['cand_x_m'])} candidates as the baseline's proposer.")


def placed_footprints(footprints, session, odom_in_map, tuning: FootprintTuning):
    """The sightings with their footprints as map cells, through one path."""
    sightings = sightings_from(footprints, session, odom_in_map)
    starts = footprints["cell_start"]
    placed = []
    for index, sighting in enumerate(sightings):
        base_in_map = base_in_map_at(session, odom_in_map, sighting.stamp_s)
        cells_xy_m = footprints["cells_xy_m"][starts[index] : starts[index + 1]]
        placed.append((sighting, map_cells(cells_xy_m, base_in_map, tuning.cell_m)))
    return placed


def colour_for(number: int) -> tuple[int, int, int]:
    """A distinct, mid-bright colour for each object number."""
    hue = (number * 47) % 180
    swatch = np.uint8([[[hue, 200, 210]]])
    return tuple(int(value) for value in cv2.cvtColor(swatch, cv2.COLOR_HSV2BGR)[0, 0])


def draw_footprints(path: Path, objects, truth, walls, cells_of, cell_m: float):
    """A top-down picture: each promoted object's cells in its own colour.

    `cells_of(tracked)` gives an object's map cells. Numbers are those of
    the report's list of objects not on the sheet; objects on the sheet are
    labelled with the sheet's name.
    """
    side_px = int(2 * PICTURE_HALF_M * PICTURE_PX_PER_M)
    picture = np.full((side_px, side_px, 3), 255, np.uint8)
    draw_grid(picture)
    if walls is not None:
        draw_walls(picture, walls)
    numbers = {
        id(tracked): str(number)
        for number, tracked in enumerate(unlisted_objects(objects, truth), start=1)
    }
    promoted = [tracked for tracked in objects if tracked.is_promoted]
    for index, tracked in enumerate(promoted):
        colour = colour_for(index)
        for i, j in cells_of(tracked):
            corner = np.array([i, j]) * cell_m
            cv2.rectangle(picture, pixel(corner), pixel(corner + cell_m), colour, -1)
    for tracked in promoted:
        label = numbers.get(id(tracked))
        if label is None:
            label = min(
                truth, key=lambda s: np.linalg.norm(s.map_xy_m - tracked.xy_m)
            ).name
        corner = pixel(tracked.xy_m)
        for colour, width in (((255, 255, 255), 3), ((0, 0, 0), 1)):
            cv2.putText(
                picture, label, corner, cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, width
            )
    for scored in truth:
        cv2.circle(picture, pixel(scored.map_xy_m), 4, (255, 0, 0), -1)
    cv2.imwrite(str(path), picture)


def gate_cells(objects, placed, cell_m):
    """For the baseline's objects: the union of their sightings' cells."""
    by_sighting = {id(sighting): cells for sighting, cells in placed}

    def cells_of(tracked):
        union = set()
        for sighting in tracked.sightings:
            union |= by_sighting[id(sighting)]
        return union

    return cells_of


def print_summary(share: float, objects, truth, walls) -> None:
    """One line: listed objects found, and the promoted ones not listed."""
    promoted = [tracked for tracked in objects if tracked.is_promoted]
    found = sum(
        1
        for scored in truth
        if any(
            np.linalg.norm(tracked.xy_m - scored.map_xy_m) <= MATCH_RADIUS_M
            for tracked in promoted
        )
    )
    others = unlisted_objects(objects, truth)
    on_wall = sum(1 for tracked in others if wall_mark(tracked, walls))
    print(
        f"  share {share:4.2f}: listed found {found} of {len(truth)},"
        f" promoted {len(promoted)}, not listed {len(others)}"
        f" (on a wall {on_wall}, not {len(others) - on_wall})"
    )


def main() -> None:
    """Read the arguments, associate both ways, report both."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("bag_dir", type=Path)
    parser.add_argument("posegraph", type=Path)
    parser.add_argument("truth_csv", type=Path)
    parser.add_argument("--every", type=int, default=5)
    parser.add_argument("--map", type=Path)
    parser.add_argument("--picture", type=Path)
    parser.add_argument(
        "--shares", type=float, nargs="*", help="core shares to summarise as well"
    )
    args = parser.parse_args()
    session = Session(args.bag_dir)
    truth = read_truth(args.truth_csv)
    walls = StructureMap(args.map) if args.map else None
    cache = load_cache(session, args.every, ProposerTuning().left_margin_px)
    footprints = load_footprints(cache, session, args.every)
    check_same_candidates(cache, footprints)
    key_scans = read_key_scans(args.posegraph, session.base_in_odom)
    corrected = corrected_odom_track(key_scans, session.base_in_odom.stamps_s[0])
    tuning = FootprintTuning()
    placed = placed_footprints(footprints, session, corrected, tuning)
    sightings = [sighting for sighting, _ in placed]
    by_gate = associate(sightings, AssociationTuning())
    report("Baseline: gate on centres", by_gate, truth, walls)
    union = replace(tuning, core_share=0.0)
    by_union = associate_footprints(placed, union, AssociationTuning())
    report("H2, union of cells: overlapping footprints", by_union, truth, walls)
    by_overlap = associate_footprints(placed, tuning, AssociationTuning())
    report(
        f"H2, core of cells (share {tuning.core_share}): overlapping footprints",
        by_overlap,
        truth,
        walls,
    )
    if args.shares:
        print("\nCore share, not a choice: how much the result depends on it.")
        for share in args.shares:
            objects = associate_footprints(
                placed, replace(tuning, core_share=share), AssociationTuning()
            )
            print_summary(share, objects, truth, walls)
    if args.picture:
        args.picture.parent.mkdir(parents=True, exist_ok=True)
        stem = args.picture.with_suffix("")
        draw_footprints(
            Path(f"{stem}_gate.png"),
            by_gate,
            truth,
            walls,
            gate_cells(by_gate, placed, tuning.cell_m),
            tuning.cell_m,
        )
        draw_footprints(
            Path(f"{stem}_union.png"),
            by_union,
            truth,
            walls,
            lambda tracked: tracked.cells,
            tuning.cell_m,
        )
        draw_footprints(
            Path(f"{stem}_core.png"),
            by_overlap,
            truth,
            walls,
            lambda tracked: tracked.cells,
            tuning.cell_m,
        )


if __name__ == "__main__":
    main()
