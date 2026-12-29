#!/usr/bin/env python3
# crops — a small colour picture of each candidate, for naming it
# Author: Pito Salas and Claude Code
# Version: 4
# Created: 2026-12-22
# Updated: 2026-12-29
# Open Source Under MIT license
"""Cuts each candidate out of the colour picture taken with its depth frame.

Pillow, numpy and scipy, no ROS. The candidate's own position in that frame
places the crop, not the object's position on the map: half the crops placed
from the map missed the object (TF39.7). Depth and colour share the
camera's frame; only the pinhole numbers differ.

The crop is the square around the box measured for the candidate, with a
margin: tight, since a loose one names what is behind the object. There is
none when that box is not whole in the colour picture, which sees 43 degrees
across against the depth picture's 70.

Each crop carries the sharpness of what is inside the box, so a busy
background does not count, the candidate's width, the longer side of its box
in pixels (`object_px`), and the object classifier's `score`, None here and
filled in by `label_free_discovery_pipeline`. An object's crops can then be chosen among without
decoding any again.

`ColourFrame` decodes its image once; the object filter reads the same one.
"""

import io
from dataclasses import dataclass
from functools import cached_property
from itertools import product

import numpy as np
from PIL import Image
from scipy import ndimage

from dome_semantic.discovery.proposer import Candidate, Intrinsics

# The margin on every side: a share of the square, and at least this many
# pixels, since depth and colour can disagree by up to about 20.
PAD_SHARE = 0.15
MIN_PAD_PX = 24
MIN_CROP_PX = 96
# Nearer the lens than this a point does not project usefully.
MIN_LENS_DEPTH_M = 0.05
JPEG_QUALITY = 95


@dataclass(frozen=True)
class ColourFrame:
    """The colour picture taken with a depth frame, as the camera sent it."""

    jpeg: bytes
    intrinsics: Intrinsics

    @cached_property
    def image(self) -> Image.Image:
        """The image decoded, once for everything that reads it."""
        return Image.open(io.BytesIO(self.jpeg)).convert("RGB")


@dataclass(frozen=True, eq=False)
class ObjectCrop:
    """One candidate, cut from one colour picture."""

    jpeg: bytes
    width_px: int
    height_px: int
    # The variance of the Laplacian inside the box: higher is sharper.
    sharpness: float
    # The candidate's width in that frame.
    width_m: float
    # The longer side of the candidate's box in the picture.
    object_px: float
    # The object classifier's score for this sighting; None when not judged.
    score: float | None = None


def candidate_box_px(
    candidate: Candidate, camera_in_base: np.ndarray, lens: Intrinsics
) -> tuple[float, float, float, float] | None:
    """(left, top, right, bottom) of the candidate's measured box in the colour
    picture, which it may overhang; None when part of it is at the lens."""
    corners = [
        [
            candidate.x_m + ahead * candidate.depth_m / 2,
            candidate.y_m + left * candidate.width_m / 2,
            height_m,
            1.0,
        ]
        for ahead, left, height_m in product(
            (-1, 1), (-1, 1), (0.0, candidate.height_m)
        )
    ]
    in_camera = np.array(corners) @ np.linalg.inv(camera_in_base).T
    if in_camera[:, 2].min() <= MIN_LENS_DEPTH_M:
        return None
    cols = lens.cx_px + lens.fx_px * in_camera[:, 0] / in_camera[:, 2]
    rows = lens.cy_px + lens.fy_px * in_camera[:, 1] / in_camera[:, 2]
    return cols.min(), rows.min(), cols.max(), rows.max()


def crop_square(picture: Image.Image, box, width_m: float) -> ObjectCrop | None:
    """The square around the box and its margin, moved to lie inside the
    picture; None when the box is not whole in the picture."""
    left, top, right, bottom = box
    if left < 0 or top < 0 or right >= picture.width or bottom >= picture.height:
        return None
    side = max(right - left, bottom - top)
    side += 2 * max(MIN_PAD_PX, PAD_SHARE * side)
    side = int(min(max(side, MIN_CROP_PX), picture.width, picture.height))
    x0 = int(np.clip((left + right - side) / 2, 0, picture.width - side))
    y0 = int(np.clip((top + bottom - side) / 2, 0, picture.height - side))
    inside = picture.crop((int(left), int(top), int(right) + 1, int(bottom) + 1))
    grey = np.asarray(inside.convert("L"), dtype=np.float32)
    jpeg = io.BytesIO()
    picture.crop((x0, y0, x0 + side, y0 + side)).save(
        jpeg, "JPEG", quality=JPEG_QUALITY
    )
    sharpness = float(ndimage.laplace(grey).var())
    object_px = float(max(right - left, bottom - top))
    return ObjectCrop(jpeg.getvalue(), side, side, sharpness, width_m, object_px)


def crop_candidates(
    candidates: list[Candidate], frame: ColourFrame, camera_in_base: np.ndarray
) -> list[ObjectCrop | None]:
    """One crop per candidate, None for those the picture does not show whole."""
    if not candidates:
        return []
    boxes = [
        candidate_box_px(candidate, camera_in_base, frame.intrinsics)
        for candidate in candidates
    ]
    return [
        None if box is None else crop_square(frame.image, box, candidate.width_m)
        for box, candidate in zip(boxes, candidates, strict=True)
    ]
