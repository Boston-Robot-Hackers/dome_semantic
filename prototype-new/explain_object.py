#!/usr/bin/env python3
# explain_object — one removed object, shown in a photo and on a map at once
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-20
# Updated: 2026-12-20
# Open Source Under MIT license
"""One picture that explains one object, for a person who knows the room.

Left, a colour frame in which the proposer found the object:

- **orange lines** across the floor: distances from the camera, labelled.
- **red**: the object as a see-through can of its measured size, standing
  on the floor where the robot placed it.
- **blue ellipses**: the objects of your sheet that are in the same frame,
  each with its name, drawn where the robot measured them (not where the
  sheet puts them, which can be 25 cm off). They are the reference: a blue
  ellipse should sit under the real thing, so the red one can be judged
  against it.

Right, the same moment seen from above, laid out like the sheet (its x to
the right, its y up):

- black: the walls of the saved map.
- the robot as a dot, and two lines for the edges of the colour picture.
- orange: the same distance lines as in the photo, as circles round it.
- red: the object; blue: the sheet's objects, named.

The frame is the one, of those the object was found in, that shows the most
sheet objects with the red ellipse whole, then the one with it nearest the
middle.
"""

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from object_photos import COLOUR_SIDE_PX, RING_POINTS, TINT_SHARE
from see_through import Cylinder, SeeThroughTuning

RED = (0, 0, 255)
BLUE = (255, 0, 0)


@dataclass(frozen=True)
class Reference:
    """An object of the sheet as the robot measured it, drawn for comparison."""

    name: str
    centre_xy_m: np.ndarray
    radius_m: float
    height_m: float


# The top-down view: this many pixels a metre, around the robot and object.
MAP_PX_PER_M = 140
# Lines of text under the two panels, and their height.
NOTE_LINE_PX = 30
# Distances from the camera at which a line is drawn across the floor.
DISTANCE_LINES_M = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0)
DISTANCE_COLOUR = (0, 200, 255)


def project(points_in_map, view, lens):
    """(N, 4) map points to (N, 2) pixels of the colour picture; None behind."""
    in_camera = (view.map_in_camera @ points_in_map.T).T
    if np.any(in_camera[:, 2] <= 0.05):
        return None
    cols = lens.cx_px + lens.fx_px * in_camera[:, 0] / in_camera[:, 2]
    rows = lens.cy_px + lens.fy_px * in_camera[:, 1] / in_camera[:, 2]
    return np.column_stack([cols, rows])


def ring_in_map(centre_xy_m, radius_m, height_m):
    """A horizontal circle at one height, (RING_POINTS, 4) map points."""
    angles = np.linspace(0, 2 * np.pi, RING_POINTS, endpoint=False)
    return np.column_stack(
        [
            centre_xy_m[0] + radius_m * np.cos(angles),
            centre_xy_m[1] + radius_m * np.sin(angles),
            np.full(RING_POINTS, height_m),
            np.ones(RING_POINTS),
        ]
    )


def floor_ring_px(centre_xy_m, radius_m, view, lens):
    """A circle on the floor in the colour picture, (N, 2) pixels.

    None when any of it is behind the camera or outside the picture.
    """
    pixels = project(ring_in_map(centre_xy_m, radius_m, 0.0), view, lens)
    if pixels is None:
        return None
    if pixels.min() < 0 or pixels.max() >= COLOUR_SIDE_PX:
        return None
    return pixels.round().astype(np.int32)


def choose_view(cylinder, sightings, views_by_stamp, references, lens):
    """The found frame that shows the most sheet objects, then the most central."""
    best, best_rank = None, None
    for stamp_s in {sighting.stamp_s for sighting in sightings}:
        view = views_by_stamp.get(round(stamp_s, 3))
        if view is None:
            continue
        ring = floor_ring_px(cylinder.centre_xy_m, cylinder.radius_m, view, lens)
        if ring is None:
            continue
        shown = [
            reference
            for reference in references
            if floor_ring_px(reference.centre_xy_m, reference.radius_m, view, lens)
            is not None
        ]
        off_centre_px = np.linalg.norm(ring.mean(axis=0) - COLOUR_SIDE_PX / 2)
        rank = (-len(shown), off_centre_px)
        if best_rank is None or rank < best_rank:
            best, best_rank = (stamp_s, view, shown), rank
    return best


def outlined_text(picture, text, corner, colour, scale=0.5):
    """Text with a white edge, readable on any background."""
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(picture, text, corner, font, scale, (255, 255, 255), 3)
    cv2.putText(picture, text, corner, font, scale, colour, 1)


def draw_standing(picture, centre_xy_m, radius_m, height_m, view, lens, colour, label):
    """The object as a see-through can standing on the floor, with its label.

    The floor ring is tinted, the top ring outlined, and the two sides drawn
    from the leftmost and rightmost points of the floor ring straight up.
    """
    base = project(ring_in_map(centre_xy_m, radius_m, 0.0), view, lens)
    top = project(ring_in_map(centre_xy_m, radius_m, height_m), view, lens)
    if base is None or top is None:
        return
    base, top = base.round().astype(np.int32), top.round().astype(np.int32)
    tinted = picture.copy()
    cv2.fillPoly(tinted, [base], colour)
    cv2.addWeighted(tinted, TINT_SHARE, picture, 1 - TINT_SHARE, 0, dst=picture)
    cv2.polylines(picture, [base], True, colour, 2)
    cv2.polylines(picture, [top], True, colour, 1)
    for index in (int(base[:, 0].argmin()), int(base[:, 0].argmax())):
        cv2.line(picture, tuple(base[index]), tuple(top[index]), colour, 1)
    corner = (int(top[:, 0].min()), int(top[:, 1].min()) - 6)
    outlined_text(picture, label, corner, colour)


def draw_distance_lines(picture, view, lens):
    """Lines across the floor at fixed distances from the camera, labelled.

    Each is an arc of a circle around the camera on the floor, so every
    point of one line is equally far away.
    """
    camera_xy_m = view.camera_in_map[:2, 3]
    heading = view.camera_in_map[:2, 2]
    facing_rad = np.arctan2(heading[1], heading[0])
    angles = facing_rad + np.radians(np.linspace(-35, 35, 71))
    for distance_m in DISTANCE_LINES_M:
        arc = np.column_stack(
            [
                camera_xy_m[0] + distance_m * np.cos(angles),
                camera_xy_m[1] + distance_m * np.sin(angles),
                np.zeros(len(angles)),
                np.ones(len(angles)),
            ]
        )
        pixels = project(arc, view, lens)
        if pixels is None:
            continue
        pixels = pixels.round().astype(np.int32)
        cv2.polylines(picture, [pixels], False, DISTANCE_COLOUR, 1)
        inside = pixels[
            (pixels[:, 0] >= 0)
            & (pixels[:, 0] < COLOUR_SIDE_PX - 40)
            & (pixels[:, 1] >= 0)
            & (pixels[:, 1] < COLOUR_SIDE_PX)
        ]
        if len(inside):
            corner = tuple(inside[inside[:, 0].argmax()] + [4, 4])
            outlined_text(picture, f"{distance_m:.1f} m", corner, (0, 120, 200), 0.45)


def photo_panel(picture, cylinder, label, view, shown, lens):
    """The colour frame with distance lines, the object and the sheet's."""
    panel = picture.copy()
    draw_distance_lines(panel, view, lens)
    for reference in shown:
        draw_standing(
            panel,
            reference.centre_xy_m,
            reference.radius_m,
            reference.height_m,
            view,
            lens,
            BLUE,
            reference.name,
        )
    draw_standing(
        panel,
        cylinder.centre_xy_m,
        cylinder.radius_m,
        cylinder.height_m,
        view,
        lens,
        RED,
        label,
    )
    return panel


def map_panel(cylinder, label, view, references, walls, lens):
    """The same moment from above: walls, robot, view edges, objects."""
    side_px = COLOUR_SIDE_PX
    robot_xy_m = view.camera_in_map[:2, 3]
    middle_xy_m = (robot_xy_m + cylinder.centre_xy_m) / 2

    def to_px(xy_m):
        # As in the sheet: map x runs up the picture, map y to the left.
        col = side_px / 2 + (middle_xy_m[1] - xy_m[1]) * MAP_PX_PER_M
        row = side_px / 2 + (middle_xy_m[0] - xy_m[0]) * MAP_PX_PER_M
        return int(col), int(row)

    panel = np.full((side_px, side_px, 3), 255, np.uint8)
    if walls is not None:
        for corner_xy_m in walls.corner_xy_m:
            if np.abs(corner_xy_m - middle_xy_m).max() < side_px / MAP_PX_PER_M:
                cv2.rectangle(
                    panel, to_px(corner_xy_m), to_px(corner_xy_m + walls.cell_m), 0, -1
                )
    # The camera looks along its optical z axis; the picture's edges are
    # half its width either side, at the colour lens's focal length.
    heading = view.camera_in_map[:2, 2]
    heading = heading / np.linalg.norm(heading)
    half_angle = np.arctan2(COLOUR_SIDE_PX / 2, lens.fx_px)
    for sign in (-1, 1):
        cos, sin = np.cos(sign * half_angle), np.sin(sign * half_angle)
        edge = np.array(
            [cos * heading[0] - sin * heading[1], sin * heading[0] + cos * heading[1]]
        )
        cv2.line(
            panel, to_px(robot_xy_m), to_px(robot_xy_m + 4.0 * edge), (150, 150, 150), 1
        )
    for distance_m in DISTANCE_LINES_M:
        cv2.circle(
            panel, to_px(robot_xy_m), int(distance_m * MAP_PX_PER_M), DISTANCE_COLOUR, 1
        )
        label_xy_m = robot_xy_m + distance_m * heading
        outlined_text(
            panel, f"{distance_m:.1f} m", to_px(label_xy_m), (0, 120, 200), 0.45
        )
    cv2.circle(panel, to_px(robot_xy_m), 7, (0, 140, 0), -1)
    cv2.putText(
        panel,
        "robot",
        (to_px(robot_xy_m)[0] + 10, to_px(robot_xy_m)[1] + 5),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (0, 140, 0),
        2,
    )
    for reference in references:
        centre = to_px(reference.centre_xy_m)
        cv2.circle(
            panel, centre, max(4, int(reference.radius_m * MAP_PX_PER_M)), BLUE, -1
        )
        cv2.putText(
            panel,
            reference.name,
            (centre[0] + 8, centre[1] - 6),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            BLUE,
            1,
        )
    centre = to_px(cylinder.centre_xy_m)
    cv2.circle(panel, centre, max(4, int(cylinder.radius_m * MAP_PX_PER_M)), RED, 2)
    cv2.putText(
        panel,
        label,
        (centre[0] + 8, centre[1] + 18),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        RED,
        2,
    )
    cv2.rectangle(panel, (0, 0), (side_px - 1, side_px - 1), (180, 180, 180), 1)
    return panel


def with_title(panel, title):
    band = np.full((44, panel.shape[1], 3), 255, np.uint8)
    cv2.putText(band, title, (8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.75, 0, 2)
    return np.vstack([band, panel])


def notes_band(lines, width_px):
    band = np.full((NOTE_LINE_PX * len(lines) + 12, width_px, 3), 255, np.uint8)
    for index, line in enumerate(lines):
        row = NOTE_LINE_PX * (index + 1)
        cv2.putText(band, line, (8, row), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 0, 1)
    return band


def write_explained(
    out_dir: Path, labelled, listed, views, stamps_s, session, walls, every_n
):
    """Write `explain-<label>.png` in `out_dir` for each object.

    In: (label, tracked object) pairs to explain; (sheet name, tracked
    object) pairs drawn as the reference; the run's depth views and their
    stamps; the session, read once more for the colour frames.

    The frame is a found frame when one shows the object whole, otherwise
    any frame of the run that does.
    """
    tuning = SeeThroughTuning()
    lens = session.rgb_intrinsics
    views_by_stamp = {
        round(stamp_s, 3): view for stamp_s, view in zip(stamps_s, views, strict=True)
    }
    every_stamp = [SimpleNamespace(stamp_s=stamp_s) for stamp_s in stamps_s]
    references = [
        Reference(name, other.xy_m, other.size_m / 2, other.height_m)
        for name, other in listed
    ]
    plans = []
    for label, tracked in labelled:
        cylinder = Cylinder(
            tracked.xy_m, tracked.size_m / 2 + tuning.position_slack_m, tracked.height_m
        )
        chosen = choose_view(
            cylinder, tracked.sightings, views_by_stamp, references, lens
        ) or choose_view(cylinder, every_stamp, views_by_stamp, references, lens)
        if chosen is None:
            print(f"{label}: no frame shows it whole in colour")
            continue
        plans.append((label, tracked, cylinder, *chosen))
    wanted = {round(plan[3], 3) for plan in plans}
    pictures = {
        round(frame.stamp_s, 3): frame.rgb()
        for frame in session.frames(every_n)
        if round(frame.stamp_s, 3) in wanted
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    for label, tracked, cylinder, stamp_s, view, shown in plans:
        picture = pictures[round(stamp_s, 3)]
        range_m = np.linalg.norm(view.camera_in_map[:2, 3] - cylinder.centre_xy_m)
        left = with_title(
            photo_panel(picture, cylinder, label, view, shown, lens),
            "What the robot's camera saw",
        )
        right = with_title(
            map_panel(cylinder, label, view, references, walls, lens),
            "Same moment, from above",
        )
        gap = np.full((left.shape[0], 16, 3), 255, np.uint8)
        top = np.hstack([left, gap, right])
        notes = notes_band(
            [
                (
                    f"Red: where the robot thought object {label} stands, "
                    f"{tracked.size_m:.2f} m wide, {range_m:.1f} m from the camera."
                ),
                "Blue: objects from your sheet, where the robot measured them.",
                (
                    "Orange: distance from the camera, the same lines in both. "
                    "Grey: the photo's edges."
                ),
            ],
            top.shape[1],
        )
        cv2.imwrite(str(out_dir / f"explain-{label}.png"), np.vstack([top, notes]))
