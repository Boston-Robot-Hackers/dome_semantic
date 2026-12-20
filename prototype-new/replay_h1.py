#!/usr/bin/env python3
# replay_h1 — H1 with votes cast as frames arrive, against H1 over a whole run
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-20
# Updated: 2026-12-20
"""TF39.3's check: live see-through votes remove what offline H1 removes.

Run from `prototype-new/`, with `PYTHONPATH=.:../prototypes:..`:
  python3 replay_h1.py ~/.dome/bags/sun01 ~/.dome/slam_maps/sun01 \\
      sessions/sun01_truth_rotated.csv

Offline (`run_h1.py`): every frame is counted against each promoted
object's final place. Live (`dome_semantic.discovery`): the recording is fed
in time order. At each key scan the frames before it are placed; their
sightings join the catalogue, it is settled, and then their depth pictures
vote on every object as it stands. What comes after the last key scan stays
held, as it would live.

Prints the objects each way removes, matched by position, and whether any
listed object was removed.
"""

import argparse
from pathlib import Path

import numpy as np
from associate import AssociationTuning, associate
from bag_reader import Session
from posegraph_reader import corrected_odom_track, read_key_scans
from run_h1 import judge, load_cache, sightings_from, views_from
from score_proposer import MATCH_RADIUS_M, read_truth
from see_through import SeeThroughTuning

from dome_semantic.discovery import objects, see_through
from dome_semantic.discovery.placement import (
    CorrectionTrack,
    HeldSighting,
    HeldView,
    KeyScan,
    place_ready,
    place_ready_views,
)
from dome_semantic.discovery.proposer import ProposerTuning

# Two runs' objects are the same one when their centres are this close.
SAME_OBJECT_M = 0.15


def held_items(session: Session, cache: dict) -> tuple[list, list]:
    """The cache as live input: (held sightings, held depth frames)."""
    sightings = [
        HeldSighting(
            stamp_s, session.base_in_odom.at(stamp_s), np.array([x_m, y_m]),
            size_m, height_m,
        )
        for stamp_s, x_m, y_m, size_m, height_m in zip(
            cache["cand_stamp_s"], cache["cand_x_m"], cache["cand_y_m"],
            cache["cand_size_m"], cache["cand_height_m"], strict=True,
        )
    ]
    intrinsics = session.depth_intrinsics(cache["depth_mm"].shape[2])
    views = [
        HeldView(stamp_s, session.base_in_odom.at(stamp_s), depth_mm, intrinsics)
        for stamp_s, depth_mm in zip(
            cache["stamps_s"], cache["depth_mm"], strict=True
        )
    ]
    return sightings, views


def run_live(session: Session, cache: dict, key_scans) -> objects.ObjectCatalogue:
    """The catalogue after feeding the recording in time order."""
    track = CorrectionTrack(session.base_in_odom.stamps_s[0])
    catalogue = objects.ObjectCatalogue(objects.AssociationTuning())
    tuning = see_through.SeeThroughTuning()
    held_sightings, held_views = held_items(session, cache)
    for scan in key_scans:
        track.add(KeyScan(scan.stamp_s, scan.odom_pose, scan.corrected_pose))
        placed, held_sightings = place_ready(held_sightings, track)
        views, held_views = place_ready_views(
            held_views, track, session.camera_in_base
        )
        for sighting in sorted(placed, key=lambda s: s.stamp_s):
            catalogue.add(sighting)
        catalogue.settle()
        for view in views:
            see_through.add_votes(catalogue.objects, view, tuning)
    print(
        f"live: {len(held_sightings)} sightings and {len(held_views)} frames"
        " after the last key scan, still held"
    )
    return catalogue


def name_of(xy_m: np.ndarray, truth) -> str:
    for scored in truth:
        if np.linalg.norm(xy_m - scored.map_xy_m) <= MATCH_RADIUS_M:
            return scored.name
    return "-"


def compare(offline_xy: list, live_xy: list, truth) -> None:
    """Print each removed object, and in which run it was removed."""
    print(f"\n{'map x, y':>14s}  offline  live  sheet")
    rows = [(xy, True, False) for xy in offline_xy]
    for xy in live_xy:
        match = next(
            (i for i, row in enumerate(rows)
             if np.linalg.norm(row[0] - xy) <= SAME_OBJECT_M),
            None,
        )
        if match is None:
            rows.append((xy, False, True))
        else:
            rows[match] = (rows[match][0], True, True)
    for xy, is_offline, is_live in rows:
        print(
            f"({xy[0]:5.2f}, {xy[1]:5.2f})  {'yes' if is_offline else '-':>7s}"
            f"  {'yes' if is_live else '-':>4s}  {name_of(xy, truth)}"
        )
    both = sum(row[1] and row[2] for row in rows)
    print(f"\nremoved: offline {len(offline_xy)}, live {len(live_xy)}, both {both}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bag", type=Path)
    parser.add_argument("map_stem", type=Path, help="the saved map, without suffix")
    parser.add_argument("truth_csv", type=Path)
    args = parser.parse_args()
    session = Session(args.bag)
    truth = read_truth(args.truth_csv)
    cache = load_cache(session, 5, ProposerTuning().left_margin_px)
    key_scans = read_key_scans(
        args.map_stem.with_suffix(".posegraph"), session.base_in_odom
    )
    corrected = corrected_odom_track(key_scans, session.base_in_odom.stamps_s[0])
    offline = associate(sightings_from(cache, session, corrected), AssociationTuning())
    dropped = judge(offline, views_from(cache, session, corrected), truth,
                    SeeThroughTuning())
    catalogue = run_live(session, cache, key_scans)
    promoted = [t for t in catalogue.objects if t.is_promoted]
    removed = [
        t for t in promoted
        if see_through.is_dropped(t.hit_frames, t.miss_frames)
    ]
    print(f"live: {len(catalogue.objects)} objects, {len(promoted)} promoted")
    compare([t.xy_m for t in dropped], [t.xy_m for t in removed], truth)


if __name__ == "__main__":
    main()
