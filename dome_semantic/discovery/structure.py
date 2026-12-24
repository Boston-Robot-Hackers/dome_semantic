#!/usr/bin/env python3
# structure — the lidar map, asked whether a spot is on a wall or unmapped
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-20
# Updated: 2026-12-23
# Open Source Under MIT license
"""Label-free discovery, step 4: telling walls from free-standing things.

Pure numpy and scipy, no ROS; ported from F38's `prototypes/structure_map.py`
with the same numbers. The depth proposer reports walls as well as objects,
and the lidar map already holds the walls.

"Is this spot occupied" is not enough: the lidar sees a box too. What
differs is size. Occupied cells that touch, corners included, form pieces,
and a piece at least `min_structure_m` long is structure. The map breaks
one wall into several pieces, so a short piece of wall passes for an
object.

A spot in a cell the lidar has never seen (unknown) is ruled out too: the
lidar scans above the low things discovery looks for, so the floor under a
real object maps as free, while a spot in unknown space lies behind a wall
or past the map's edge (live run `live1221b`: walls 31, 32 and 39). A spot
off the grid counts as unknown.

Not every unknown cell lies behind a wall. The lidar never sees inside a
thing it sees all round, so a post maps as a ring of occupied cells with
unknown in the middle, and an object placed on its centre would be ruled
out (live run `room2`: a post 17 cm square). Unknown cells that touch by a
side form patches. A patch that does not reach the grid's edge and is no
larger than a square of `min_structure_m` is the inside of something too
small to be structure, and rules nothing out.

Positions are (x, y) in metres in `map`.
"""

from dataclasses import dataclass

import numpy as np
from scipy import ndimage


@dataclass(frozen=True)
class StructureTuning:
    """The two numbers the structure test depends on."""

    # An object this close to an occupied cell is taken to be on it.
    reach_m: float = 0.15
    # An occupied piece at least this long is structure, not an object.
    min_structure_m: float = 0.40


# An occupancy grid's value at or above which a cell is occupied, as
# `map_saver`'s default `occupied_thresh` (0.65); below 0 is unknown.
OCCUPIED_AT = 65


def patch_areas_m2(is_unknown: np.ndarray, cell_m: float) -> np.ndarray:
    """For each cell, the area of the unknown patch it is in: 0 for a cell
    that has been seen, infinite for a patch that reaches the grid's edge."""
    patches, count = ndimage.label(is_unknown)
    area_m2 = np.zeros(count + 1)
    area_m2[1:] = np.bincount(patches.ravel(), minlength=count + 1)[1:] * cell_m**2
    at_edge = np.concatenate([patches[0], patches[-1], patches[:, 0], patches[:, -1]])
    area_m2[np.unique(at_edge[at_edge > 0])] = np.inf
    return area_m2[patches]


class StructureMap:
    """The occupied cells of an occupancy grid, grouped into pieces."""

    def __init__(
        self,
        is_occupied: np.ndarray,
        is_unknown: np.ndarray,
        cell_m: float,
        origin_xy_m: tuple[float, float],
    ):
        """In:
        is_occupied  (rows, cols) bool, row 0 at the origin's y, as in a
                     `nav_msgs/OccupancyGrid`; column 0 at the origin's x.
        is_unknown   (rows, cols) bool, the same cells: never seen.
        cell_m       the side of one cell.
        origin_xy_m  the map position of cell (0, 0)'s corner.
        """
        pieces, _ = ndimage.label(is_occupied, structure=np.ones((3, 3)))
        rows, cols = np.nonzero(is_occupied)
        self.is_unknown = is_unknown
        self.unknown_patch_m2 = patch_areas_m2(is_unknown, cell_m)
        self.origin_xy_m = np.array(origin_xy_m)
        self.cell_m = cell_m
        self.centre_xy_m = np.column_stack(
            [
                origin_xy_m[0] + (cols + 0.5) * cell_m,
                origin_xy_m[1] + (rows + 0.5) * cell_m,
            ]
        )
        # For each occupied cell, the longer side of its piece's bounding box.
        boxes = ndimage.find_objects(pieces)
        longest_cells = np.array(
            [
                max(box[0].stop - box[0].start, box[1].stop - box[1].start)
                for box in boxes
            ],
            dtype=np.int64,
        )
        piece = pieces[rows, cols]
        self.piece_length_m = cell_m * longest_cells[piece - 1]

    @classmethod
    def from_grid(
        cls, values: np.ndarray, cell_m: float, origin_xy_m: tuple[float, float]
    ) -> "StructureMap":
        """From an occupancy grid's values, (rows, cols): -1 unknown, 0 to 100."""
        return cls(values >= OCCUPIED_AT, values < 0, cell_m, origin_xy_m)

    def is_unmapped(self, map_xy_m: np.ndarray, tuning: StructureTuning) -> bool:
        """Whether a spot is off the grid, or in unknown space that is not the
        inside of something small."""
        col, row = np.floor((map_xy_m - self.origin_xy_m) / self.cell_m).astype(int)
        rows, cols = self.is_unknown.shape
        if not (0 <= row < rows and 0 <= col < cols):
            return True
        return bool(self.unknown_patch_m2[row, col] > tuning.min_structure_m**2)

    def verdict(self, map_xy_m: np.ndarray, tuning: StructureTuning) -> str | None:
        """Out: "unknown" or "wall" when the map rules the spot out, else None."""
        if self.is_unmapped(map_xy_m, tuning):
            return "unknown"
        if self.is_structure(map_xy_m, tuning):
            return "wall"
        return None

    def is_structure(self, map_xy_m: np.ndarray, tuning: StructureTuning) -> bool:
        """Whether a spot is within reach of a long enough piece."""
        if len(self.centre_xy_m) == 0:
            return False
        distance_m = np.linalg.norm(self.centre_xy_m - map_xy_m, axis=1)
        nearest = int(distance_m.argmin())
        return bool(
            distance_m[nearest] <= tuning.reach_m
            and self.piece_length_m[nearest] >= tuning.min_structure_m
        )
