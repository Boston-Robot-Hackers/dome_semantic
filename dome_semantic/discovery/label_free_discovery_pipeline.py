#!/usr/bin/env python3
# label_free_discovery_pipeline — the label-free discovery pipeline, fed one frame at a time
# Author: Pito Salas and Claude Code
# Version: 7
# Created: 2026-12-20
# Updated: 2026-12-29
# Open Source Under MIT license
"""Label-free discovery as the robot drives: proposer, placement,
association and H1, in time order. Pure numpy, no ROS; the node feeds it.

- `add_frame`: the proposer runs on the depth picture; its candidates and
  the picture itself are held, with the robot's odometry pose. Given the
  colour picture too, each candidate is cut out of it, for naming.
- With an `ObjectFilter`, each candidate is first judged from the colour
  image (`object_filter`). When it is filtering, only accepted candidates
  are held. The score is kept with the crop. The verdicts wait until
  `take_verdicts`.
- `add_key_scan`: slam kept a scan. Everything held up to it is placed; the
  sightings join the catalogue, it is settled, and then the placed pictures
  vote on every object (H1, approach A of TF39.3).
- `place_if_idle`: slam adds no key scans while the robot stands still, so
  after `idle_s` without one the last correction is held up to the newest
  frame and what waits is placed (TF39.2's open point).

- `set_map`: slam's newest occupancy grid. Every object is judged
  against it, and again after each placement, since an object moves as
  sightings join it and the map grows: one on a wall or in unknown space
  is ruled out (`structure.StructureMap.verdict`), and cleared if a later
  map or position no longer rules it out.

The catalogue's decisions, H1's (an object dropped, or restored when its
hits catch up) and the map's ("wall", "unknown", "cleared") wait in the
catalogue until `take_decisions`.
"""

from dataclasses import dataclass, field, replace

import numpy as np

from dome_semantic.discovery.crops import ColourFrame, ObjectCrop, crop_candidates
from dome_semantic.discovery.object_filter import (
    ACCEPTED,
    ObjectFilter,
    Verdict,
)
from dome_semantic.discovery.objects import (
    AssociationTuning,
    Decision,
    ObjectCatalogue,
    TrackedObject,
)
from dome_semantic.discovery.placement import (
    CorrectionTrack,
    HeldSighting,
    HeldView,
    KeyScan,
    place_ready,
    place_ready_views,
)
from dome_semantic.discovery.proposer import (
    Cluster,
    ProposerTuning,
    propose_clusters,
)
from dome_semantic.discovery.see_through import (
    SeeThroughTuning,
    add_votes,
    is_dropped,
)
from dome_semantic.discovery.structure import StructureMap, StructureTuning


@dataclass(frozen=True)
class LiveTuning:
    proposer: ProposerTuning = field(default_factory=ProposerTuning)
    association: AssociationTuning = field(default_factory=AssociationTuning)
    h1: SeeThroughTuning = field(default_factory=SeeThroughTuning)
    structure: StructureTuning = field(default_factory=StructureTuning)
    # Seconds without a key scan before the last correction is held.
    idle_s: float = 10.0


class LabelFreeDiscoveryPipeline:
    """Every object found so far, kept current frame by frame."""

    def __init__(
        self,
        start_s: float,
        camera_in_base: np.ndarray,
        tuning: LiveTuning,
        object_filter: ObjectFilter | None = None,
    ):
        """Inputs: when the run began (correction zero), the camera's 4x4
        pose in `base_footprint`, the settings, and the object filter, or
        None to hold every candidate unjudged."""
        self.camera_in_base = camera_in_base
        self.tuning = tuning
        self.track = CorrectionTrack(start_s)
        self.catalogue = ObjectCatalogue(tuning.association)
        self.held_sightings: list[HeldSighting] = []
        self.held_views: list[HeldView] = []
        self.structure_map: StructureMap | None = None
        self.object_filter = object_filter
        self.verdicts: list[Verdict] = []

    @property
    def objects(self) -> list[TrackedObject]:
        return self.catalogue.objects

    def add_frame(
        self,
        stamp_s: float,
        base_in_odom: np.ndarray,
        depth_mm: np.ndarray,
        intrinsics,
        colour: ColourFrame | None = None,
    ) -> int:
        """Hold one depth picture and its candidates. Out: how many were
        proposed, whether or not the filter keeps them."""
        clusters = propose_clusters(
            depth_mm, intrinsics, self.camera_in_base, self.tuning.proposer
        )
        judged = self.judge_candidates(stamp_s, clusters, depth_mm, intrinsics, colour)
        found = [cluster.candidate for cluster, _ in judged]
        crops: list[ObjectCrop | None] = [None] * len(found)
        if colour is not None:
            crops = crop_candidates(found, colour, self.camera_in_base)
        for (cluster, score), crop in zip(judged, crops, strict=True):
            candidate = cluster.candidate
            self.held_sightings.append(
                HeldSighting(
                    stamp_s,
                    base_in_odom,
                    np.array([candidate.x_m, candidate.y_m]),
                    candidate.size_m,
                    candidate.height_m,
                    None if crop is None else replace(crop, score=score),
                )
            )
        self.held_views.append(HeldView(stamp_s, base_in_odom, depth_mm, intrinsics))
        return len(clusters)

    def judge_candidates(
        self,
        stamp_s: float,
        clusters: list[Cluster],
        depth_mm: np.ndarray,
        intrinsics,
        colour: ColourFrame | None,
    ) -> list[tuple[Cluster, float | None]]:
        """Judge one image's candidates and keep their verdicts.

        Outputs: the candidates to hold, each with its score or None. With no
        filter, or one that is not filtering, that is all of them.
        """
        if self.object_filter is None:
            return [(cluster, None) for cluster in clusters]
        judgements = self.object_filter.judge_frame(
            clusters, depth_mm, intrinsics, colour
        )
        held = []
        for cluster, (kind, score) in zip(clusters, judgements, strict=True):
            candidate = cluster.candidate
            self.verdicts.append(
                Verdict(
                    stamp_s,
                    float(candidate.x_m),
                    float(candidate.y_m),
                    candidate.range_m,
                    kind,
                    score,
                )
            )
            if kind == ACCEPTED or not self.object_filter.is_filtering:
                held.append((cluster, score))
        return held

    def take_verdicts(self) -> list[Verdict]:
        """The verdicts made since the last call, oldest first."""
        verdicts, self.verdicts = self.verdicts, []
        return verdicts

    def add_key_scan(self, scan: KeyScan) -> None:
        self.track.add(scan)
        self.place_held()

    def place_if_idle(self, now_s: float) -> bool:
        """Hold the last correction if no key scan came for `idle_s`.

        Out: whether anything was placed.
        """
        newest_s = max(
            (item.stamp_s for item in [*self.held_sightings, *self.held_views]),
            default=None,
        )
        is_idle = now_s - self.track.last_stamp_s >= self.tuning.idle_s
        if newest_s is None or not is_idle or newest_s <= self.track.last_stamp_s:
            return False
        self.track.hold(newest_s)
        self.place_held()
        return True

    def set_map(self, structure_map: StructureMap) -> None:
        self.structure_map = structure_map
        self.judge_structure()

    def judge_structure(self) -> None:
        """Rule out, or clear, each object by the map; record each change.

        Judged where the sightings of the object's usual height are: a can
        joined by sightings of what stood 0.2 m away, against the wall, was
        pulled within reach of the wall (`disc3`, the second Fresca can).
        """
        if self.structure_map is None:
            return
        for tracked in self.objects:
            place_xy_m = tracked.usual_height_xy_m(
                self.tuning.association.min_sightings
            )
            verdict = self.structure_map.verdict(place_xy_m, self.tuning.structure)
            if verdict != tracked.structure:
                tracked.structure = verdict
                kind = verdict or "cleared"
                self.catalogue.decisions.append(Decision(kind, tracked.object_id))

    def take_decisions(self) -> list[Decision]:
        """The decisions made since the last call, oldest first."""
        decisions, self.catalogue.decisions = self.catalogue.decisions, []
        return decisions

    def place_held(self) -> None:
        """Place what the track now covers, associate it, then let it vote."""
        # Before the joins too: a join adds the counts, and can flip a verdict.
        was_dropped = {tracked.object_id: dropped(tracked) for tracked in self.objects}
        placed, self.held_sightings = place_ready(self.held_sightings, self.track)
        views, self.held_views = place_ready_views(
            self.held_views, self.track, self.camera_in_base
        )
        for sighting in sorted(placed, key=lambda s: s.stamp_s):
            self.catalogue.add(sighting)
        self.catalogue.settle()
        for view in views:
            add_votes(self.catalogue.objects, view, self.tuning.h1)
        for tracked in self.objects:
            if dropped(tracked) != was_dropped.get(tracked.object_id, False):
                kind = "dropped" if dropped(tracked) else "restored"
                self.catalogue.decisions.append(Decision(kind, tracked.object_id))
        self.judge_structure()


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
