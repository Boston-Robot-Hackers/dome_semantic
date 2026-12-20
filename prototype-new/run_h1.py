#!/usr/bin/env python3
# run_h1 — the baseline objects of a recording, before and after see-through
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-20
# Updated: 2026-12-20
# Open Source Under MIT license
"""Hypothesis H1 of the merged design, on one recording.

    PYTHONPATH=../prototypes python3 run_h1.py <bag_dir> <posegraph> <truth.csv>
        [--map map.yaml] [--picture out.png] [--photos DIR] [--every N]
        [--left-margin PX]

`--photos` writes one colour photo per listed and per dropped object, with
a box where the object should be (`object_photos.py`).

It reuses the baseline in `../prototypes/` unchanged: the proposer, the
reader, the corrected path, association and the report. Only the
see-through step is new (`see_through.py`).

1. Run the proposer over every Nth frame, keeping the depth pictures. The
   result is cached in `cache/`, since reading a bag takes minutes.
2. Place the candidates through the corrected path and associate them: the
   baseline's objects.
3. For each promoted object, count the verdicts of every kept frame.
4. Print the baseline report, a table of verdicts, and the report again
   with the seen-through objects dropped.

`--left-margin` changes the proposer's left band, only to rebuild the
numbering of an older run (`disc1` was labelled with a band of 3).
"""

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np
from associate import AssociationTuning, Sighting, associate
from bag_reader import Session
from explain_object import write_explained
from object_photos import write_photos
from posegraph_reader import corrected_odom_track, read_key_scans
from proposer import ProposerTuning, propose
from score_objects import draw_picture, report, unlisted_objects
from score_proposer import MATCH_RADIUS_M, read_truth
from see_through import (
    Cylinder,
    DepthView,
    SeeThroughTuning,
    Verdict,
    count_verdicts,
    is_seen_through,
)
from structure_map import StructureMap

CACHE_DIR = Path(__file__).parent / "cache"


def build_cache(session: Session, every_n: int, tuning: ProposerTuning) -> dict:
    """Candidates and depth pictures of every Nth frame, as arrays.

    Out: `stamps_s` (F,), `depth_mm` (F, rows, cols), and per candidate
    `cand_stamp_s`, `cand_x_m`, `cand_y_m` (in the robot's frame),
    `cand_size_m`, `cand_height_m`.
    """
    stamps_s, depths, candidates = [], [], []
    intrinsics = None
    for frame in session.frames(every_n):
        if intrinsics is None:
            intrinsics = session.depth_intrinsics(frame.depth_mm.shape[1])
        stamps_s.append(frame.stamp_s)
        depths.append(frame.depth_mm)
        for found in propose(
            frame.depth_mm, intrinsics, session.camera_in_base, tuning
        ):
            candidates.append(
                (frame.stamp_s, found.x_m, found.y_m, found.size_m, found.height_m)
            )
    table = np.array(candidates).reshape(-1, 5)
    return {
        "stamps_s": np.array(stamps_s),
        "depth_mm": np.stack(depths),
        "cand_stamp_s": table[:, 0],
        "cand_x_m": table[:, 1],
        "cand_y_m": table[:, 2],
        "cand_size_m": table[:, 3],
        "cand_height_m": table[:, 4],
    }


def load_cache(session: Session, every_n: int, left_margin_px: int) -> dict:
    """The cache for this recording and these settings, built if missing."""
    path = CACHE_DIR / f"{session.bag_dir.name}-every{every_n}-left{left_margin_px}.npz"
    if not path.exists():
        tuning = replace(ProposerTuning(), left_margin_px=left_margin_px)
        CACHE_DIR.mkdir(exist_ok=True)
        np.savez(path, **build_cache(session, every_n, tuning))
    return dict(np.load(path))


def base_in_map_at(session: Session, odom_in_map, stamp_s: float) -> np.ndarray:
    """The robot's 4x4 pose in `map` through the given correction."""
    return odom_in_map.at(stamp_s) @ session.base_in_odom.at(stamp_s)


def sightings_from(cache: dict, session: Session, odom_in_map) -> list[Sighting]:
    """The cached candidates placed on the map through one path."""
    placed = []
    for stamp_s, x_m, y_m, size_m, height_m in zip(
        cache["cand_stamp_s"],
        cache["cand_x_m"],
        cache["cand_y_m"],
        cache["cand_size_m"],
        cache["cand_height_m"],
        strict=True,
    ):
        base_in_map = base_in_map_at(session, odom_in_map, stamp_s)
        map_xy_m = (base_in_map @ [x_m, y_m, 0.0, 1.0])[:2]
        placed.append(Sighting(stamp_s, map_xy_m, base_in_map[:2, 3], size_m, height_m))
    return placed


def views_from(cache: dict, session: Session, odom_in_map) -> list[DepthView]:
    """The cached depth pictures, each with the camera's pose in `map`."""
    intrinsics = session.depth_intrinsics(cache["depth_mm"].shape[2])
    views = []
    for stamp_s, depth_mm in zip(cache["stamps_s"], cache["depth_mm"], strict=True):
        camera_in_map = (
            base_in_map_at(session, odom_in_map, stamp_s) @ session.camera_in_base
        )
        views.append(
            DepthView(depth_mm, intrinsics, camera_in_map, np.linalg.inv(camera_in_map))
        )
    return views


def object_names(objects, truth) -> dict[int, str]:
    """A name per promoted object: its sheet name, or `uN` as in the report."""
    names = {}
    for number, tracked in enumerate(unlisted_objects(objects, truth), start=1):
        names[id(tracked)] = f"u{number}"
    for scored in truth:
        for tracked in objects:
            distance_m = np.linalg.norm(tracked.xy_m - scored.map_xy_m)
            if tracked.is_promoted and distance_m <= MATCH_RADIUS_M:
                names[id(tracked)] = scored.name
    return names


def judge(objects, views, truth, tuning: SeeThroughTuning) -> list:
    """Print each promoted object's verdicts; return the ones seen through."""
    names = object_names(objects, truth)
    print("\nSee-through verdicts, promoted objects (frames in view):")
    print(f"  {'object':14s} {'map x, y':>13s}  size  seen through blocked unknown")
    dropped = []
    for tracked in sorted(objects, key=lambda t: names.get(id(t), "")):
        if not tracked.is_promoted:
            continue
        cylinder = Cylinder(
            tracked.xy_m, tracked.size_m / 2 + tuning.position_slack_m, tracked.height_m
        )
        counts = count_verdicts(cylinder, views, tuning)
        is_dropped = is_seen_through(counts)
        if is_dropped:
            dropped.append(tracked)
        print(
            f"  {names[id(tracked)]:14s} ({tracked.xy_m[0]:5.2f}, {tracked.xy_m[1]:5.2f})"
            f" {tracked.size_m:5.2f} {counts[Verdict.SEEN]:5d}"
            f" {counts[Verdict.THROUGH]:7d} {counts[Verdict.BLOCKED]:7d}"
            f" {counts[Verdict.UNKNOWN]:7d}{'  DROPPED' if is_dropped else ''}"
        )
    return dropped


def draw_dropped(path: Path, objects, dropped, truth, walls) -> None:
    """A second picture, `<name>_dropped.png`, with only the dropped objects.

    They are numbered as `draw_picture` numbers them, most sightings first,
    and the numbering is printed, so each can be named from the picture.
    """
    kept = [tracked for tracked in objects if tracked.is_promoted]
    for tracked in kept:
        tracked.is_promoted = tracked in dropped
    print("\nDropped, as numbered in the _dropped picture:")
    for number, tracked in enumerate(unlisted_objects(objects, truth), start=1):
        print(f"  {number:2d}  ({tracked.xy_m[0]:5.2f}, {tracked.xy_m[1]:5.2f})")
    draw_picture(path.with_name(f"{path.stem}_dropped.png"), objects, truth, walls)
    for tracked in kept:
        tracked.is_promoted = True


def photo_names(objects, dropped, truth) -> list[tuple[str, object]]:
    """Names for the photos: each listed object, then each dropped one.

    Listed objects are named after the sheet, to show what a right box
    looks like; dropped ones `dropped-NN`, numbered as in the _dropped
    picture.
    """
    names = object_names(objects, truth)
    listed = [
        (f"listed-{names[id(tracked)].replace(' ', '-')}", tracked)
        for tracked in objects
        if tracked.is_promoted and not names[id(tracked)].startswith("u")
    ]
    still_promoted = [tracked for tracked in objects if tracked.is_promoted]
    for tracked in still_promoted:
        tracked.is_promoted = tracked in dropped
    numbered = [
        (f"dropped-{number:02d}", tracked)
        for number, tracked in enumerate(unlisted_objects(objects, truth), start=1)
    ]
    for tracked in still_promoted:
        tracked.is_promoted = True
    return listed + numbered


def main() -> None:
    """Read the arguments, run the baseline, judge it, report before and after."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("bag_dir", type=Path)
    parser.add_argument("posegraph", type=Path)
    parser.add_argument("truth_csv", type=Path)
    parser.add_argument("--every", type=int, default=5)
    parser.add_argument(
        "--left-margin", type=int, default=ProposerTuning().left_margin_px
    )
    parser.add_argument("--map", type=Path)
    parser.add_argument("--picture", type=Path)
    parser.add_argument("--photos", type=Path, help="folder for colour photos")
    parser.add_argument(
        "--explain",
        type=int,
        nargs="*",
        help="dropped objects' numbers, none for all: explained pictures to --photos",
    )
    args = parser.parse_args()
    session = Session(args.bag_dir)
    truth = read_truth(args.truth_csv)
    walls = StructureMap(args.map) if args.map else None
    cache = load_cache(session, args.every, args.left_margin)
    key_scans = read_key_scans(args.posegraph, session.base_in_odom)
    corrected = corrected_odom_track(key_scans, session.base_in_odom.stamps_s[0])
    objects = associate(sightings_from(cache, session, corrected), AssociationTuning())
    report("Baseline, corrected path", objects, truth, walls)
    views = views_from(cache, session, corrected)
    dropped = judge(objects, views, truth, SeeThroughTuning())
    if args.picture:
        draw_dropped(args.picture, objects, dropped, truth, walls)
    if args.photos:
        write_photos(
            args.photos,
            photo_names(objects, dropped, truth),
            views,
            cache["stamps_s"],
            session,
            args.every,
        )
    if args.explain is not None:
        named = dict(photo_names(objects, dropped, truth))
        numbers = args.explain or range(1, len(dropped) + 1)
        write_explained(
            args.photos,
            [(f"{number:02d}", named[f"dropped-{number:02d}"]) for number in numbers],
            [
                (key.removeprefix("listed-").replace("-", " "), other)
                for key, other in named.items()
                if key.startswith("listed-")
            ],
            views,
            cache["stamps_s"],
            session,
            walls,
            args.every,
        )
    for tracked in dropped:
        tracked.is_promoted = False
    report("After see-through", objects, truth, walls)
    if args.picture:
        draw_picture(args.picture, objects, truth, walls)


if __name__ == "__main__":
    main()
