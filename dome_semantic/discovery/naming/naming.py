#!/usr/bin/env python3
# naming — asks the model server for a name for each promoted object
# Author: Pito Salas and Claude Code
# Version: 7
# Created: 2026-12-22
# Updated: 2026-12-29
# Open Source Under MIT license
"""A name for each promoted object, from one crop or from two views. No ROS.

`ObjectNamer.update` is called often, from one thread. It collects the
answers that have come and asks for the next names; the requests themselves
run one at a time on a worker thread, so it never waits.

Only crops whose height and width agree with the object's usual ones are
used: a stray floor reading grouped with a can gave a picture of the floor,
and a sliver of a box a picture of its edge.

With the object classifier's scores (`by_score`), the views are instead
the two crops scored highest, at `ACCEPT_SCORE` or more and at least
`VIEW_APART_S` apart in time; with one such crop, that one. An object with
none is chosen for as below.

Without scores:

- *One crop:* the sharpest. It is the smallest view of the object, since
  sharpness falls as the object fills more of the picture.
- *Two views:* among the crops at least `SHARP_SHARE` as sharp as the
  sharpest, the one showing the object largest, and the largest taken from
  at least `VIEW_APART_M` away from it. The server shows the model both at
  once. On ten objects of two rooms this named three better and none worse
  than one crop; the larger crop alone named no better.

An object is asked about when promoted, with two views if it has them. One
named from a single crop is asked about once more when it has two views, and
that name replaces the first: at most two requests an object.

- The server does not answer: the object is asked about again once the
  client counts the server as back.
- The server answers with an error: those crops are not sent again. Other
  crops of the same object are.
"""

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

from dome_semantic.discovery.catalogue.objects import Sighting, TrackedObject, agrees
from dome_semantic.discovery.catalogue.status import status_of
from dome_semantic.discovery.frame.crops import ObjectCrop
from dome_semantic.discovery.frame.object_filter import ACCEPT_SCORE
from dome_semantic.model_service.client import (
    ModelClient,
    ModelServerError,
    ModelServerUnavailable,
)
from dome_semantic.model_service.wire import Naming

# A crop this share as sharp as the object's sharpest counts as sharp.
SHARP_SHARE = 0.5
# Two crops are different views when the robot stood this far apart.
VIEW_APART_M = 0.5
# Two crops chosen by score are different views when this far apart in time.
VIEW_APART_S = 1.0

Views = tuple[ObjectCrop, ...]


@dataclass(frozen=True)
class NamingResult:
    """What came of one request: a naming, or the error in its place."""

    object_id: int
    naming: Naming | None
    error: ModelServerError | None
    # The crops that were sent: one, or two views.
    views: Views


def usable_sightings(tracked: TrackedObject) -> list[Sighting]:
    """The sightings whose crop shows the object at its usual height and
    width. The usual width is the median over the crops."""
    pictured = [each for each in tracked.sightings if each.crop is not None]
    if not pictured:
        return []
    usual_width_m = float(np.median([each.crop.width_m for each in pictured]))
    return [
        each
        for each in pictured
        if agrees(each.height_m, tracked.height_m)
        and agrees(each.crop.width_m, usual_width_m)
    ]


def best_crop(tracked: TrackedObject) -> ObjectCrop | None:
    """The one crop to send, or None: the sharpest usable one."""
    crops = [each.crop for each in usable_sightings(tracked)]
    return max(crops, key=lambda crop: crop.sharpness, default=None)


def two_views(tracked: TrackedObject) -> Views | None:
    """Two sharp crops from places apart, each showing the object as large
    as it comes, or None when the object has no such pair."""
    usable = usable_sightings(tracked)
    if not usable:
        return None
    sharp_from = SHARP_SHARE * max(each.crop.sharpness for each in usable)
    sharp = [each for each in usable if each.crop.sharpness >= sharp_from]
    first = max(sharp, key=lambda each: each.crop.object_px)
    apart = [
        each
        for each in sharp
        if np.linalg.norm(each.robot_xy_m - first.robot_xy_m) >= VIEW_APART_M
    ]
    if not apart:
        return None
    second = max(apart, key=lambda each: each.crop.object_px)
    return (first.crop, second.crop)


def highest_scoring(tracked: TrackedObject) -> Views | None:
    """The two usable crops the classifier scores highest, at `ACCEPT_SCORE`
    or more and `VIEW_APART_S` apart; one when there is no second; None when
    no crop qualifies."""
    scored = [
        each
        for each in usable_sightings(tracked)
        if each.crop.score is not None and each.crop.score >= ACCEPT_SCORE
    ]
    if not scored:
        return None
    scored.sort(key=lambda each: each.crop.score, reverse=True)
    first = scored[0]
    for second in scored[1:]:
        if abs(second.stamp_s - first.stamp_s) >= VIEW_APART_S:
            return (first.crop, second.crop)
    return (first.crop,)


def views_to_send(tracked: TrackedObject, by_score: bool = False) -> Views | None:
    """The highest scoring views when `by_score` and any qualifies; else two
    views when the object has them, else its best crop, else None."""
    if by_score and (views := highest_scoring(tracked)) is not None:
        return views
    views = two_views(tracked)
    if views is not None:
        return views
    crop = best_crop(tracked)
    return None if crop is None else (crop,)


class ObjectNamer:
    def __init__(self, client: ModelClient, by_score: bool = False):
        self.client = client
        # Whether views are chosen by the object classifier's score.
        self.by_score = by_score
        self.names: dict[int, Naming] = {}
        # Per object, how many views its name came from.
        self.view_counts: dict[int, int] = {}
        # Per object, the views the server answered with an error.
        self.refused: dict[int, Views] = {}
        self.pending: dict[int, tuple[Views, Future]] = {}
        self.worker = ThreadPoolExecutor(max_workers=1)

    def update(self, objects: list[TrackedObject]) -> list[NamingResult]:
        """Collect what has come, then ask about promoted objects that have
        no name, or a name from one crop and now two views.
        Out: what came since the last call."""
        results = self.collect()
        if not self.client.is_available:
            return results
        for tracked in objects:
            object_id = tracked.object_id
            if object_id in self.pending or status_of(tracked) != "promoted":
                continue
            views = views_to_send(tracked, self.by_score)
            if views is None or views == self.refused.get(object_id):
                continue
            if len(views) <= self.view_counts.get(object_id, 0):
                continue
            size_m = (tracked.size_m, tracked.size_m, tracked.height_m)
            box = (0, 0, views[0].width_px, views[0].height_px)
            second_jpeg = views[1].jpeg if len(views) > 1 else None
            request = self.worker.submit(
                self.client.name, views[0].jpeg, box, size_m, second_jpeg
            )
            self.pending[object_id] = (views, request)
        return results

    def collect(self) -> list[NamingResult]:
        """Take the finished requests off the pending list, and keep the names."""
        results = []
        done = [key for key, (_, request) in self.pending.items() if request.done()]
        for object_id in done:
            views, request = self.pending.pop(object_id)
            try:
                naming = request.result().value
            except ModelServerError as error:
                if not isinstance(error, ModelServerUnavailable):
                    self.refused[object_id] = views
                results.append(NamingResult(object_id, None, error, views))
                continue
            self.names[object_id] = naming
            self.view_counts[object_id] = len(views)
            results.append(NamingResult(object_id, naming, None, views))
        return results

    def close(self) -> None:
        """Drop what has not been sent yet; a request on its way finishes."""
        self.worker.shutdown(wait=False, cancel_futures=True)
