#!/usr/bin/env python3
# test_discovery_scoring — a run's object list scored against an answer sheet
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-30
# Updated: 2026-12-30
# Open Source Under MIT license
"""`scoring`: where the sheet's rows land on the map, which row gets which
object, what each row's outcome is, and how a name is judged.

Two limits of the scorer are recorded here as it behaves today, not as
wanted: the match radius is a hard edge, and rows claim nearest first,
which can leave a row without an object that another pairing would have
given it.
"""

import math

import pytest

from dome_semantic.discovery.record.scoring import (
    MATCH_RADIUS_M,
    StartPose,
    read_sheet,
    report_lines,
    score_run,
)

HEADER = "label,right_m,forward_m,kind,radius_m,right_names,acceptable_names\n"


def sheet_of(tmp_path, lines: list[str], start: StartPose | None = None):
    path = tmp_path / "sheet.csv"
    path.write_text(HEADER + "\n".join(lines) + "\n")
    return read_sheet(path, start or StartPose())


def found(object_id: int, x_m: float, y_m: float, status="promoted", name="") -> dict:
    return {
        "object_id": object_id,
        "status": status,
        "x_m": x_m,
        "y_m": y_m,
        "size_m": 0.1,
        "name": name,
    }


def outcomes(score) -> list[str]:
    return [each.outcome for each in score.rows]


def test_sheet_right_is_map_minus_y_and_forward_is_map_x(tmp_path):
    [row] = sheet_of(tmp_path, ["can,1,2,listed,,can,"])
    assert row.map_xy_m == pytest.approx((2.0, -1.0))
    assert row.radius_m == MATCH_RADIUS_M


def test_start_pose_shifts_and_turns_the_sheet(tmp_path):
    # The robot started 1 m forward of the sheet's origin, and the sheet's
    # forward is a quarter turn to the robot's left.
    start = StartPose(right_m=0.0, forward_m=1.0, heading_deg=90.0)
    [row] = sheet_of(tmp_path, ["can,0,3,listed,,can,"], start)
    assert row.map_xy_m == pytest.approx((0.0, 2.0))


def test_names_are_split_on_bars_and_lower_cased(tmp_path):
    [row] = sheet_of(tmp_path, ["can,0,1,listed,,Can| Soda Can ,Tin"])
    assert row.right_names == {"can", "soda can"}
    assert row.acceptable_names == {"tin"}


def test_unknown_kind_is_refused(tmp_path):
    with pytest.raises(ValueError, match="furniture"):
        sheet_of(tmp_path, ["sofa,0,1,furniture,,sofa,"])


def test_each_outcome_by_what_stands_at_the_row(tmp_path):
    sheet = sheet_of(
        tmp_path,
        [
            "kept thing,0,1,listed,,can,",
            "dropped thing,0,2,listed,,can,",
            "candidate thing,0,3,listed,,can,",
            "wall thing,0,4,listed,,can,",
            "nothing there,0,5,listed,,can,",
        ],
    )
    objects = [
        found(1, 1.0, 0.1),
        found(2, 2.0, 0.1, status="dropped"),
        found(3, 3.0, 0.1, status="candidate"),
        found(4, 4.0, 0.1, status="wall"),
    ]
    score = score_run(objects, sheet)
    assert outcomes(score) == ["kept", "dropped", "candidate", "wall", "none"]
    assert score.rows[0].object_id == 1
    assert score.rows[0].off_by_m == pytest.approx(0.1)
    assert score.rows[4].object_id is None
    assert score.false_objects == []


def test_promoted_object_wins_over_a_nearer_dropped_one(tmp_path):
    sheet = sheet_of(tmp_path, ["can,0,1,listed,,can,"])
    objects = [found(1, 1.02, 0.0, status="dropped"), found(2, 1.2, 0.0)]
    [row] = score_run(objects, sheet).rows
    assert (row.outcome, row.object_id) == ("kept", 2)


def test_two_things_on_one_object_are_kept_and_shared(tmp_path):
    sheet = sheet_of(tmp_path, ["can,1,0,listed,,can,", "brick,0.9,0,listed,,brick,"])
    score = score_run([found(5, 0.0, -1.02)], sheet)
    assert outcomes(score) == ["kept", "shared"]
    assert score.rows[1].object_id == 5


def test_second_promoted_object_at_a_row_is_a_duplicate_not_false(tmp_path):
    sheet = sheet_of(tmp_path, ["can,0,1,listed,,can,"])
    score = score_run([found(1, 1.05, 0.0), found(2, 1.2, 0.0)], sheet)
    assert score.rows[0].kept_ids == (1, 2)
    assert score.false_objects == []
    assert any("DUPLICATES" in line for line in report_lines(score))


def test_promoted_object_at_no_row_is_false_and_others_are_not(tmp_path):
    sheet = sheet_of(tmp_path, ["can,0,1,listed,,can,"])
    objects = [
        found(1, 1.0, 0.0),
        found(2, 3.0, 0.0),
        found(3, 3.5, 0.0, status="dropped"),
        found(4, 4.0, 0.0, status="candidate"),
    ]
    score = score_run(objects, sheet)
    assert [each["object_id"] for each in score.false_objects] == [2]


def test_fixed_row_with_its_own_radius_keeps_an_object_from_being_false(tmp_path):
    sheet = sheet_of(tmp_path, ["sofa,0,2,fixed,0.8,sofa,"])
    score = score_run([found(1, 2.7, 0.0)], sheet)
    assert score.false_objects == []
    lines = report_lines(score)
    # A fixed row is no part of the listed count.
    assert "listed 0: " in lines
    assert "false objects: 0" in lines


def test_name_is_right_acceptable_wrong_or_none_whatever_its_case(tmp_path):
    sheet = sheet_of(
        tmp_path,
        [
            "a,0,1,listed,,can|soda can,tin",
            "b,0,2,listed,,can|soda can,tin",
            "c,0,3,listed,,can|soda can,tin",
            "d,0,4,listed,,can|soda can,tin",
            "e,0,5,listed,,can|soda can,tin",
        ],
    )
    objects = [
        found(1, 1.0, 0.0, name="Soda Can"),
        found(2, 2.0, 0.0, name="tin"),
        found(3, 3.0, 0.0, name="beer can"),
        found(4, 4.0, 0.0, name=""),
        found(5, 5.0, 0.0, status="dropped", name="can"),
    ]
    verdicts = [each.name_verdict for each in score_run(objects, sheet).rows]
    assert verdicts == ["right", "acceptable", "wrong", "none", ""]


def test_report_totals_count_listed_rows_names_and_false_objects(tmp_path):
    sheet = sheet_of(
        tmp_path,
        [
            "a,0,1,listed,,can,",
            "b,0,2,listed,,can,",
            "c,0,3,listed,,can,",
            "post,0,4,fixed,0.3,post,",
        ],
    )
    objects = [
        found(1, 1.0, 0.0, name="can"),
        found(2, 2.0, 0.0, name="lamp"),
        found(3, 4.0, 0.0, name="post"),
        found(4, 8.0, 0.0),
    ]
    totals = report_lines(score_run(objects, sheet))[-3:]
    assert totals == [
        "listed 3: kept 2, none 1",
        "names of kept listed: right 1, wrong 1",
        "false objects: 1",
    ]


def test_radius_is_a_hard_edge_today(tmp_path):
    """Today's behaviour, not a requirement: an object just outside the
    radius is no near miss. The row is missed and the object is false."""
    sheet = sheet_of(tmp_path, ["can,0,1,listed,,can,"])
    inside = score_run([found(1, 1.0 + MATCH_RADIUS_M - 0.01, 0.0)], sheet)
    outside = score_run([found(1, 1.0 + MATCH_RADIUS_M + 0.01, 0.0)], sheet)
    assert (outcomes(inside), len(inside.false_objects)) == (["kept"], 0)
    assert (outcomes(outside), len(outside.false_objects)) == (["none"], 1)


def test_nearest_first_can_leave_a_row_shared_that_need_not_be_today(tmp_path):
    """Today's behaviour, not a requirement. Rows at 0 and 0.30 m forward,
    objects at 0.12 and -0.20 m. The nearest pair gives the object at 0.12 m
    to the first row (0.12 m off), and the second row's only object is gone.
    The other pairing (0.20 m and 0.18 m off) would have kept both."""
    sheet = sheet_of(tmp_path, ["first,0,0,listed,,can,", "second,0,0.3,listed,,can,"])
    near, far = found(1, 0.12, 0.0), found(2, -0.20, 0.0)
    assert math.dist((0.3, 0.0), (far["x_m"], 0.0)) > MATCH_RADIUS_M
    score = score_run([near, far], sheet)
    assert outcomes(score) == ["kept", "shared"]
    assert score.rows[0].kept_ids == (1, 2)
