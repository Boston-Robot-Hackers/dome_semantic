#!/usr/bin/env python3
# scoring — a discovery run's object list, scored against an answer sheet
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-23
# Updated: 2026-12-29
# Open Source Under MIT license
"""Found, missed and named: one run against one sheet. No ROS.

    python3 -m dome_semantic.discovery.record.scoring <run folder> <sheet.csv>
            [--start_heading_deg D] [--start_right_m R] [--start_forward_m F]

The sheet is a CSV, one row per thing in the room:

    label,right_m,forward_m,kind,radius_m,right_names,acceptable_names

- `right_m`, `forward_m`: where it stands, from the robot's start. slam's
  `map` begins at the start pose, so x is forward and y is left. When the
  robot did not start on the sheet's origin facing its forward, the three
  options say where it did: `--start_right_m` and `--start_forward_m` on
  the sheet, and `--start_heading_deg`, the sheet's forward seen from the
  robot's, positive to its left.
- `kind`: `listed` for an object put there to be found, `fixed` for what
  the room holds anyway (furniture, posts), listed so that it is not
  counted as false.
- `radius_m`: how far an object's centre may be from that spot and still be
  it. Empty: `MATCH_RADIUS_M`. A sofa needs more.
- `right_names`, `acceptable_names`: names separated by `|`, any case.

A row's outcome is "kept" when it claims a promoted object within its
radius. Rows claim nearest first and an object goes to one row only, so two
things that touch need two objects: the row left without one is "shared".
Otherwise the outcome is the status of the nearest object within the
radius, which says what removed it ("candidate": not promoted), or "none"
when no object is there at all. A promoted object within no row's radius is
false.

A name is judged only for a kept row: "right", "acceptable", "wrong", or
"none" when no name was given.
"""

import argparse
import csv
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

MATCH_RADIUS_M = 0.25
KINDS = ("listed", "fixed")


@dataclass(frozen=True)
class StartPose:
    """Where the robot started, on the sheet."""

    right_m: float = 0.0
    forward_m: float = 0.0
    # The sheet's forward, seen from the robot's; positive to its left.
    heading_deg: float = 0.0


@dataclass(frozen=True)
class SheetRow:
    label: str
    # Where it stands, (x, y) in `map`.
    map_xy_m: tuple[float, float]
    kind: str
    radius_m: float
    right_names: frozenset[str]
    acceptable_names: frozenset[str]


@dataclass(frozen=True)
class RowScore:
    row: SheetRow
    # "kept", "shared", "none", or the status that removed it.
    outcome: str
    # The object the outcome rests on, and how far it is from the row's spot.
    object_id: int | None
    off_by_m: float | None
    # The claimed object, then the promoted ones within the radius that no
    # row claimed: more than one is a duplicate.
    kept_ids: tuple[int, ...]
    name: str
    # "right", "acceptable", "wrong" or "none"; "" when the row was not kept.
    name_verdict: str


@dataclass(frozen=True)
class RunScore:
    rows: list[RowScore]
    # Promoted objects within no row's radius.
    false_objects: list[dict]


def names_in(cell: str) -> frozenset[str]:
    return frozenset(name.strip().lower() for name in cell.split("|") if name.strip())


def read_sheet(path: Path, start: StartPose) -> list[SheetRow]:
    """The sheet's rows, placed in `map`. Raises ValueError on an unknown kind."""
    turn_rad = math.radians(start.heading_deg)
    rows = []
    with path.open(newline="") as sheet:
        for line in csv.DictReader(sheet):
            if line["kind"] not in KINDS:
                raise ValueError(f"{line['label']}: kind is {line['kind']!r}")
            ahead_m = float(line["forward_m"]) - start.forward_m
            left_m = start.right_m - float(line["right_m"])
            rows.append(
                SheetRow(
                    label=line["label"],
                    map_xy_m=(
                        ahead_m * math.cos(turn_rad) - left_m * math.sin(turn_rad),
                        ahead_m * math.sin(turn_rad) + left_m * math.cos(turn_rad),
                    ),
                    kind=line["kind"],
                    radius_m=float(line["radius_m"] or MATCH_RADIUS_M),
                    right_names=names_in(line["right_names"]),
                    acceptable_names=names_in(line["acceptable_names"]),
                )
            )
    return rows


def distance_m(row: SheetRow, found: dict) -> float:
    return math.hypot(found["x_m"] - row.map_xy_m[0], found["y_m"] - row.map_xy_m[1])


def name_verdict(row: SheetRow, name: str) -> str:
    if not name:
        return "none"
    if name.lower() in row.right_names:
        return "right"
    return "acceptable" if name.lower() in row.acceptable_names else "wrong"


def claims(objects: list[dict], sheet: list[SheetRow]) -> dict[int, dict]:
    """Which promoted object each row gets, by row index: nearest pairs first,
    an object to one row only, so two touching things need two objects."""
    pairs = sorted(
        (distance_m(row, found), index, found["object_id"], found)
        for index, row in enumerate(sheet)
        for found in objects
        if found["status"] == "promoted" and distance_m(row, found) <= row.radius_m
    )
    claimed: dict[int, dict] = {}
    taken_ids: set[int] = set()
    for _, index, object_id, found in pairs:
        if index not in claimed and object_id not in taken_ids:
            claimed[index] = found
            taken_ids.add(object_id)
    return claimed


def score_row(
    row: SheetRow, objects: list[dict], kept: dict | None, taken_ids: set[int]
) -> RowScore:
    """In: the object the row claimed, if any, and the ids every row claimed."""
    near = sorted(
        (found for found in objects if distance_m(row, found) <= row.radius_m),
        key=lambda found: distance_m(row, found),
    )
    if kept is not None:
        spare_ids = tuple(
            found["object_id"]
            for found in near
            if found["status"] == "promoted" and found["object_id"] not in taken_ids
        )
        return RowScore(
            row,
            "kept",
            kept["object_id"],
            distance_m(row, kept),
            (kept["object_id"], *spare_ids),
            kept["name"],
            name_verdict(row, kept["name"]),
        )
    if not near:
        return RowScore(row, "none", None, None, (), "", "")
    is_shared = near[0]["status"] == "promoted"
    return RowScore(
        row,
        "shared" if is_shared else near[0]["status"],
        near[0]["object_id"],
        distance_m(row, near[0]),
        (),
        "",
        "",
    )


def score_run(objects: list[dict], sheet: list[SheetRow]) -> RunScore:
    """In: the records of `objects.json` and the sheet's rows."""
    claimed = claims(objects, sheet)
    taken_ids = {found["object_id"] for found in claimed.values()}
    false_objects = [
        found
        for found in objects
        if found["status"] == "promoted"
        and all(distance_m(row, found) > row.radius_m for row in sheet)
    ]
    rows = [
        score_row(row, objects, claimed.get(index), taken_ids)
        for index, row in enumerate(sheet)
    ]
    return RunScore(rows, false_objects)


def report_lines(score: RunScore) -> list[str]:
    """The score as text: a line per row, the false objects, then the totals."""
    lines = []
    for each in score.rows:
        where = (
            ""
            if each.object_id is None
            else (f" #{each.object_id} off {each.off_by_m:.2f} m")
        )
        twice = f" DUPLICATES {each.kept_ids}" if len(each.kept_ids) > 1 else ""
        named = f" name {each.name!r}: {each.name_verdict}" if each.name_verdict else ""
        lines.append(
            f"{each.row.kind:6} {each.row.label:20} {each.outcome:9}"
            f"{where}{twice}{named}"
        )
    for found in score.false_objects:
        lines.append(
            f"false  #{found['object_id']} at ({found['x_m']:.2f}, "
            f"{found['y_m']:.2f}) size {found['size_m']:.2f} m "
            f"name {found['name']!r}"
        )
    listed = [each for each in score.rows if each.row.kind == "listed"]
    outcomes = Counter(each.outcome for each in listed)
    verdicts = Counter(each.name_verdict for each in listed if each.name_verdict)
    lines.append(
        f"listed {len(listed)}: "
        + ", ".join(f"{kind} {count}" for kind, count in outcomes.most_common())
    )
    lines.append(
        "names of kept listed: "
        + (
            ", ".join(f"{kind} {count}" for kind, count in verdicts.most_common())
            or "-"
        )
    )
    lines.append(f"false objects: {len(score.false_objects)}")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a discovery run")
    parser.add_argument("run_folder", type=Path)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--start_heading_deg", type=float, default=0.0)
    parser.add_argument("--start_right_m", type=float, default=0.0)
    parser.add_argument("--start_forward_m", type=float, default=0.0)
    args = parser.parse_args()
    objects = json.loads((args.run_folder / "objects.json").read_text())["objects"]
    start = StartPose(args.start_right_m, args.start_forward_m, args.start_heading_deg)
    score = score_run(objects, read_sheet(args.sheet, start))
    print("\n".join(report_lines(score)))


if __name__ == "__main__":
    main()
