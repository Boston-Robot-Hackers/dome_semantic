#!/usr/bin/env python3
# structure_map — the saved lidar map, asked whether a spot is on a wall
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-18
# Updated: 2026-12-18
# Open Source Under MIT license
"""Tells fixed structure from free-standing things, using the saved map.

Pure numpy and OpenCV, no ROS. The depth proposer reports walls as well as
objects. The lidar map already holds the walls, so an object that sits on
one can be set aside.

A plain "is this spot occupied" test is not enough: the lidar also sees any
object tall enough, so a box on the floor is occupied cells too. What
differs is the size of the thing. Occupied cells that touch are grouped
into pieces, and a piece counts as structure when it is longer than
`min_structure_m`. A box is a small piece; a wall is a long one.

Limits
------
- The saved map breaks one wall into several pieces, and a short piece
  passes for an object.
- It is the map as saved at the end of the run, so anything moved during
  the run is where it was last seen.

Positions are (x, y) in metres in the `map` frame.
"""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import yaml


@dataclass(frozen=True)
class StructureTuning:
    """The two numbers the structure test depends on."""

    # An object this close to an occupied cell is taken to be on it.
    reach_m: float = 0.15
    # An occupied piece at least this long is structure, not an object.
    min_structure_m: float = 0.40


class StructureMap:
    """The occupied cells of a saved map, grouped into connected pieces."""

    def __init__(self, map_yaml: Path):
        """Read the `.yaml` that `map_saver` wrote and the `.pgm` it names."""
        with map_yaml.open() as handle:
            saved = yaml.safe_load(handle)
        cells = cv2.imread(str(map_yaml.parent / saved["image"]), cv2.IMREAD_GRAYSCALE)
        if cells is None:
            raise OSError(f"could not read the image named in {map_yaml}")
        self.cell_m = saved["resolution"]
        is_occupied = cells < 255 * (1 - saved["occupied_thresh"])
        # Cells that touch, corners included, are one piece.
        _, piece_of_cell, piece_stats, _ = cv2.connectedComponentsWithStats(
            is_occupied.astype(np.uint8), connectivity=8
        )
        rows, cols = np.nonzero(is_occupied)
        # Row 0 of the image is the top, the far end of map y.
        self.corner_xy_m = np.column_stack(
            [
                saved["origin"][0] + cols * self.cell_m,
                saved["origin"][1] + (cells.shape[0] - 1 - rows) * self.cell_m,
            ]
        )
        # For each occupied cell, the longer side of its piece's bounding box.
        piece = piece_of_cell[rows, cols]
        self.piece_length_m = self.cell_m * np.maximum(
            piece_stats[piece, cv2.CC_STAT_WIDTH],
            piece_stats[piece, cv2.CC_STAT_HEIGHT],
        )

    def is_structure(self, map_xy_m: np.ndarray, tuning: StructureTuning) -> bool:
        """Whether a spot is on a wall or other long fixed thing.

        In: a position, and the reach and the length that make structure.
        Out: True when the nearest occupied cell is within reach and its
        piece is long enough. False for open floor and for small pieces.
        """
        centre_xy_m = self.corner_xy_m + self.cell_m / 2
        distance_m = np.linalg.norm(centre_xy_m - map_xy_m, axis=1)
        nearest = int(distance_m.argmin())
        return bool(
            distance_m[nearest] <= tuning.reach_m
            and self.piece_length_m[nearest] >= tuning.min_structure_m
        )
