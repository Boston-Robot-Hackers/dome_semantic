#!/usr/bin/env python3
# test_object_filter — tiles, verdicts, and the classifier's ONNX file (F43)
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license
"""What the classifier is shown of a candidate, which candidates it judges
and what is said of each, and that the shipped file loads and scores. Made-up
pictures; the classifier's accuracy is a measurement and is not tested."""

import io
import sys

import numpy as np
import pytest
from PIL import Image

from dome_semantic.discovery.frame.crops import ColourFrame
from dome_semantic.discovery.frame.object_filter import (
    ACCEPTED,
    NO_COLOUR,
    NOT_SHOWN,
    REJECTED,
    SHIPPED_MODEL,
    ClassifierUnavailable,
    ObjectFilter,
    load_judge,
)
from dome_semantic.discovery.frame.proposer import Candidate, Cluster, Intrinsics
from dome_semantic.discovery.frame.tiles import (
    GREY,
    INPUT_PX,
    ColourMapping,
    Outline,
    colour_mapping,
    is_shown,
    outline_of,
    tile_of,
)

DEPTH_LENS = Intrinsics(fx_px=457.7, fy_px=457.7, cx_px=320.0, cy_px=180.0)
DEPTH_SHAPE = (360, 640)
# 512 px square: narrower than the depth image, which it sees from about
# column 140 to 500.
COLOUR_LENS = Intrinsics(fx_px=650.0, fy_px=650.0, cx_px=256.0, cy_px=256.0)
COLOUR_SHAPE = (512, 512, 3)
RED, GREEN, BLUE = (255, 0, 0), (0, 255, 0), (0, 0, 255)

# (rows, cols) of depth-image patches.
CENTRE = (slice(150, 210), slice(300, 340))
BESIDE = (slice(150, 210), slice(400, 440))
OUTSIDE_COLOUR = (slice(150, 210), slice(70, 110))


def depth_with(*patches, z_mm: int = 1000) -> np.ndarray:
    depth_mm = np.zeros(DEPTH_SHAPE, dtype=np.uint16)
    for patch in patches:
        depth_mm[patch] = z_mm
    return depth_mm


def cluster_of(mask: np.ndarray) -> Cluster:
    rows, cols = np.nonzero(mask)
    return Cluster(Candidate(1.0, 0.0, 1.0, 0.1, 0.1, 0.1, len(rows)), rows, cols)


def clusters_of(*patches) -> list[Cluster]:
    return [cluster_of(depth_with(patch) > 0) for patch in patches]


def colour_px(depth_patch) -> tuple[slice, slice]:
    """The colour pixels on the same rays as a depth patch."""
    rows, cols = depth_patch
    scale = COLOUR_LENS.fx_px / DEPTH_LENS.fx_px
    return tuple(
        slice(
            max(round(centre + scale * (part.start - depth_centre)), 0),
            max(round(centre + scale * (part.stop - depth_centre)), 0),
        )
        for part, centre, depth_centre in (
            (rows, COLOUR_LENS.cy_px, DEPTH_LENS.cy_px),
            (cols, COLOUR_LENS.cx_px, DEPTH_LENS.cx_px),
        )
    )


def picture(background: tuple[int, int, int], *painted) -> np.ndarray:
    """A colour image with (patch, colour) rectangles on a background."""
    pixels = np.full(COLOUR_SHAPE, background, dtype=np.uint8)
    for patch, colour in painted:
        pixels[patch] = colour
    return pixels


def tile_for(cluster: Cluster, depth_mm: np.ndarray, pixels: np.ndarray) -> np.ndarray:
    mapping = colour_mapping(COLOUR_SHAPE, DEPTH_SHAPE, COLOUR_LENS, DEPTH_LENS)
    return tile_of(pixels, outline_of(cluster, depth_mm, DEPTH_LENS), mapping)


def is_near(pixels: np.ndarray, colour) -> np.ndarray:
    return (np.abs(pixels.astype(int) - colour) < 40).all(axis=-1)


def test_the_colour_images_centre_is_on_the_depth_images_centre():
    mapping = colour_mapping(COLOUR_SHAPE, DEPTH_SHAPE, COLOUR_LENS, DEPTH_LENS)
    assert (mapping.depth_row_of[256], mapping.depth_col_of[256]) == (180, 320)
    # 65 colour px at a focal length of 650 is 45.77 depth px at 457.7.
    assert mapping.depth_col_of[256 + 65] == 366
    assert mapping.depth_row_of[256 - 65] == 134


def test_the_depth_images_sides_are_not_seen_by_the_colour_image():
    mapping = colour_mapping(COLOUR_SHAPE, DEPTH_SHAPE, COLOUR_LENS, DEPTH_LENS)
    assert mapping.is_col_seen[[150, 320, 490]].all()
    assert not mapping.is_col_seen[[0, 130, 510, 639]].any()


@pytest.mark.parametrize(("seen_px", "expected"), [(80, True), (79, False)])
def test_shown_needs_four_fifths_of_the_ring_in_the_colour_image(seen_px, expected):
    ring = np.ones((1, 100), dtype=bool)
    unused = np.zeros(1, dtype=int)
    is_col_seen = np.arange(100) < seen_px
    mapping = ColourMapping(
        unused, unused, unused, unused, np.ones(1, dtype=bool), is_col_seen
    )
    assert is_shown(Outline(0, 0, ring, ring), mapping) == expected


@pytest.mark.parametrize(
    ("patch", "expected"), [(CENTRE, True), (OUTSIDE_COLOUR, False)]
)
def test_a_candidate_beyond_the_colour_images_view_is_not_shown(patch, expected):
    depth_mm = depth_with(patch)
    [cluster] = clusters_of(patch)
    mapping = colour_mapping(COLOUR_SHAPE, DEPTH_SHAPE, COLOUR_LENS, DEPTH_LENS)
    assert is_shown(outline_of(cluster, depth_mm, DEPTH_LENS), mapping) == expected


def test_the_ring_is_a_width_in_the_world_so_narrower_in_pixels_further_off():
    [cluster] = clusters_of(CENTRE)

    def ring_beside_px(z_mm: int) -> int:
        outline = outline_of(cluster, depth_with(CENTRE, z_mm=z_mm), DEPTH_LENS)
        middle_row = 180 - outline.top
        return int(outline.ring[middle_row, 340 - outline.left :].sum())

    # 5 cm is 23 px at 1 m and 11 px at 2 m.
    assert ring_beside_px(1000) == pytest.approx(23, abs=1)
    assert ring_beside_px(2000) == pytest.approx(11, abs=1)


def test_a_tile_shows_the_candidate_and_its_ring_on_grey():
    [cluster] = clusters_of(CENTRE)
    # Blue round the object, green from well beyond the ring outward.
    around = (slice(150 - 30, 210 + 30), slice(300 - 30, 340 + 30))
    pixels = picture(GREEN, (colour_px(around), BLUE), (colour_px(CENTRE), RED))
    tile = tile_for(cluster, depth_with(CENTRE), pixels)
    assert (tile.shape, tile.dtype) == ((INPUT_PX, INPUT_PX, 3), np.uint8)
    assert is_near(tile[INPUT_PX // 2, INPUT_PX // 2], RED)
    assert is_near(tile, BLUE).sum() > 1000
    assert not is_near(tile, GREEN).any()
    for corner in (tile[0, 0], tile[0, -1], tile[-1, 0], tile[-1, -1]):
        assert corner.tolist() == [GREY] * 3


def test_a_hole_in_the_candidates_pixels_is_shown():
    patch = (slice(130, 240), slice(270, 370))
    mask = depth_with(patch) > 0
    # Wider than the ring round a hole's edge could cover.
    mask[155:215, 290:350] = False
    pixels = picture(BLUE, (colour_px((slice(175, 195), slice(310, 330))), RED))
    tile = tile_for(cluster_of(mask), depth_with(patch), pixels)
    assert is_near(tile[INPUT_PX // 2, INPUT_PX // 2], RED)


class FakeJudge:
    """Gives the scores it was made with, and keeps each batch it was given."""

    def __init__(self, *scores: float):
        self.answers = list(scores)
        self.batches: list[np.ndarray] = []

    def scores(self, tiles: np.ndarray) -> np.ndarray:
        self.batches.append(tiles)
        return np.array(self.answers[: len(tiles)], dtype=np.float32)


def colour_frame() -> ColourFrame:
    jpeg = io.BytesIO()
    Image.fromarray(picture(BLUE)).save(jpeg, "JPEG")
    return ColourFrame(jpeg.getvalue(), COLOUR_LENS)


def judge(object_filter: ObjectFilter, patches, colour: ColourFrame | None):
    return object_filter.judge_frame(
        clusters_of(*patches), depth_with(*patches), DEPTH_LENS, colour
    )


@pytest.mark.parametrize(
    ("score", "kind"), [(0.5, ACCEPTED), (0.4999, REJECTED), (1.0, ACCEPTED)]
)
def test_a_score_of_a_half_or_more_is_an_object(score, kind):
    object_filter = ObjectFilter(FakeJudge(score))
    [judgement] = judge(object_filter, [CENTRE], colour_frame())
    assert judgement == (kind, pytest.approx(score))


def test_a_candidate_not_shown_never_reaches_the_judge():
    fake = FakeJudge(0.9, 0.1)
    judgements = judge(
        ObjectFilter(fake), [CENTRE, OUTSIDE_COLOUR, BESIDE], colour_frame()
    )
    assert [kind for kind, _ in judgements] == [ACCEPTED, NOT_SHOWN, REJECTED]
    assert judgements[1][1] is None
    [batch] = fake.batches
    assert (batch.shape, batch.dtype) == ((2, INPUT_PX, INPUT_PX, 3), np.uint8)


@pytest.mark.parametrize(
    ("patches", "colour", "kinds"),
    [
        ([], colour_frame(), []),
        ([OUTSIDE_COLOUR], colour_frame(), [NOT_SHOWN]),
        ([CENTRE, BESIDE], None, [NO_COLOUR, NO_COLOUR]),
    ],
)
def test_the_judge_is_not_called_with_nothing_to_judge(patches, colour, kinds):
    fake = FakeJudge()
    judgements = judge(ObjectFilter(fake), patches, colour)
    assert judgements == [(kind, None) for kind in kinds]
    assert fake.batches == []


def test_load_judge_says_when_the_file_is_missing(tmp_path):
    with pytest.raises(ClassifierUnavailable):
        load_judge(str(tmp_path / "none.onnx"))


def test_load_judge_says_when_onnxruntime_is_missing(monkeypatch):
    # None in sys.modules makes the import raise ImportError.
    monkeypatch.setitem(sys.modules, "dome_semantic.discovery.frame.onnx_judge", None)
    with pytest.raises(ClassifierUnavailable):
        load_judge("")


@pytest.fixture(scope="module")
def shipped_judge():
    pytest.importorskip("onnxruntime")
    assert SHIPPED_MODEL.is_file()
    return load_judge("")


def test_the_shipped_classifier_scores_a_batch_of_tiles(shipped_judge):
    rng = np.random.default_rng(1)
    tiles = rng.integers(0, 256, (3, INPUT_PX, INPUT_PX, 3), dtype=np.uint8)
    scores = shipped_judge.scores(tiles)
    assert scores.shape == (3,)
    assert ((scores >= 0) & (scores <= 1)).all()
    # Each tile's score is its own, whatever else is in the batch.
    np.testing.assert_allclose(shipped_judge.scores(tiles[1:2]), scores[1:2], atol=1e-5)


def test_the_shipped_classifier_takes_an_empty_batch(shipped_judge):
    tiles = np.zeros((0, INPUT_PX, INPUT_PX, 3), dtype=np.uint8)
    assert shipped_judge.scores(tiles).shape == (0,)
