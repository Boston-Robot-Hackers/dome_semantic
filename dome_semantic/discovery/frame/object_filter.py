#!/usr/bin/env python3
# object_filter — each candidate judged object or not from its own tile
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license
"""Label-free discovery between the proposer and placement (F43). No ROS.

Each candidate of one image gets a verdict:

- `ACCEPTED`: its tile (`tiles`) scored `ACCEPT_SCORE` or more.
- `REJECTED`: it scored less.
- `NOT_SHOWN`: the colour image does not hold enough of it to judge.
- `NO_COLOUR`: no colour image came with the depth image.

When filtering, only an accepted candidate is placed. The classifier itself
is a `Judge`; `load_judge` is the one place it is made, from the file in
`models/` unless another is given.
"""

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from dome_semantic.discovery.frame.proposer import Cluster, Intrinsics
from dome_semantic.discovery.frame.tiles import (
    colour_mapping,
    is_shown,
    outline_of,
    tile_of,
)

# The trained classifier, installed with the package (`setup.py`).
SHIPPED_MODEL = Path(__file__).parent / "models" / "object_or_not.onnx"
ACCEPT_SCORE = 0.5
ACCEPTED = "accepted"
REJECTED = "rejected"
NOT_SHOWN = "not_shown"
NO_COLOUR = "no_colour"
VERDICT_KINDS = (ACCEPTED, REJECTED, NOT_SHOWN, NO_COLOUR)


class Judge(Protocol):
    """A trained object classifier."""

    def scores(self, tiles: np.ndarray) -> np.ndarray:
        """Inputs: (count, 224, 224, 3) uint8 RGB tiles, at least one.
        Outputs: (count,) scores in [0, 1]; higher is more like an object."""
        ...


class ClassifierUnavailable(Exception):
    """There is no classifier to load: the message says what is missing."""


def load_judge(classifier_path: str) -> Judge:
    """Make the classifier.

    Inputs: its ONNX file, or "" for the one shipped with the package.
    Outputs: the judge. Raises `ClassifierUnavailable` when the file or
    `onnxruntime` is missing.
    """
    path = Path(classifier_path).expanduser() if classifier_path else SHIPPED_MODEL
    if not path.is_file():
        raise ClassifierUnavailable(f"no file {path}")
    # Imported here so the package works without onnxruntime.
    try:
        from dome_semantic.discovery.frame.onnx_judge import OnnxJudge
    except ImportError as error:
        raise ClassifierUnavailable(f"cannot import onnxruntime: {error}") from error
    return OnnxJudge(path)


@dataclass(frozen=True)
class Verdict:
    """What was said of one candidate, for the run record and telemetry."""

    stamp_s: float
    # The candidate's centre on the floor, in `base_footprint`.
    x_m: float
    y_m: float
    range_m: float
    kind: str
    # None when the candidate was not judged.
    score: float | None


class ObjectFilter:
    def __init__(self, judge: Judge, is_filtering: bool = True):
        self.judge = judge
        # False: candidates are scored, for naming, and all are placed.
        self.is_filtering = is_filtering
        # Milliseconds spent on the last image judged.
        self.last_ms: dict[str, float] = {}

    def judge_frame(
        self,
        clusters: list[Cluster],
        depth_mm: np.ndarray,
        intrinsics: Intrinsics,
        colour,
    ) -> list[tuple[str, float | None]]:
        """Judge the candidates of one image.

        Inputs: the candidates with their pixels, the depth image and its
        pinhole numbers, and the `ColourFrame` taken with it or None.
        Outputs: (verdict kind, score or None) for each candidate, in order.
        """
        self.last_ms = {}
        if colour is None:
            return [(NO_COLOUR, None)] * len(clusters)
        judgements: list[tuple[str, float | None]] = [(NOT_SHOWN, None)] * len(clusters)
        if not clusters:
            return judgements
        pixels = np.asarray(colour.image)
        started_s = time.monotonic()
        mapping = colour_mapping(
            pixels.shape, depth_mm.shape, colour.intrinsics, intrinsics
        )
        outlines = [outline_of(each, depth_mm, intrinsics) for each in clusters]
        shown = [i for i, each in enumerate(outlines) if is_shown(each, mapping)]
        tiles = [tile_of(pixels, outlines[i], mapping) for i in shown]
        self.last_ms["tiles"] = (time.monotonic() - started_s) * 1000
        if not shown:
            return judgements
        started_s = time.monotonic()
        scores = self.judge.scores(np.stack(tiles))
        self.last_ms["judge"] = (time.monotonic() - started_s) * 1000
        for i, score in zip(shown, scores, strict=True):
            kind = ACCEPTED if score >= ACCEPT_SCORE else REJECTED
            judgements[i] = (kind, float(score))
        return judgements
