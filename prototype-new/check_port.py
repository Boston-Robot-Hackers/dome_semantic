#!/usr/bin/env python3
# check_port — the ported discovery chain against the prototypes, on one recording
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-20
# Updated: 2026-12-21
# Open Source Under MIT license
"""TF39.2's check: `dome_semantic.discovery` gives what the prototypes give.

Each stage is fed the same input in both versions and the outputs compared:
the proposer on every cached depth picture, placement through the same key
scans, association, the wall test, and the see-through verdicts. Prints one
line per stage and exits non-zero on the first difference.

Run from `prototype-new/`, with `PYTHONPATH=.:../prototypes:..`:
  python3 check_port.py ~/.dome/bags/disc3 ~/.dome/slam_maps/disc3
"""

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml
from associate import AssociationTuning, associate
from bag_reader import Session
from posegraph_reader import corrected_odom_track, read_key_scans
from run_h1 import load_cache, sightings_from, views_from
from see_through import Cylinder, SeeThroughTuning, count_verdicts
from structure_map import StructureMap, StructureTuning

from dome_semantic.discovery import objects as new_objects
from dome_semantic.discovery import see_through as new_see_through
from dome_semantic.discovery.placement import (
    CorrectionTrack,
    HeldSighting,
    KeyScan,
    place_ready,
)
from dome_semantic.discovery.proposer import ProposerTuning, propose
from dome_semantic.discovery.structure import StructureMap as NewStructureMap

# The prototype's verdicts, by value, under their names in the package.
NEW_VERDICT = {
    "seen": new_see_through.Verdict.HIT,
    "through": new_see_through.Verdict.MISS,
    "blocked": new_see_through.Verdict.BLOCKED,
    "unknown": new_see_through.Verdict.UNKNOWN,
}

# Positions computed two ways may differ by rounding, no more.
SAME_M = 1e-9


def check(stage: str, is_same: bool, detail: str) -> None:
    print(f"{stage:12s} {'same' if is_same else 'DIFFERENT'}: {detail}")
    if not is_same:
        sys.exit(1)


def check_proposer(session: Session, cache: dict) -> None:
    intrinsics = session.depth_intrinsics(cache["depth_mm"].shape[2])
    found = []
    for stamp_s, depth_mm in zip(cache["stamps_s"], cache["depth_mm"], strict=True):
        for item in propose(
            depth_mm, intrinsics, session.camera_in_base, ProposerTuning()
        ):
            found.append((stamp_s, item.x_m, item.y_m, item.size_m, item.height_m))
    new = np.array(found).reshape(-1, 5)
    old = np.column_stack(
        [
            cache[k]
            for k in (
                "cand_stamp_s",
                "cand_x_m",
                "cand_y_m",
                "cand_size_m",
                "cand_height_m",
            )
        ]
    )
    is_same = new.shape == old.shape and np.allclose(new, old, atol=SAME_M)
    check(
        "proposer",
        is_same,
        f"{len(new)} candidates over {len(cache['stamps_s'])} frames",
    )


def ported_track(key_scans, start_s: float) -> CorrectionTrack:
    track = CorrectionTrack(start_s)
    for scan in key_scans:
        track.add(KeyScan(scan.stamp_s, scan.odom_pose, scan.corrected_pose))
    return track


def check_placement(session: Session, cache: dict, key_scans, corrected):
    """Out: (old sightings, new sightings), over the stamps both can place."""
    track = ported_track(key_scans, session.base_in_odom.stamps_s[0])
    held = [
        HeldSighting(
            stamp_s,
            session.base_in_odom.at(stamp_s),
            np.array([x_m, y_m]),
            size_m,
            height_m,
        )
        for stamp_s, x_m, y_m, size_m, height_m in zip(
            cache["cand_stamp_s"],
            cache["cand_x_m"],
            cache["cand_y_m"],
            cache["cand_size_m"],
            cache["cand_height_m"],
            strict=True,
        )
    ]
    new, waiting = place_ready(held, track)
    old = [
        s
        for s in sightings_from(cache, session, corrected)
        if s.stamp_s <= track.last_stamp_s
    ]
    gaps_m = [
        max(
            np.abs(a.map_xy_m - b.map_xy_m).max(),
            np.abs(a.robot_xy_m - b.robot_xy_m).max(),
        )
        for a, b in zip(old, new, strict=True)
    ]
    check(
        "placement",
        len(old) == len(new) and max(gaps_m) < 1e-6,
        f"{len(new)} placed, {len(waiting)} after the last key scan held back, "
        f"largest difference {max(gaps_m):.1e} m",
    )
    return old, new


def check_association(old_sightings, new_sightings):
    old = associate(old_sightings, AssociationTuning())
    catalogue = new_objects.ObjectCatalogue(new_objects.AssociationTuning())
    for sighting in sorted(new_sightings, key=lambda s: s.stamp_s):
        catalogue.add(
            new_objects.Sighting(
                sighting.stamp_s,
                sighting.map_xy_m,
                sighting.robot_xy_m,
                sighting.size_m,
                sighting.height_m,
            )
        )
    catalogue.settle()
    new = catalogue.objects
    pairs = list(zip(old, new, strict=False))
    is_same = len(old) == len(new) and all(
        len(a.sightings) == len(b.sightings)
        and np.allclose(a.xy_m, b.xy_m, atol=1e-6)
        and a.is_promoted == b.is_promoted
        and a.viewpoint_count == b.viewpoint_count
        for a, b in pairs
    )
    promoted = sum(b.is_promoted for b in new)
    check("association", is_same, f"{len(new)} objects, {promoted} promoted")
    return [(a, b) for a, b in pairs if b.is_promoted]


# The grey `map_saver` writes for a cell never seen.
UNKNOWN_PGM = 205


def ported_walls(map_yaml: Path) -> NewStructureMap:
    """The ported map, built from the same `.pgm` the prototype reads."""
    saved = yaml.safe_load(map_yaml.read_text())
    cells = cv2.imread(str(map_yaml.parent / saved["image"]), cv2.IMREAD_GRAYSCALE)
    # A `.pgm` has its top row at the far end of map y; a grid starts at the origin.
    is_occupied = np.flipud(cells < 255 * (1 - saved["occupied_thresh"]))
    is_unknown = np.flipud(cells == UNKNOWN_PGM)
    return NewStructureMap(
        is_occupied, is_unknown, saved["resolution"], tuple(saved["origin"][:2])
    )


def check_walls(map_yaml: Path, promoted) -> None:
    old_map, new_map = StructureMap(map_yaml), ported_walls(map_yaml)
    old = [old_map.is_structure(a.xy_m, StructureTuning()) for a, _ in promoted]
    new = [new_map.is_structure(b.xy_m, StructureTuning()) for _, b in promoted]
    check("walls", old == new, f"{sum(new)} of {len(new)} promoted on a wall")


def check_see_through(session: Session, cache: dict, corrected, promoted) -> None:
    views = views_from(cache, session, corrected)
    old_tuning, new_tuning = SeeThroughTuning(), new_see_through.SeeThroughTuning()
    is_same, dropped = True, 0
    for old_object, new_object in promoted:
        radius_m = old_object.size_m / 2 + old_tuning.position_slack_m
        old = count_verdicts(
            Cylinder(old_object.xy_m, radius_m, old_object.height_m), views, old_tuning
        )
        new = new_see_through.count_verdicts(
            new_see_through.Cylinder(new_object.xy_m, radius_m, new_object.height_m),
            views,
            new_tuning,
        )
        is_same &= [old[v] for v in old] == [
            new[NEW_VERDICT[v.value]] for v in old
        ]
        dropped += new_see_through.is_dropped(
            new[new_see_through.Verdict.HIT], new[new_see_through.Verdict.MISS]
        )
    check("see-through", is_same, f"{dropped} of {len(promoted)} promoted dropped")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bag", type=Path)
    parser.add_argument("map_stem", type=Path, help="the saved map, without suffix")
    args = parser.parse_args()
    session = Session(args.bag)
    cache = load_cache(session, 5, ProposerTuning().left_margin_px)
    key_scans = read_key_scans(
        args.map_stem.with_suffix(".posegraph"), session.base_in_odom
    )
    corrected = corrected_odom_track(key_scans, session.base_in_odom.stamps_s[0])
    check_proposer(session, cache)
    old_sightings, new_sightings = check_placement(session, cache, key_scans, corrected)
    promoted = check_association(old_sightings, new_sightings)
    check_walls(args.map_stem.with_suffix(".yaml"), promoted)
    check_see_through(session, cache, corrected, promoted)


if __name__ == "__main__":
    main()
