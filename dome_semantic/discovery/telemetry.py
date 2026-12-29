#!/usr/bin/env python3
# telemetry — discovery's log lines: one per decision, one per report period
# Author: Pito Salas and Claude Code
# Version: 5
# Created: 2026-12-21
# Updated: 2026-12-29
# Open Source Under MIT license
"""The text `discovery_node` logs, built from counts and the pipeline; no ROS.

- `decision_line`: one decision of the catalogue, H1 or the map, with
  where the object is and its counts.
- `naming_line`: what came of asking for one object's name.
- `verdicts_line`: the object classifier's verdicts on one image's
  candidates; logged at debug level, the counts being in `report_line`.
- `report_line`: one summary of a report period: frames in, used, and why
  the rest were not; key scans; maps; placements; decisions; timings; what
  is held; the catalogue's size by status.
"""

from collections import Counter

from dome_semantic.discovery import see_through
from dome_semantic.discovery.label_free_discovery_pipeline import (
    LabelFreeDiscoveryPipeline,
)
from dome_semantic.discovery.naming import NamingResult
from dome_semantic.discovery.object_filter import VERDICT_KINDS, Verdict
from dome_semantic.discovery.objects import Decision, TrackedObject


def decision_line(decision: Decision, tracked: TrackedObject | None) -> str:
    """One decision and, if the object still exists, where it is and its counts."""
    line = f"decision: {decision.kind} #{decision.object_id}"
    if decision.other_id is not None:
        line += f" took in #{decision.other_id}"
    if tracked is None:
        return f"{line} (since joined into another)"
    x_m, y_m = tracked.xy_m
    return (
        f"{line} at ({x_m:.2f}, {y_m:.2f}) size={tracked.size_m:.2f} m "
        f"sightings={len(tracked.sightings)} viewpoints={tracked.viewpoint_count} "
        f"hits/misses={tracked.hit_frames}/{tracked.miss_frames}"
    )


def naming_line(result: NamingResult) -> str:
    if result.naming is None:
        return f"naming: #{result.object_id} got no name: {result.error}"
    return (
        f"naming: #{result.object_id} is {result.naming.name!r}: "
        f"{result.naming.description}"
    )


def verdicts_line(verdicts: list[Verdict]) -> str:
    """Each candidate of one image: its verdict, score, and place in
    `base_footprint`."""
    parts = []
    for verdict in verdicts:
        score = "" if verdict.score is None else f" {verdict.score:.2f}"
        parts.append(f"{verdict.kind}{score} at ({verdict.x_m:.2f}, {verdict.y_m:.2f})")
    return f"judged: {'; '.join(parts)}"


def judged_counts(counts: Counter) -> str:
    """The period's verdicts by kind; empty when nothing was judged."""
    if not any(counts[f"judged_{kind}"] for kind in VERDICT_KINDS):
        return ""
    by_kind = " ".join(f"{kind}={counts[f'judged_{kind}']}" for kind in VERDICT_KINDS)
    return f"judged {by_kind} | "


DECISION_KINDS = (
    "new",
    "joined",
    "promoted",
    "dropped",
    "restored",
    "wall",
    "unknown",
    "cleared",
)


def report_line(
    counts: Counter, timings_ms: dict, pipeline: LabelFreeDiscoveryPipeline | None
) -> str:
    """One summary of a report period: what came in, what was used, what is held,
    and the catalogue. Counts are for the period; held and objects are now."""
    frames = (
        f"frames in={counts['frame_in']} used={counts['frame_used']} "
        f"thinned={counts['frame_thinned']} no_chain={counts['frame_no_chain']} "
        f"no_info={counts['frame_no_info']} no_tf={counts['frame_no_tf']} "
        f"no_colour={counts['frame_no_colour']}"
    )
    scans = (
        f"scans in={counts['scan_in']} added={counts['scan_added']} "
        f"no_tf={counts['scan_no_tf']} stale={counts['scan_stale']}"
    )
    placed = (
        f"placed key={counts['place_key']} idle={counts['place_idle']} "
        f"sightings={counts['placed_sightings']} views={counts['placed_views']}"
    )
    times = " ".join(
        f"{name}_ms={max(values):.0f}/{sum(values) / len(values):.0f}"
        for name, values in sorted(timings_ms.items())
    )
    decided = " ".join(
        f"{kind}={counts[f'decision_{kind}']}" for kind in DECISION_KINDS
    )
    line = (
        f"{frames} | proposed={counts['proposed']} | {judged_counts(counts)}{scans} | "
        f"maps={counts['map_in']} | {placed} | "
        f"decisions {decided} | markers={counts['markers']} | "
        f"max/mean {times or 'none'}"
    )
    if pipeline is None:
        return f"{line} | no pipeline yet"
    objects = pipeline.objects
    promoted = sum(tracked.is_promoted for tracked in objects)
    dropped = sum(
        see_through.is_dropped(tracked.hit_frames, tracked.miss_frames)
        for tracked in objects
    )
    ruled_out = Counter(tracked.structure for tracked in objects)
    return (
        f"{line} | held sightings={len(pipeline.held_sightings)} "
        f"views={len(pipeline.held_views)} | objects={len(objects)} "
        f"promoted={promoted} dropped={dropped} wall={ruled_out['wall']} "
        f"unknown={ruled_out['unknown']}"
    )
