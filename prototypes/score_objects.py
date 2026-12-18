#!/usr/bin/env python3
# score_objects — anchoring and association on a session, scored against the sheet
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-18
# Updated: 2026-12-18
# Open Source Under MIT license
"""Answers proofs of concept 5 and 6 of F38 on one recording.

    python3 score_objects.py <bag_dir> <posegraph> <truth.csv> [--every N]
                             [--gate M] [--picture out.png]

Proof 5, anchoring: does one can stay one object after the map corrects
itself? Proof 6, association: does the number of objects match the sheet,
with close pairs kept apart?

What it does
------------
1. Runs the proposer on every Nth frame and keeps each candidate in the
   robot's own frame, with the frame's time. Stored that way, a candidate
   can be put on the map with any version of the robot's path.
2. Puts the candidates on the map twice: with the poses *recorded* while
   driving, and with the *corrected* path from the saved posegraph.
3. Runs association on each, and scores the promoted objects against the
   sheet.

How to read the output
----------------------
One block per path. For each sheet object:

- *objects*: promoted objects within the match radius. **1 is right.** 0 is
  a miss; 2 or more means one real thing was split, which is what a wrong
  pose does.
- *error*: distance from the sheet position to the nearest of them.
- *spread*: how far that object's sightings scatter around its centre (RMS).
  Anchoring should make this smaller.
- *sightings*, *views*: how many sightings it has, from how many viewpoints.
- *size*: the median largest dimension of its sightings.

Then the totals: promoted objects in all, how many are on the sheet, and
how many are not. The ones not on the sheet are listed with their size, so
real furniture can be told from noise by eye.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from associate import AssociationTuning, Sighting, associate
from bag_reader import Session
from posegraph_reader import corrected_odom_track, read_key_scans
from proposer import ProposerTuning, propose
from score_proposer import MATCH_RADIUS_M, read_truth

PICTURE_PX_PER_M = 150
PICTURE_HALF_M = 3.5


@dataclass(frozen=True)
class RawSighting:
    """A candidate before it is placed on the map."""

    # When its frame was taken, seconds since 1970.
    stamp_s: float
    # Its position in the robot's frame: (ahead, left, 0, 1), ready to be
    # multiplied by a 4x4 pose.
    in_base: np.ndarray
    # The candidate's largest dimension and height, from the proposer.
    size_m: float
    height_m: float


def collect(session: Session, every_n: int) -> list[RawSighting]:
    """Run the proposer over the recording.

    In: the session, and `every_n` (keep one frame in this many).
    Out: every candidate of every kept frame, in the robot's frame.
    """
    tuning = ProposerTuning()
    intrinsics = None
    raw = []
    for frame in session.frames(every_n):
        # The depth image's size is only known once the first frame is read.
        if intrinsics is None:
            intrinsics = session.depth_intrinsics(frame.depth_mm.shape[1])
        for candidate in propose(
            frame.depth_mm, intrinsics, session.camera_in_base, tuning
        ):
            in_base = np.array([candidate.x_m, candidate.y_m, 0.0, 1.0])
            raw.append(
                RawSighting(
                    frame.stamp_s, in_base, candidate.size_m, candidate.height_m
                )
            )
    return raw


def place(raw: list[RawSighting], session: Session, odom_in_map) -> list[Sighting]:
    """Put the candidates on the map with one version of the robot's path.

    In:
      raw          candidates in the robot's frame, from `collect`.
      session      gives the odometry (`base_in_odom`), which does not change.
      odom_in_map  a `PoseTrack` for `map -> odom`: the recorded one, or the
                   corrected one from the posegraph.
    Out: one `Sighting` per candidate, with the robot's position at that time.
    """
    placed = []
    for item in raw:
        base_in_map = odom_in_map.at(item.stamp_s) @ session.base_in_odom.at(
            item.stamp_s
        )
        placed.append(
            Sighting(
                item.stamp_s,
                (base_in_map @ item.in_base)[:2],
                base_in_map[:2, 3],
                item.size_m,
                item.height_m,
            )
        )
    return placed


def report(title: str, objects, truth) -> None:
    """Print one block: how the promoted objects compare with the sheet.

    In: a heading, every object from `associate`, and the sheet's objects.
    """
    promoted = [tracked for tracked in objects if tracked.is_promoted]
    print(f"\n{title}")
    print(f"  {'object':14s} objects  error  spread  sightings  views   size")
    on_sheet = set()
    for scored in truth:
        near = [
            tracked
            for tracked in promoted
            if np.linalg.norm(tracked.xy_m - scored.map_xy_m) <= MATCH_RADIUS_M
        ]
        on_sheet.update(id(tracked) for tracked in near)
        if not near:
            print(f"  {scored.name:14s} {0:7d}")
            continue
        # The nearest one stands for the object in the rest of the line.
        best = min(near, key=lambda t: np.linalg.norm(t.xy_m - scored.map_xy_m))
        error_m = np.linalg.norm(best.xy_m - scored.map_xy_m)
        print(
            f"  {scored.name:14s} {len(near):7d} {error_m:6.2f} {best.spread_m:7.3f}"
            f" {len(best.sightings):10d} {best.viewpoint_count:6d} {best.size_m:6.2f}"
        )
    others = [tracked for tracked in promoted if id(tracked) not in on_sheet]
    print(
        f"  objects in all: {len(objects)}, promoted: {len(promoted)},"
        f" on the sheet: {len(on_sheet)}, not on the sheet: {len(others)}"
    )
    print("  promoted, not on the sheet (map x, y; size; sightings; views):")
    for tracked in sorted(others, key=lambda t: -len(t.sightings)):
        print(
            f"    ({tracked.xy_m[0]:5.2f}, {tracked.xy_m[1]:5.2f})"
            f"  {tracked.size_m:4.2f} m  {len(tracked.sightings):4d}"
            f"  {tracked.viewpoint_count:2d}"
        )


def draw_picture(path: Path, objects, truth) -> None:
    """Write a top-down picture of the objects found with the corrected path.

    Grey dots: every sighting. Green ring: a promoted object, drawn at its
    own size. Blue circle: a sheet position, at the match radius. The
    robot's start is at the centre, facing up.
    """
    side_px = int(2 * PICTURE_HALF_M * PICTURE_PX_PER_M)
    picture = np.full((side_px, side_px, 3), 255, np.uint8)

    def pixel(xy_m):
        # map x (ahead) runs up the picture, map y (left) runs to the left.
        col = int((PICTURE_HALF_M - xy_m[1]) * PICTURE_PX_PER_M)
        row = int((PICTURE_HALF_M - xy_m[0]) * PICTURE_PX_PER_M)
        return col, row

    for tracked in objects:
        for sighting in tracked.sightings:
            cv2.circle(picture, pixel(sighting.map_xy_m), 1, (170, 170, 170), -1)
    for tracked in objects:
        if tracked.is_promoted:
            radius_px = max(4, int(tracked.size_m / 2 * PICTURE_PX_PER_M))
            cv2.circle(picture, pixel(tracked.xy_m), radius_px, (0, 160, 0), 2)
    for scored in truth:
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


def main() -> None:
    """Read the arguments, run both versions of the path, print both blocks."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("bag_dir", type=Path)
    parser.add_argument("posegraph", type=Path)
    parser.add_argument("truth_csv", type=Path)
    # Frames arrive at 10 a second; every fifth is 2 a second.
    parser.add_argument("--every", type=int, default=5)
    # Overrides the smallest association gate, in metres, to try other values.
    parser.add_argument("--gate", type=float, default=AssociationTuning().gate_m)
    parser.add_argument("--picture", type=Path)
    args = parser.parse_args()
    session = Session(args.bag_dir)
    truth = read_truth(args.truth_csv)
    tuning = AssociationTuning(gate_m=args.gate)
    raw = collect(session, args.every)
    if not raw:
        raise SystemExit(f"the proposer found nothing in {args.bag_dir}")
    key_scans = read_key_scans(args.posegraph, session.base_in_odom)
    corrected = corrected_odom_track(key_scans, session.base_in_odom.stamps_s[0])
    print(
        f"candidates: {len(raw)}, key scans: {len(key_scans)}, smallest gate: {args.gate} m"
    )
    recorded_objects = associate(place(raw, session, session.odom_in_map), tuning)
    report("With the poses recorded while driving", recorded_objects, truth)
    corrected_objects = associate(place(raw, session, corrected), tuning)
    report("With the corrected path from the posegraph", corrected_objects, truth)
    if args.picture:
        draw_picture(args.picture, corrected_objects, truth)


if __name__ == "__main__":
    main()
