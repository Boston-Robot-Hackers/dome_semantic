#!/usr/bin/env python3
# naming — asks the model server for a name for each promoted object
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-22
# Updated: 2026-12-22
# Open Source Under MIT license
"""One name per promoted object, from its best crop. No ROS.

`ObjectNamer.update` is called often, from one thread. It collects the
answers that have come and asks for the next names; the requests themselves
run one at a time on a worker thread, so it never waits.

The best crop is the sharpest of those whose height and width agree with the
object's usual ones: a stray floor reading grouped with a can gave a picture
of the floor, and a sliver of a box a picture of its edge. A name, once given, is kept for the run.

- The server does not answer: the object is asked about again once the
  client counts the server as back.
- The server answers with an error: that crop is not sent again. A better
  crop of the same object is.
"""

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

from dome_semantic.discovery.crops import ObjectCrop
from dome_semantic.discovery.live_chain import status_of
from dome_semantic.discovery.objects import TrackedObject
from dome_semantic.model_service.client import (
    ModelClient,
    ModelServerError,
    ModelServerUnavailable,
)
from dome_semantic.model_service.wire import Naming

# A crop counts when its height and width are within this share of the usual.
SIZE_SLACK = 0.3


@dataclass(frozen=True)
class NamingResult:
    """What came of one request: a naming, or the error in its place."""

    object_id: int
    naming: Naming | None
    error: ModelServerError | None


def agrees(value_m: float, usual_m: float) -> bool:
    return abs(value_m - usual_m) <= SIZE_SLACK * usual_m


def best_crop(tracked: TrackedObject) -> ObjectCrop | None:
    """The crop to send, or None. The usual width is the median over the crops."""
    pictured = [each for each in tracked.sightings if each.crop is not None]
    if not pictured:
        return None
    usual_width_m = float(np.median([each.crop.width_m for each in pictured]))
    usable = [
        each.crop
        for each in pictured
        if agrees(each.height_m, tracked.height_m)
        and agrees(each.crop.width_m, usual_width_m)
    ]
    return max(usable, key=lambda crop: crop.sharpness, default=None)


class ObjectNamer:
    def __init__(self, client: ModelClient):
        self.client = client
        self.names: dict[int, Naming] = {}
        # Per object, the crop the server answered with an error.
        self.refused: dict[int, ObjectCrop] = {}
        self.pending: dict[int, tuple[ObjectCrop, Future]] = {}
        self.worker = ThreadPoolExecutor(max_workers=1)

    def update(self, objects: list[TrackedObject]) -> list[NamingResult]:
        """Collect what has come, then ask about promoted objects with no name.
        Out: what came since the last call."""
        results = self.collect()
        if not self.client.is_available:
            return results
        for tracked in objects:
            object_id = tracked.object_id
            if object_id in self.names or object_id in self.pending:
                continue
            if status_of(tracked) != "promoted":
                continue
            crop = best_crop(tracked)
            if crop is None or crop is self.refused.get(object_id):
                continue
            size_m = (tracked.size_m, tracked.size_m, tracked.height_m)
            box = (0, 0, crop.width_px, crop.height_px)
            request = self.worker.submit(self.client.name, crop.jpeg, box, size_m)
            self.pending[object_id] = (crop, request)
        return results

    def collect(self) -> list[NamingResult]:
        """Take the finished requests off the pending list, and keep the names."""
        results = []
        done = [key for key, (_, request) in self.pending.items() if request.done()]
        for object_id in done:
            crop, request = self.pending.pop(object_id)
            try:
                naming = request.result().value
            except ModelServerError as error:
                if not isinstance(error, ModelServerUnavailable):
                    self.refused[object_id] = crop
                results.append(NamingResult(object_id, None, error))
                continue
            self.names[object_id] = naming
            results.append(NamingResult(object_id, naming, None))
        return results

    def close(self) -> None:
        """Drop what has not been sent yet; a request on its way finishes."""
        self.worker.shutdown(wait=False, cancel_futures=True)
