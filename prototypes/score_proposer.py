#!/usr/bin/env python3
# score_proposer — runs the geometric proposer over a session and scores it
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-18
# Updated: 2026-12-18
# Open Source Under MIT license
"""Answers proof of concept 2 of F38 on one recording.

    python3 score_proposer.py <bag_dir> <truth.csv> [--every N] [--picture out.png]

For every Nth frame it runs the proposer and moves the candidates into the
`map` frame with the pose recorded at that moment. A placed object counts as
*in view* in a frame when its position projects inside the depth image and it
is 0.5 to 2 m from the robot; it is *found* when a candidate lies within
`MATCH_RADIUS_M` of it. A candidate near no placed object is *unmatched*.

The truth file gives positions on the user's sheet: origin at the robot's
start, y ahead of it, x to its right. In the `map` frame, which starts at the
same place with x ahead and y to the left, that is (sheet_y, -sheet_x).

Occlusion is not modelled, so an object hidden behind another still counts
as in view.

How to read the output
----------------------
One line per placed object:

- *in view*: frames in which the object should have been visible.
- *found*: of those, frames with a candidate within the match radius.
- *share*: found / in view. This is the proposer's recall for that object.
- *median error*: distance from the sheet position to the nearest candidate,
  over the frames where it was found. It mixes three things: the proposer's
  own error, the error of the pose recorded at that moment, and any error in
  the sheet.
- *median size*: the largest dimension of the matched candidate. A can
  should read about 0.12 m; a much larger value means the candidate is some
  other thing, or the can merged with its neighbour.

Then two totals per frame, and the places where unmatched candidates gather.
**Unmatched does not mean false.** A chair or a shelf is a real thing that is
simply not on the sheet. Unmatched candidates that pile up in one place over
many frames are real things; the ones scattered thinly are noise.

The steps, in order
-------------------
1. `Session` reads the transforms and camera geometry from the bag.
2. `read_truth` turns the sheet into `map` positions.
3. For every Nth frame, `score_frame` runs the proposer, moves the
   candidates into the `map` frame, and updates each object's counts.
4. `report` prints the table; `draw_picture` draws everything from above.
"""

import argparse
import csv
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from bag_reader import Session
from proposer import ProposerTuning, propose

# A candidate this close to a sheet position counts as that object. Half the
# distance between the closest pair on the sheet (0.5 m), so one candidate
# cannot be claimed by two objects.
MATCH_RADIUS_M = 0.25
# The range band the proof asks about; nearer than 0.5 m the object is mostly
# below the image, beyond 2 m the depth is too noisy to trust.
VIEW_MIN_M, VIEW_MAX_M = 0.5, 2.0
# Height of the point that is projected to decide "in view": a little above
# the floor, about the middle of a can.
OBJECT_CENTRE_HEIGHT_M = 0.05
# The picture covers a square of 2 x PICTURE_HALF_M metres around the start.
PICTURE_PX_PER_M = 150
PICTURE_HALF_M = 3.5


@dataclass
class ObjectScore:
    """One placed object and what the proposer did with it, summed over frames.

    `errors_m` and `sizes_m` get one entry per frame in which it was found.
    """

    name: str
    # Where the sheet says it is, as (x, y) in the `map` frame.
    map_xy_m: np.ndarray
    # Frames in which it should have been visible.
    in_view: int = 0
    # Of those, frames with a candidate within the match radius.
    found: int = 0
    # Distance from the sheet position to the nearest candidate, per found frame.
    errors_m: list = field(default_factory=list)
    # Largest dimension of that candidate, per found frame.
    sizes_m: list = field(default_factory=list)


@dataclass
class Tally:
    """Totals over the whole run, and the points the picture is drawn from.

    All positions are (x, y) in the `map` frame, one entry per candidate per
    frame, so a thing seen in 100 frames appears 100 times.
    """

    # Frames the proposer was run on.
    frames: int = 0
    # Candidates over all frames, matched or not.
    candidates: int = 0
    # Candidates near no sheet position: real unlisted things, and noise.
    unmatched_xy_m: list = field(default_factory=list)
    # Candidates within the match radius of some sheet position.
    matched_xy_m: list = field(default_factory=list)
    # Where the robot was at each scored frame.
    path_xy_m: list = field(default_factory=list)


def read_truth(path: Path) -> list[ObjectScore]:
    """The sheet as a list of objects with `map` positions.

    In: a CSV with columns `name`, `sheet_x_m`, `sheet_y_m`.
    Out: one `ObjectScore` per row, counts at zero.

    The sheet has y ahead of the robot's start and x to its right. The `map`
    frame has x ahead and y to the left, so map (x, y) = (sheet_y, -sheet_x).
    """
    with path.open() as handle:
        # DictReader gives one dict per row, keyed by the header line.
        return [
            ObjectScore(
                row["name"],
                np.array([float(row["sheet_y_m"]), -float(row["sheet_x_m"])]),
            )
            for row in csv.DictReader(handle)
        ]


def is_in_view(map_xy_m, base_in_map, camera_in_base, intrinsics, image_shape) -> bool:
    """Whether a floor position projects inside the image, 0.5 to 2 m away.

    In: the object's `map` position, the robot's pose in `map` at this frame,
    the fixed camera mounting, the depth image's intrinsics and its shape.
    Out: True when the proposer had a fair chance to see the object.

    The position goes `map` -> robot -> camera, then through the pinhole
    model to a pixel. It is in view when it is in the range band, in front
    of the lens, and its pixel is inside the image. The side margin keeps out
    objects that would be cut by the image edge, which the proposer rejects
    on purpose. Nothing checks whether something else stands in the way.
    """
    # Solving base_in_map * p_base = p_map is the same as applying the inverse.
    in_map = np.array([map_xy_m[0], map_xy_m[1], OBJECT_CENTRE_HEIGHT_M, 1.0])
    in_base = np.linalg.solve(base_in_map, in_map)
    # Range along the floor from the robot's centre, as the proposer uses.
    if not VIEW_MIN_M <= np.hypot(in_base[0], in_base[1]) <= VIEW_MAX_M:
        return False
    x_m, y_m, z_m, _ = np.linalg.solve(camera_in_base, in_base)
    # The camera frame is optical: z is the distance ahead of the lens.
    if z_m <= 0:
        return False
    # The pinhole model: where that point falls in the image.
    col = intrinsics.fx_px * x_m / z_m + intrinsics.cx_px
    row = intrinsics.fy_px * y_m / z_m + intrinsics.cy_px
    # Only the sides get a margin: a point above the top or below the bottom
    # row is simply out of view.
    margin_px = 20
    return margin_px <= col < image_shape[1] - margin_px and 0 <= row < image_shape[0]


def score_frame(frame, session, intrinsics, tuning, objects, tally) -> None:
    """Run the proposer on one frame and add its outcome to the counts.

    In: one frame (depth image and the robot's pose), the session's camera
    geometry, the proposer's tuning.
    Changes: every `ObjectScore` in `objects`, and `tally`.

    A candidate is *matched* when it is within the match radius of any sheet
    position, whether or not that object counts as in view; otherwise it is
    *unmatched*. An object is scored only in frames where it is in view, and
    then against its nearest candidate.
    """
    candidates = propose(frame.depth_mm, intrinsics, session.camera_in_base, tuning)
    # Candidates come out in the robot's frame; the pose recorded for this
    # frame moves them into `map`. reshape keeps the maths valid with none.
    in_base = np.array([[c.x_m, c.y_m, 0.0, 1.0] for c in candidates]).reshape(-1, 4)
    in_map_xy = (in_base @ frame.base_in_map.T)[:, :2]
    # One flag per candidate: set once any sheet position claims it.
    is_matched = np.zeros(len(candidates), dtype=bool)
    for scored in objects:
        # Distance from this object's sheet position to every candidate.
        distances_m = np.linalg.norm(in_map_xy - scored.map_xy_m, axis=1)
        near = distances_m <= MATCH_RADIUS_M
        # Marked before the in-view test: a candidate beside an object is
        # explained by it even in a frame where the object is not scored.
        is_matched |= near
        if not is_in_view(
            scored.map_xy_m,
            frame.base_in_map,
            session.camera_in_base,
            intrinsics,
            frame.depth_mm.shape,
        ):
            continue
        scored.in_view += 1
        # `near` is empty when the frame has no candidates, so check it first.
        if near.any():
            # The nearest candidate stands for the object in this frame.
            best = int(np.argmin(distances_m))
            scored.found += 1
            scored.errors_m.append(distances_m[best])
            scored.sizes_m.append(candidates[best].size_m)
    # Frame totals, and the points for the picture.
    tally.frames += 1
    tally.candidates += len(candidates)
    tally.matched_xy_m.extend(in_map_xy[is_matched])
    tally.unmatched_xy_m.extend(in_map_xy[~is_matched])
    # The last column of the pose is the robot's position in `map`.
    tally.path_xy_m.append(frame.base_in_map[:2, 3])


def persistent_spots(xy_m: list, cell_m: float = 0.2, top: int = 8) -> list:
    """The grid cells that collected the most candidates.

    In: `map` positions, one per candidate per frame.
    Out: up to `top` pairs of (cell centre in metres, count), fullest first.

    A cell with a high count is a place where something was proposed in many
    frames: a real thing that is not on the sheet. Noise spreads thinly.
    """
    if not xy_m:
        return []
    # Which 20 cm cell each position falls in.
    cells = np.floor(np.array(xy_m) / cell_m).astype(int)
    # Each distinct cell once, with how many positions landed in it.
    unique, counts = np.unique(cells, axis=0, return_counts=True)
    # Fullest first, cut to the top few.
    order = np.argsort(counts)[::-1][:top]
    # + 0.5 turns a cell's index into the position of its centre.
    return [((unique[i] + 0.5) * cell_m, int(counts[i])) for i in order]


def draw_picture(path: Path, objects, tally) -> None:
    """Write a top-down picture of the whole run.

    Grey: where the robot was. Red: unmatched candidates. Green: matched
    candidates. Blue circle: a sheet position, drawn at the match radius.
    The robot's start is at the centre, facing up; left is to the left.
    """
    # A white square; OpenCV colours are (blue, green, red).
    side_px = int(2 * PICTURE_HALF_M * PICTURE_PX_PER_M)
    picture = np.full((side_px, side_px, 3), 255, np.uint8)

    def pixel(xy_m):
        # map x (ahead) runs up the picture, map y (left) runs to the left.
        col = int((PICTURE_HALF_M - xy_m[1]) * PICTURE_PX_PER_M)
        row = int((PICTURE_HALF_M - xy_m[0]) * PICTURE_PX_PER_M)
        return col, row

    # Drawn in this order so the matched dots and the path stay visible on
    # top of the many unmatched ones.
    for xy_m in tally.unmatched_xy_m:
        cv2.circle(picture, pixel(xy_m), 1, (0, 0, 255), -1)
    for xy_m in tally.matched_xy_m:
        cv2.circle(picture, pixel(xy_m), 1, (0, 160, 0), -1)
    for xy_m in tally.path_xy_m:
        cv2.circle(picture, pixel(xy_m), 1, (150, 150, 150), -1)
    # Each sheet position as a circle of the match radius, with its name.
    for scored in objects:
        centre = pixel(scored.map_xy_m)
        cv2.circle(
            picture, centre, int(MATCH_RADIUS_M * PICTURE_PX_PER_M), (255, 0, 0), 1
        )
        cv2.putText(
            picture,
            scored.name,
            (centre[0] + 8, centre[1] - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 0, 0),
            1,
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    # imwrite returns False instead of raising when it cannot write.
    if not cv2.imwrite(str(path), picture):
        raise OSError(f"could not write {path}")


def report(objects, tally) -> None:
    """Print the table described at the top of this file."""
    print(f"frames scored: {tally.frames}")
    print(f"{'object':16s} in view  found  share  median error  median size")
    for scored in objects:
        # An object never in view, or never found, has no share or median:
        # print "nan" for it, not a made-up zero.
        share = scored.found / scored.in_view if scored.in_view else float("nan")
        error_m = np.median(scored.errors_m) if scored.errors_m else float("nan")
        size_m = np.median(scored.sizes_m) if scored.sizes_m else float("nan")
        print(
            f"{scored.name:16s} {scored.in_view:7d} {scored.found:6d} {share:6.0%}"
            f" {error_m:11.2f} m {size_m:10.2f} m"
        )
    # Per-frame averages over every scored frame, including empty ones.
    unmatched = len(tally.unmatched_xy_m)
    print(f"candidates per frame: {tally.candidates / tally.frames:.2f}")
    print(f"unmatched candidates per frame: {unmatched / tally.frames:.2f}")
    print("where the unmatched candidates gather (map x, y; count):")
    for centre_m, count in persistent_spots(tally.unmatched_xy_m):
        print(f"  ({centre_m[0]:5.1f}, {centre_m[1]:5.1f})  {count}")


def main() -> None:
    """Read the arguments, score the recording, print the table."""
    # The first line of this file's docstring is the one-line description.
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("bag_dir", type=Path)
    parser.add_argument("truth_csv", type=Path)
    # Frames arrive at 10 a second; every fifth is 2 a second, which is
    # what "selected frames" means on the robot.
    parser.add_argument("--every", type=int, default=5)
    parser.add_argument("--picture", type=Path)
    args = parser.parse_args()
    # Reads the transforms and camera geometry; the pictures come later.
    session = Session(args.bag_dir)
    objects = read_truth(args.truth_csv)
    tuning = ProposerTuning()
    tally = Tally()
    # The depth image's size is only known once the first frame is read.
    intrinsics = None
    for frame in session.frames(args.every):
        if intrinsics is None:
            intrinsics = session.depth_intrinsics(frame.depth_mm.shape[1])
        score_frame(frame, session, intrinsics, tuning, objects, tally)
    if tally.frames == 0:
        raise SystemExit(f"no frames with both depth and RGB in {args.bag_dir}")
    report(objects, tally)
    if args.picture:
        draw_picture(args.picture, objects, tally)


if __name__ == "__main__":
    main()
