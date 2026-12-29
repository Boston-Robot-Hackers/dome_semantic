#!/usr/bin/env python3
# test_discovery_run_record — what a run keeps on disk, and the verdict counts
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license
"""`RunRecord`'s files, and the classifier's verdicts in the report line."""

import json
from collections import Counter

import pytest

from dome_semantic.discovery.frame.crops import ObjectCrop
from dome_semantic.discovery.frame.object_filter import (
    ACCEPTED,
    NOT_SHOWN,
    REJECTED,
    Verdict,
)
from dome_semantic.discovery.naming.naming import NamingResult
from dome_semantic.discovery.record.run_record import RunRecord
from dome_semantic.model_service.wire import Naming
from dome_semantic.ros.telemetry import judged_counts, report_line

VERDICTS = [
    Verdict(1.0, 1.0, 0.2, 1.02, ACCEPTED, 0.75),
    Verdict(1.0, 1.5, -0.2, 1.51, REJECTED, 0.25),
    Verdict(2.0, 1.0, 0.9, 1.35, NOT_SHOWN, None),
]


def json_lines(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def saved_objects(record: RunRecord) -> dict:
    record.save_objects([], {})
    return json.loads((record.folder / "objects.json").read_text())


def test_each_verdict_is_one_line_added_to_candidates_jsonl(tmp_path):
    record = RunRecord(tmp_path)
    record.save_verdicts(VERDICTS[:2])
    record.save_verdicts(VERDICTS[2:])
    lines = json_lines(tmp_path / "candidates.jsonl")
    assert [line["kind"] for line in lines] == [ACCEPTED, REJECTED, NOT_SHOWN]
    assert [line["score"] for line in lines] == [0.75, 0.25, None]
    first = lines[0]
    assert (first["stamp_s"], first["x_m"], first["y_m"], first["range_m"]) == (
        (1.0, 1.0, 0.2, 1.02)
    )


def test_objects_json_counts_the_candidates_by_verdict(tmp_path):
    record = RunRecord(tmp_path)
    record.save_verdicts(VERDICTS + VERDICTS[:1])
    assert saved_objects(record)["candidate_counts"] == {
        "candidates": 4,
        ACCEPTED: 2,
        REJECTED: 1,
        NOT_SHOWN: 1,
    }


def test_a_run_with_no_verdicts_has_no_candidate_counts(tmp_path):
    record = RunRecord(tmp_path)
    assert saved_objects(record) == {"objects": []}
    assert not (tmp_path / "candidates.jsonl").exists()


def crop(jpeg: bytes) -> ObjectCrop:
    return ObjectCrop(jpeg, 100, 100, 1.0, 0.1, 50.0)


@pytest.mark.parametrize("view_count", [1, 2])
def test_each_view_sent_is_kept_and_named_in_names_jsonl(tmp_path, view_count):
    record = RunRecord(tmp_path)
    views = (crop(b"first"), crop(b"second"))[:view_count]
    record.save_naming(NamingResult(7, Naming("can", "A can.", None, ""), None, views))
    [answer] = json_lines(tmp_path / "names.jsonl")
    assert answer["crop"] == "crops/0001-7.jpg"
    assert (tmp_path / answer["crop"]).read_bytes() == b"first"
    second = "crops/0001-7-second.jpg" if view_count == 2 else ""
    assert answer["second_crop"] == second
    assert len(list((tmp_path / "crops").iterdir())) == view_count
    if second:
        assert (tmp_path / second).read_bytes() == b"second"


def test_the_report_carries_the_periods_verdict_counts():
    counts = Counter({f"judged_{ACCEPTED}": 3, f"judged_{REJECTED}": 41})
    line = report_line(counts, {}, None)
    for expected in (f"{ACCEPTED}=3", f"{REJECTED}=41", f"{NOT_SHOWN}=0"):
        assert expected in line


def test_nothing_is_said_of_verdicts_when_nothing_was_judged():
    assert judged_counts(Counter()) == ""
