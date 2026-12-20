#!/usr/bin/env python3
# object_photos — colour pictures of an object, its floor marked where it should be
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-20
# Updated: 2026-12-20
# Open Source Under MIT license
"""Photos to judge by eye whether an object is real.

For one object it writes one picture with two colour frames side by side:

- **left, "found"**: a frame in which the proposer found it.
- **right, "seen through"**: a frame whose depth looked past its place.
  A dash means no frame saw through it.

In each, a red ellipse marks the floor the object would stand on: the
base of its cylinder, drawn on the carpet. Is anything standing on it?

Of the frames of each kind, the one that puts the object nearest the middle
of the colour picture is used. The colour picture is narrower than the
depth picture (43 degrees across against 70), so some frames show nothing.

The cylinder is the object's centre, size and height, as in
`see_through.py`, projected with the colour camera's intrinsics and the
depth camera's pose. The two lenses are a few centimetres apart, so the
ellipse can sit a little to one side.
"""

from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np
from see_through import Cylinder, DepthView, SeeThroughTuning, Verdict, frame_verdict

# Points around each of the cylinder's two rings, for its outline in a picture.
RING_POINTS = 36
# How strongly the ellipse's inside is tinted red, from 0 to 1.
TINT_SHARE = 0.3
# Height of the caption band above each frame, in pixels.
CAPTION_PX = 56
BOX_COLOUR = (0, 0, 255)
# The colour picture is square, this many pixels a side (`Frame.rgb`).
COLOUR_SIDE_PX = 512


@dataclass(frozen=True)
class Shot:
    """One frame chosen for a photo, and where the object falls in it."""

    stamp_s: float
    # (N, 2) int32: the base ring in the colour picture, (column, row).
    floor_px: np.ndarray
    caption: str
    # The box lies inside the picture and is small enough to judge by.
    is_whole: bool


def box_in_colour(cylinder: Cylinder, view: DepthView, lens, side_px: int):
    """The cylinder in the colour picture.

    Out: (floor_px, off_centre_px, is_whole), or None when its centre is
    behind the camera or outside the picture. `floor_px`: the base ring,
    (N, 2) pixels. `is_whole`: the whole cylinder lies inside the picture
    and is at most half its width, so the object can be judged in it.
    """
    angles = np.linspace(0, 2 * np.pi, RING_POINTS, endpoint=False)
    ring = cylinder.centre_xy_m + cylinder.radius_m * np.stack(
        [np.cos(angles), np.sin(angles)], axis=1
    )
    corners = [
        [*xy, height_m, 1.0] for xy in ring for height_m in (0.0, cylinder.height_m)
    ]
    centre = [*cylinder.centre_xy_m, cylinder.height_m / 2, 1.0]
    in_camera = (view.map_in_camera @ np.array([centre, *corners]).T).T
    if np.any(in_camera[:, 2] <= 0.05):
        return None
    cols = lens.cx_px + lens.fx_px * in_camera[:, 0] / in_camera[:, 2]
    rows = lens.cy_px + lens.fy_px * in_camera[:, 1] / in_camera[:, 2]
    if not (0 <= cols[0] < side_px and 0 <= rows[0] < side_px):
        return None
    off_centre_px = float(np.hypot(cols[0] - side_px / 2, rows[0] - side_px / 2))
    is_whole = (
        cols.min() >= 0
        and rows.min() >= 0
        and cols.max() < side_px
        and rows.max() < side_px
        and cols.max() - cols.min() <= side_px / 2
    )
    # The corners alternate base, top; the base ring is every other one.
    floor_px = np.stack([cols[1::2], rows[1::2]], axis=1).round().astype(np.int32)
    return floor_px, off_centre_px, bool(is_whole)


def best_shot(cylinder, views, lens, side_px, label) -> Shot | None:
    """Of the given views, the one that shows the object best.

    A whole box beats a cut-off or oversized one; then nearest the middle.
    """
    best, best_rank = None, None
    for view, stamp_s in views:
        box = box_in_colour(cylinder, view, lens, side_px)
        if box is None:
            continue
        rank = (not box[2], box[1])
        if best_rank is None or rank < best_rank:
            best, best_rank = (box, stamp_s, view), rank
    if best is None:
        return None
    box, stamp_s, view = best
    range_m = np.linalg.norm(view.camera_in_map[:2, 3] - cylinder.centre_xy_m)
    return Shot(stamp_s, box[0], f"{label}, {range_m:.1f} m away", box[2])


def look_shot(cylinder, found, every_view, lens, side_px) -> Shot | None:
    """The one frame to judge an object by.

    A frame it was found in, if one shows its box whole; otherwise any
    frame of the run that does.
    """
    shot = best_shot(cylinder, found, lens, side_px, "found")
    if shot is not None and shot.is_whole:
        return shot
    other = best_shot(cylinder, every_view, lens, side_px, "in view")
    if other is not None and (shot is None or other.is_whole):
        return other
    return shot


def shots_for(tracked, views_by_stamp, lens, side_px, tuning) -> list[Shot | None]:
    """The "found", "seen through" and "look" shots of one object."""
    cylinder = Cylinder(
        tracked.xy_m, tracked.size_m / 2 + tuning.position_slack_m, tracked.height_m
    )
    found = [
        (views_by_stamp[key], stamp_s)
        for stamp_s in {sighting.stamp_s for sighting in tracked.sightings}
        if (key := round(stamp_s, 3)) in views_by_stamp
    ]
    through = [
        (view, key)
        for key, view in views_by_stamp.items()
        if frame_verdict(cylinder, view, tuning) is Verdict.THROUGH
    ]
    every_view = [(view, key) for key, view in views_by_stamp.items()]
    return [
        best_shot(cylinder, found, lens, side_px, "found"),
        best_shot(cylinder, through, lens, side_px, "seen through"),
        look_shot(cylinder, found, every_view, lens, side_px),
    ]


def captioned(picture: np.ndarray | None, shot: Shot | None, side_px: int):
    """One frame with its floor ellipse and caption; grey with a dash when missing."""
    band = np.full((CAPTION_PX, side_px, 3), 255, np.uint8)
    if shot is None or picture is None:
        body = np.full((side_px, side_px, 3), 200, np.uint8)
        cv2.putText(band, "-", (10, 38), cv2.FONT_HERSHEY_SIMPLEX, 1.0, 0, 2)
        return np.vstack([band, body])
    tinted = picture.copy()
    cv2.fillPoly(tinted, [shot.floor_px], BOX_COLOUR)
    body = cv2.addWeighted(tinted, TINT_SHARE, picture, 1 - TINT_SHARE, 0)
    cv2.polylines(body, [shot.floor_px], True, BOX_COLOUR, 2)
    cv2.putText(band, shot.caption, (10, 38), cv2.FONT_HERSHEY_SIMPLEX, 1.0, 0, 2)
    return np.vstack([band, body])


def write_photos(out_dir: Path, named_objects, views, stamps_s, session, every_n):
    """One picture per object, `<name>.png` in `out_dir`.

    Also `look/<name>.png`: one frame per object with its ellipse, to judge by
    eye, and `look/all.png` with the dropped ones on one sheet.

    In: (name, tracked object) pairs; the run's depth views and their
    stamps; the session, read once more for the colour frames.
    """
    tuning = SeeThroughTuning()
    lens = session.rgb_intrinsics
    side_px = COLOUR_SIDE_PX
    views_by_stamp = {
        round(stamp_s, 3): view for stamp_s, view in zip(stamps_s, views, strict=True)
    }
    plans = {
        name: shots_for(tracked, views_by_stamp, lens, side_px, tuning)
        for name, tracked in named_objects
    }
    wanted = {
        round(shot.stamp_s, 3) for shots in plans.values() for shot in shots if shot
    }
    pictures = {}
    for frame in session.frames(every_n):
        key = round(frame.stamp_s, 3)
        if key in wanted:
            pictures[key] = frame.rgb()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "look").mkdir(exist_ok=True)
    looks = []
    for name, shots in plans.items():
        tiles = [
            captioned(
                pictures.get(round(shot.stamp_s, 3)) if shot else None, shot, side_px
            )
            for shot in shots
        ]
        gap = np.full((tiles[0].shape[0], 16, 3), 255, np.uint8)
        cv2.imwrite(str(out_dir / f"{name}.png"), np.hstack([tiles[0], gap, tiles[1]]))
        look = shots[2]
        if look is not None:
            look = replace(
                look,
                caption=f"{name.removeprefix('dropped-')}: anything on the red ellipse?",
            )
        tile = captioned(
            pictures.get(round(look.stamp_s, 3)) if look else None, look, side_px
        )
        cv2.imwrite(str(out_dir / "look" / f"{name}.png"), tile)
        if name.startswith("dropped"):
            looks.append(tile)
    cv2.imwrite(str(out_dir / "look" / "all.png"), contact_sheet(looks))


def contact_sheet(tiles: list[np.ndarray], columns: int = 4) -> np.ndarray:
    """The tiles in rows of `columns`, white between and after them."""
    blank = np.full_like(tiles[0], 255)
    padded = tiles + [blank] * (-len(tiles) % columns)
    gap = np.full((tiles[0].shape[0], 16, 3), 255, np.uint8)
    rows = []
    for start in range(0, len(padded), columns):
        row = []
        for tile in padded[start : start + columns]:
            row += [tile, gap]
        rows.append(np.hstack(row[:-1]))
        rows.append(np.full((16, rows[-1].shape[1], 3), 255, np.uint8))
    return np.vstack(rows[:-1])
