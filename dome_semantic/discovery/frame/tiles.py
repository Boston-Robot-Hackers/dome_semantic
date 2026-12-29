#!/usr/bin/env python3
# tiles — the image the object classifier judges for one candidate
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license
"""One candidate, shown with what is round it and nothing else. No ROS.

A tile is the colour-image pixels inside the candidate's depth-pixel mask
grown outward by a `RING_WIDTH_M` ring (measured in the world at the
candidate's range), every other pixel flat grey, cut to the box of mask plus
ring, centred on a grey square and scaled to `INPUT_PX`.

- A candidate is *shown* when at least `MIN_RING_IN_IMAGE` of its ring falls
  inside the colour image, which is narrower than the depth image.
- Depth and colour share the camera's frame, so a colour pixel's row decides
  its depth row and its column its depth column.
- Everything is computed in a window round the candidate, not on the whole
  image.

The pixels are those the classifier was trained on (F43): the constants, the
two resizes and their order must not change without training again.
"""

from dataclasses import dataclass

import numpy as np
from PIL import Image
from scipy import ndimage

from dome_semantic.discovery.frame.proposer import Cluster, Intrinsics

# The ring's width, as a distance at the candidate's range, and its least.
RING_WIDTH_M = 0.05
MIN_RING_PX = 3
# Pixels skipped between the outline and the ring: the proposer's border
# filter drops about this much of the object's own rim.
GAP_PX = 2
MIN_RING_IN_IMAGE = 0.8
GREY = 128
# The square the cut is first scaled to, then the classifier's input size.
TILE_PX = 300
INPUT_PX = 224


@dataclass(frozen=True, eq=False)
class Outline:
    """A candidate's mask and ring in a window of the depth image."""

    # The window's first row and column in the depth image.
    top: int
    left: int
    # Boolean images of the window: the ring, and everything out to the
    # ring's outer edge.
    ring: np.ndarray
    within: np.ndarray


@dataclass(frozen=True, eq=False)
class ColourMapping:
    """Which depth pixel lies on the same ray as each colour pixel."""

    # Per colour row and per colour column: the depth row or column, and
    # whether it is inside the depth image.
    depth_row_of: np.ndarray
    depth_col_of: np.ndarray
    is_row_inside: np.ndarray
    is_col_inside: np.ndarray
    # Per depth row and column: whether any colour pixel maps to it.
    is_row_seen: np.ndarray
    is_col_seen: np.ndarray


def axis_mapping(
    colour_px, colour_centre, colour_focal, depth_px, depth_centre, depth_focal
):
    """Inputs: the two images' length, centre and focal length along one axis.
    Outputs: per colour index the depth index, whether it is inside the depth
    image; and per depth index whether it is seen."""
    offset = (np.arange(colour_px) - colour_centre) / colour_focal
    depth_of = np.rint(depth_centre + depth_focal * offset).astype(int)
    is_inside = (depth_of >= 0) & (depth_of < depth_px)
    is_seen = np.zeros(depth_px, dtype=bool)
    is_seen[depth_of[is_inside]] = True
    return depth_of, is_inside, is_seen


def colour_mapping(
    colour_shape, depth_shape, colour_lens: Intrinsics, depth_lens: Intrinsics
) -> ColourMapping:
    row_of, row_inside, row_seen = axis_mapping(
        colour_shape[0],
        colour_lens.cy_px,
        colour_lens.fy_px,
        depth_shape[0],
        depth_lens.cy_px,
        depth_lens.fy_px,
    )
    col_of, col_inside, col_seen = axis_mapping(
        colour_shape[1],
        colour_lens.cx_px,
        colour_lens.fx_px,
        depth_shape[1],
        depth_lens.cx_px,
        depth_lens.fx_px,
    )
    return ColourMapping(row_of, col_of, row_inside, col_inside, row_seen, col_seen)


def outline_of(cluster: Cluster, depth_mm: np.ndarray, lens: Intrinsics) -> Outline:
    """Inputs: the candidate with its pixels, the depth image as the camera
    sent it (not border-filtered), and its pinhole numbers.
    Outputs: its mask, holes filled, grown into the ring."""
    object_z_m = np.median(depth_mm[cluster.rows, cluster.cols]) / 1000.0
    ring_px = max(MIN_RING_PX, round(RING_WIDTH_M * lens.fx_px / object_z_m))
    # Wider than the ring, so the window's edge changes nothing inside it.
    pad = GAP_PX + ring_px + 3
    top = max(int(cluster.rows.min()) - pad, 0)
    left = max(int(cluster.cols.min()) - pad, 0)
    bottom = min(int(cluster.rows.max()) + pad + 1, depth_mm.shape[0])
    right = min(int(cluster.cols.max()) + pad + 1, depth_mm.shape[1])
    mask = np.zeros((bottom - top, right - left), dtype=bool)
    mask[cluster.rows - top, cluster.cols - left] = True
    filled = ndimage.binary_fill_holes(
        ndimage.binary_closing(mask, structure=np.ones((3, 3)))
    )
    away_px = ndimage.distance_transform_edt(~filled)
    within = away_px <= GAP_PX + ring_px
    return Outline(top, left, (away_px > GAP_PX) & within, within)


def is_shown(outline: Outline, mapping: ColourMapping) -> bool:
    """Whether the colour image holds enough of the ring to judge it."""
    height, width = outline.ring.shape
    seen = np.outer(
        mapping.is_row_seen[outline.top : outline.top + height],
        mapping.is_col_seen[outline.left : outline.left + width],
    )
    return (seen & outline.ring).sum() >= MIN_RING_IN_IMAGE * outline.ring.sum()


def tile_of(pixels: np.ndarray, outline: Outline, mapping: ColourMapping) -> np.ndarray:
    """The tile of a shown candidate.

    Inputs: the colour image, (rows, cols, 3) uint8 RGB, its outline, and the
    mapping for this pair of images.
    Outputs: (INPUT_PX, INPUT_PX, 3) uint8 RGB.
    """
    height, width = outline.within.shape
    # The colour rows and columns that fall in the window.
    rows = np.flatnonzero(
        mapping.is_row_inside
        & (mapping.depth_row_of >= outline.top)
        & (mapping.depth_row_of < outline.top + height)
    )
    cols = np.flatnonzero(
        mapping.is_col_inside
        & (mapping.depth_col_of >= outline.left)
        & (mapping.depth_col_of < outline.left + width)
    )
    shown = outline.within[
        np.ix_(
            mapping.depth_row_of[rows] - outline.top,
            mapping.depth_col_of[cols] - outline.left,
        )
    ]
    shown_rows, shown_cols = np.nonzero(shown)
    first_row, last_row = shown_rows.min(), shown_rows.max()
    first_col, last_col = shown_cols.min(), shown_cols.max()
    part = pixels[
        rows[first_row] : rows[last_row] + 1, cols[first_col] : cols[last_col] + 1
    ].copy()
    part[~shown[first_row : last_row + 1, first_col : last_col + 1]] = GREY
    return squared(Image.fromarray(part))


def squared(cut: Image.Image) -> np.ndarray:
    """The cut centred on a grey `TILE_PX` square, then at `INPUT_PX`."""
    scale = TILE_PX / max(cut.size)
    size = (max(1, round(cut.width * scale)), max(1, round(cut.height * scale)))
    tile = Image.new("RGB", (TILE_PX, TILE_PX), (GREY, GREY, GREY))
    offset = ((TILE_PX - size[0]) // 2, (TILE_PX - size[1]) // 2)
    tile.paste(cut.resize(size), offset)
    return np.asarray(tile.resize((INPUT_PX, INPUT_PX)))
