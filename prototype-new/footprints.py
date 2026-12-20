#!/usr/bin/env python3
# footprints — association by overlapping footprints, hypothesis H2
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-20
# Updated: 2026-12-20
# Open Source Under MIT license
"""Hypothesis H2 of the merged design: sightings whose footprints overlap are
one object.

Pure numpy, no ROS. The baseline joins a sighting to an object when their
centres are within a gate, the object's size held between 0.20 and 0.40 m.
A wall seen in pieces, or a chair seen leg by leg, has pieces further apart
than the gate, so it stays several objects; and a misplaced sighting of a
can can land outside the can's gate and start a copy.

Here each sighting keeps its footprint: the cells of the top-down grid its
points fell in, the same grid the proposer clusters on. An object counts
how many of its sightings fell in each cell. Its footprint is its *core*:
the cells at least `core_share` of its sightings fell in. With a share of 0
the footprint is the union of its sightings' (H2 as first tried); with a
share above 0, stray cells that one sighting in many touched drop out.

1. Sightings are taken in time order. A sighting joins the object its
   footprint overlaps most, if the shared cells are at least
   `min_overlap_share` of the smaller of the two footprints; otherwise it
   starts a new object.
2. When all are placed, two objects are joined when their footprints
   overlap by the same share, until no such pair is left.
3. Promotion is the baseline's rule, unchanged.

Before comparing, a sighting's footprint is widened by `slack_m` on every
side, for the error in where the robot thought it was. The object's own
footprint is not widened, so the slack is counted once.

The numbers
-----------
None is fitted to a recording. The cell is the proposer's (3 cm). The
slack is the position error measured on `disc3`, as in `see_through.py`.
The overlap share, one half, is a guess: "most of the smaller one". The
core share, a quarter, is a guess too, made after the union version failed
(see `results.md`). Neither is to be tuned on `disc1` or `disc3`.
"""

from collections import Counter
from dataclasses import dataclass, field

import numpy as np
from associate import AssociationTuning, Sighting, TrackedObject, count_viewpoints
from proposer import (
    Candidate,
    ProposerTuning,
    cluster_labels,
    depth_to_points,
    describe,
    drop_depth_steps,
)


@dataclass(frozen=True)
class FootprintTuning:
    """Every number association by footprints depends on."""

    # Side of a cell of the map grid: the proposer's own cell.
    cell_m: float = 0.03
    # A sighting's footprint is widened this much on every side.
    slack_m: float = 0.05
    # Two footprints overlap when the shared cells are at least this share of
    # the smaller one.
    min_overlap_share: float = 0.5
    # A cell is in an object's footprint when at least this share of the
    # object's sightings fell in it. 0: every cell any sighting touched.
    core_share: float = 0.25


def propose_with_footprints(
    depth_mm: np.ndarray, intrinsics, camera_in_base: np.ndarray, tuning: ProposerTuning
) -> list[tuple[Candidate, np.ndarray]]:
    """The proposer's candidates, each with the cells its points fell in.

    Out: (candidate, cells) pairs. `cells` is (K, 2): the centres of the
    candidate's occupied cells in the robot's frame, in metres.

    The same steps and tests as `proposer.propose`, which returns only the
    candidates; `run_h2.py` checks the two give the same ones.
    """
    if tuning.max_depth_step_m:
        depth_mm = drop_depth_steps(depth_mm, tuning.max_depth_step_m)
    points, rows, cols = depth_to_points(depth_mm, intrinsics, camera_in_base)
    range_m = np.hypot(points[:, 0], points[:, 1])
    kept = (
        (points[:, 2] >= tuning.min_height_m)
        & (points[:, 2] <= tuning.max_height_m)
        & (range_m >= tuning.min_range_m)
        & (range_m <= tuning.max_range_m)
    )
    points, rows, cols = points[kept], rows[kept], cols[kept]
    if len(points) == 0:
        return []
    labels = cluster_labels(points, tuning)
    on_edge = (
        (cols < tuning.left_margin_px)
        | (cols >= depth_mm.shape[1] - tuning.edge_margin_px)
        | (rows < tuning.edge_margin_px)
    )
    found = []
    for label in range(1, labels.max() + 1):
        members = labels == label
        if members.sum() < tuning.min_points or on_edge[members].any():
            continue
        if points[members, 2].min() > tuning.max_base_height_m:
            continue
        candidate = describe(points[members])
        if not tuning.min_size_m <= candidate.size_m <= tuning.max_size_m:
            continue
        cells = np.unique(np.floor(points[members, :2] / tuning.cell_m), axis=0)
        found.append((candidate, (cells + 0.5) * tuning.cell_m))
    return found


def map_cells(cells_xy_m: np.ndarray, base_in_map: np.ndarray, cell_m: float) -> set:
    """Cell centres in the robot's frame, as a set of map-grid cells (i, j)."""
    in_map = cells_xy_m @ base_in_map[:2, :2].T + base_in_map[:2, 3]
    return set(map(tuple, np.floor(in_map / cell_m).astype(int)))


def widened(cells: set, slack_m: float, cell_m: float) -> set:
    """The cells within `slack_m` of any of the given cells."""
    reach = round(slack_m / cell_m)
    offsets = [
        (di, dj)
        for di in range(-reach, reach + 1)
        for dj in range(-reach, reach + 1)
        if di * di + dj * dj <= reach * reach
    ]
    return {(i + di, j + dj) for i, j in cells for di, dj in offsets}


@dataclass
class FootprintObject(TrackedObject):
    """A baseline object that also counts its sightings per cell."""

    # How many of the object's sightings fell in each cell.
    hits: Counter = field(default_factory=Counter)
    # The footprint: the cells hit often enough. Kept current by `take`.
    cells: set = field(default_factory=set)

    def take(self, sighting: Sighting, cells, core_share: float) -> None:
        """Add one sighting and its cells, and work the footprint out again."""
        self.add(sighting)
        self.hits.update(cells)
        self.refresh(core_share)

    def refresh(self, core_share: float) -> None:
        """The footprint from the counts: cells hit by the share or more."""
        least = max(1.0, core_share * len(self.sightings))
        self.cells = {cell for cell, count in self.hits.items() if count >= least}


def overlap_share(widened_cells: set, own_cells: set, other_cells: set) -> float:
    """Shared cells over the smaller footprint.

    `widened_cells` is one footprint with its slack; `own_cells` the same
    footprint without, which sets its size; `other_cells` the other one.
    """
    smaller = min(len(own_cells), len(other_cells))
    return len(widened_cells & other_cells) / smaller if smaller else 0.0


def join_overlapping(objects: list, tuning: FootprintTuning) -> None:
    """Join objects whose footprints overlap, in place, until none do."""
    joined = True
    while joined:
        joined = False
        for index, kept in enumerate(objects):
            wide = widened(kept.cells, tuning.slack_m, tuning.cell_m)
            for other in range(index + 1, len(objects)):
                absorbed = objects[other]
                share = overlap_share(wide, kept.cells, absorbed.cells)
                if share >= tuning.min_overlap_share:
                    for sighting in absorbed.sightings:
                        kept.add(sighting)
                    kept.sightings.sort(key=lambda s: s.stamp_s)
                    kept.hits.update(absorbed.hits)
                    kept.refresh(tuning.core_share)
                    # By position: the dataclass's == compares arrays.
                    del objects[other]
                    joined = True
                    break
            if joined:
                break


def associate_footprints(
    placed: list[tuple[Sighting, set]],
    tuning: FootprintTuning,
    promotion: AssociationTuning,
) -> list[FootprintObject]:
    """Group sightings into objects by footprint overlap; mark the promoted.

    In: (sighting, map cells) pairs, in any order; the footprint tuning; the
    baseline's tuning, of which only the promotion rule is used.
    Out: every object, promoted or not, as the baseline's `associate` gives.
    """
    objects: list[FootprintObject] = []
    for sighting, cells in sorted(placed, key=lambda pair: pair[0].stamp_s):
        wide = widened(cells, tuning.slack_m, tuning.cell_m)
        best, best_share = None, tuning.min_overlap_share
        for tracked in objects:
            share = overlap_share(wide, cells, tracked.cells)
            if share >= best_share:
                best, best_share = tracked, share
        if best is None:
            best = FootprintObject()
            objects.append(best)
        best.take(sighting, cells, tuning.core_share)
    join_overlapping(objects, tuning)
    for tracked in objects:
        tracked.viewpoint_count = count_viewpoints(tracked, promotion)
        tracked.is_promoted = (
            len(tracked.sightings) >= promotion.min_sightings
            and tracked.viewpoint_count >= promotion.min_viewpoints
        )
    return objects
