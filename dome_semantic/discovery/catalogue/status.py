#!/usr/bin/env python3
# status — what a tracked object is taken to be now
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license
"""One answer to "is this object kept?", for every reader of the catalogue:
naming, the run record, the log and the published messages all ask here,
so they always agree."""

from dome_semantic.discovery.catalogue.objects import TrackedObject
from dome_semantic.discovery.catalogue.see_through import is_dropped


def dropped(tracked: TrackedObject) -> bool:
    return is_dropped(tracked.hit_frames, tracked.miss_frames)


def status_of(tracked: TrackedObject) -> str:
    """What an object is taken to be now: the map's verdict first, then H1's,
    then promotion. Out: "wall", "unknown", "dropped", "promoted" or
    "candidate"."""
    if tracked.structure is not None:
        return tracked.structure
    if dropped(tracked):
        return "dropped"
    return "promoted" if tracked.is_promoted else "candidate"
