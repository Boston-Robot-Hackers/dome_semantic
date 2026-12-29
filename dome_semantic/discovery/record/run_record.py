#!/usr/bin/env python3
# run_record — what a discovery run leaves on disk, to be scored afterwards
# Author: Pito Salas and Claude Code
# Version: 5
# Created: 2026-12-23
# Updated: 2026-12-29
# Open Source Under MIT license
"""A run's folder: the object list, and every crop sent for a name. No ROS.

- `objects.json`: `{"objects": [...]}`, one record per object as it stood at
  the last save (`object_record`). Written whole each time.
- `crops/<request>-<object id>.jpg`: each crop sent, in the order answered;
  a second view sent with it is `...-second.jpg`.
- `names.jsonl`: one line per answer: the request's number, the object, the
  crop's file (`crop`), the second view's or "" (`second_crop`), and the name
  and description or the error.
- `candidates.jsonl`: with the object filter or the choice of views on, one
  line per candidate judged: its image's stamp, where it is in
  `base_footprint`, the verdict and the score. `objects.json` then also has
  `candidate_counts`: all of them, and how many of each verdict.

`scoring` reads `objects.json`; the crops are for a person, to see why a
name came out as it did.
"""

import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from dome_semantic.discovery.catalogue.objects import TrackedObject
from dome_semantic.discovery.catalogue.status import status_of
from dome_semantic.discovery.frame.object_filter import Verdict
from dome_semantic.discovery.naming.naming import NamingResult
from dome_semantic.model_service.wire import Naming


def object_record(tracked: TrackedObject, naming: Naming | None) -> dict:
    """One object as kept in `objects.json`; positions in `map`, metres."""
    x_m, y_m = map(float, tracked.xy_m)
    return {
        "object_id": tracked.object_id,
        "status": status_of(tracked),
        "x_m": x_m,
        "y_m": y_m,
        "size_m": tracked.size_m,
        "height_m": tracked.height_m,
        "sighting_count": len(tracked.sightings),
        "viewpoint_count": tracked.viewpoint_count,
        "hit_frames": tracked.hit_frames,
        "miss_frames": tracked.miss_frames,
        "name": naming.name if naming else "",
        "description": naming.description if naming else "",
    }


class RunRecord:
    def __init__(self, folder: Path):
        self.folder = folder
        self.request_count = 0
        self.candidate_counts: Counter = Counter()
        (folder / "crops").mkdir(parents=True, exist_ok=True)

    def save_naming(self, result: NamingResult) -> None:
        """Keep the crops that were sent and what came back for them."""
        self.request_count += 1
        stem = f"crops/{self.request_count:04d}-{result.object_id}"
        crop_files = [f"{stem}.jpg", f"{stem}-second.jpg"][: len(result.views)]
        for crop_file, crop in zip(crop_files, result.views, strict=True):
            (self.folder / crop_file).write_bytes(crop.jpeg)
        answer = {
            "request": self.request_count,
            "object_id": result.object_id,
            "crop": crop_files[0],
            "second_crop": crop_files[1] if len(crop_files) > 1 else "",
            "name": result.naming.name if result.naming else "",
            "description": result.naming.description if result.naming else "",
            "error": str(result.error) if result.error else "",
        }
        with (self.folder / "names.jsonl").open("a") as names:
            names.write(json.dumps(answer) + "\n")

    def save_verdicts(self, verdicts: list[Verdict]) -> None:
        """Keep each candidate's verdict, and count them."""
        with (self.folder / "candidates.jsonl").open("a") as candidates:
            for verdict in verdicts:
                candidates.write(json.dumps(asdict(verdict)) + "\n")
                self.candidate_counts["candidates"] += 1
                self.candidate_counts[verdict.kind] += 1

    def save_objects(
        self, objects: list[TrackedObject], names: dict[int, Naming]
    ) -> None:
        records = [
            object_record(tracked, names.get(tracked.object_id)) for tracked in objects
        ]
        content: dict = {"objects": records}
        if self.candidate_counts:
            content["candidate_counts"] = dict(self.candidate_counts)
        (self.folder / "objects.json").write_text(json.dumps(content, indent=1))
