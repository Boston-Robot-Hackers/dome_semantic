#!/usr/bin/env python3
# test_discovery_naming — crops of candidates, and asking for their names
# Author: Pito Salas and Claude Code
# Version: 5
# Created: 2026-12-22
# Updated: 2026-12-29
# Open Source Under MIT license
"""What is cut out of the colour picture, which crop is sent, and what
happens to an object when the model server answers, fails or is absent.
No server, no internet, no real picture."""

import io
from concurrent.futures import wait
from dataclasses import replace

import numpy as np
import pytest
from PIL import Image

from dome_semantic.discovery.catalogue.objects import Sighting, TrackedObject
from dome_semantic.discovery.catalogue.placement import KeyScan, planar_matrix
from dome_semantic.discovery.frame.crops import (
    MIN_CROP_PX,
    ColourFrame,
    ObjectCrop,
    crop_candidates,
)
from dome_semantic.discovery.frame.proposer import Candidate, Intrinsics
from dome_semantic.discovery.naming.naming import (
    ObjectNamer,
    best_crop,
    highest_scoring,
    two_views,
    views_to_send,
)
from dome_semantic.discovery.pipeline import (
    LabelFreeDiscoveryPipeline,
    LiveTuning,
)
from dome_semantic.model_service.client import (
    ModelServerError,
    ModelServerUnavailable,
    Reply,
)
from dome_semantic.model_service.wire import Naming

SIDE_PX = 512
LENS = Intrinsics(fx_px=650.0, fy_px=650.0, cx_px=256.0, cy_px=256.0)
# Level, 0.25 m up: optical (x right, y down, z ahead) in base (x ahead, y left).
CAMERA_IN_BASE = np.array(
    [[0.0, 0.0, 1.0, 0.0], [-1.0, 0.0, 0.0, 0.0], [0.0, -1.0, 0.0, 0.25], [0, 0, 0, 1]]
)


def candidate(x_m: float, y_m: float, size_m: float = 0.1) -> Candidate:
    return Candidate(x_m, y_m, float(np.hypot(x_m, y_m)), size_m, size_m, 0.1, 500)


def colour_frame(red_px: tuple[int, int, int, int] | None = None) -> ColourFrame:
    """A blue picture, with a red patch at (left, top, right, bottom)."""
    picture = Image.new("RGB", (SIDE_PX, SIDE_PX), (0, 0, 255))
    if red_px is not None:
        picture.paste((255, 0, 0), red_px)
    return jpeg_frame(np.asarray(picture))


def jpeg_frame(pixels: np.ndarray) -> ColourFrame:
    jpeg = io.BytesIO()
    Image.fromarray(pixels).save(jpeg, "JPEG", quality=95)
    return ColourFrame(jpeg.getvalue(), LENS)


def test_the_crop_is_centred_on_the_candidate():
    # 1.3 m ahead and 0.2 m right: column 256 + 650 * 0.2 / 1.3 = 356. Its
    # middle is 0.2 m below the lens: row 356 too.
    frame = colour_frame((346, 346, 366, 366))
    [crop] = crop_candidates([candidate(1.3, -0.2)], frame, CAMERA_IN_BASE)
    pixels = np.asarray(Image.open(io.BytesIO(crop.jpeg)))
    assert pixels.shape[:2] == (crop.height_px, crop.width_px)
    rows, cols = np.nonzero(pixels[..., 0] > 128)
    assert rows.mean() == pytest.approx(crop.height_px / 2, abs=6)
    assert cols.mean() == pytest.approx(crop.width_px / 2, abs=6)


def test_the_crop_is_tight_around_the_measured_width():
    # 10 cm at 1.3 m is about 50 px; a cylinder with slack gave over 170.
    [crop] = crop_candidates([candidate(1.3, 0.0)], colour_frame(), CAMERA_IN_BASE)
    assert 50 < crop.width_px < 130


def test_sharpness_ignores_the_background():
    noisy = np.random.default_rng(1).integers(0, 255, (512, 512, 3), dtype=np.uint8)
    plain = noisy.copy()
    plain[300:420, 200:312] = 128
    noisy_crop, plain_crop = (
        crop_candidates([candidate(1.3, 0.0)], jpeg_frame(pixels), CAMERA_IN_BASE)[0]
        for pixels in (noisy, plain)
    )
    assert plain_crop.sharpness < noisy_crop.sharpness / 10


@pytest.mark.parametrize(
    "unseen",
    [
        candidate(1.0, 0.6),  # beyond the colour picture's side
        candidate(0.05, 0.0),  # at the lens
    ],
)
def test_a_candidate_not_whole_in_the_picture_has_no_crop(unseen):
    crops = crop_candidates(
        [unseen, candidate(1.5, 0.0)], colour_frame(), CAMERA_IN_BASE
    )
    assert crops[0] is None
    assert crops[1].width_px >= MIN_CROP_PX


def test_the_chain_keeps_each_sightings_crop():
    pipeline = LabelFreeDiscoveryPipeline(0.0, CAMERA_IN_BASE, LiveTuning())
    depth_mm = np.zeros((360, 640), dtype=np.uint16)
    # A patch 1 m ahead, right of the depth lens's axis and reaching the floor.
    depth_mm[190:300, 330:370] = 1000
    depth_lens = Intrinsics(457.7, 457.7, 320.0, 180.0)
    still = (0.0, 0.0, 0.0)
    pose = planar_matrix(*still)
    assert pipeline.add_frame(1.0, pose, depth_mm, depth_lens, colour_frame()) == 1
    assert pipeline.add_frame(2.0, pose, depth_mm, depth_lens) == 1
    pipeline.add_key_scan(KeyScan(3.0, still, still))
    [tracked] = pipeline.objects
    assert [s.crop is not None for s in tracked.sightings] == [True, False]


def crop_of(
    sharpness: float, width_m: float = 0.1, object_px: float = 60.0
) -> ObjectCrop:
    return ObjectCrop(b"jpeg", 120, 120, sharpness, width_m, object_px)


def promoted(object_id: int, crops: list[ObjectCrop | None]) -> TrackedObject:
    tracked = TrackedObject(object_id, is_promoted=True)
    for crop in crops:
        tracked.add(Sighting(1.0, np.zeros(2), np.ones(2), 0.1, 0.12, crop))
    return tracked


def test_best_crop_is_the_sharpest_whose_size_agrees():
    sharper = crop_of(5.0)
    # The very sharp one is a sliver, 2 cm wide.
    tracked = promoted(1, [crop_of(2.0), sharper, crop_of(99.0, 0.02), None])
    # A stray floor reading: very sharp, but 5 cm tall in a 12 cm object.
    tracked.add(Sighting(2.0, np.zeros(2), np.ones(2), 0.1, 0.05, crop_of(99.0)))
    assert best_crop(tracked) is sharper
    assert best_crop(promoted(2, [None])) is None


class FakeClient:
    """Answers every request with `answer`, or raises it if it is an error."""

    def __init__(self, answer):
        self.answer = answer
        self.is_available = True
        self.requests = 0
        self.second_jpegs = []

    def name(self, jpeg, box, size_m, second_jpeg):
        self.requests += 1
        self.second_jpegs.append(second_jpeg)
        if isinstance(self.answer, Exception):
            raise self.answer
        return Reply(self.answer, 0.1, 0.1)


CAN = Naming("can", "A soda can.", None, "")


def ask(namer: ObjectNamer, objects: list[TrackedObject]):
    """One update that asks, and one that collects once the answers are in."""
    namer.update(objects)
    wait([request for _, request in namer.pending.values()], timeout=5)
    return namer.collect()


@pytest.fixture
def namer():
    made = ObjectNamer(FakeClient(CAN))
    yield made
    made.close()


def test_a_promoted_object_is_named_once(namer):
    objects = [promoted(7, [crop_of(1.0)])]
    [result] = ask(namer, objects)
    assert (result.object_id, result.naming) == (7, CAN)
    assert namer.names == {7: CAN}
    objects[0].add(Sighting(3.0, np.zeros(2), np.ones(2), 0.1, 0.12, crop_of(9.0)))
    assert ask(namer, objects) == []
    assert namer.client.requests == 1


def seen_from(robot_x_m: float, crop: ObjectCrop) -> Sighting:
    return Sighting(1.0, np.zeros(2), np.array([robot_x_m, 0.0]), 0.1, 0.12, crop)


def test_two_views_are_the_largest_sharp_crops_from_places_apart():
    small_and_sharpest = crop_of(10.0, object_px=40.0)
    large = crop_of(6.0, object_px=170.0)
    large_from_the_same_place = crop_of(6.0, object_px=160.0)
    far = crop_of(7.0, object_px=90.0)
    largest_but_blurred = crop_of(2.0, object_px=260.0)
    tracked = TrackedObject(1, is_promoted=True)
    for robot_x_m, crop in [
        (0.0, small_and_sharpest),
        (0.0, large),
        (0.2, large_from_the_same_place),
        (1.0, far),
        (1.0, largest_but_blurred),
    ]:
        tracked.add(seen_from(robot_x_m, crop))
    assert two_views(tracked) == (large, far)
    assert best_crop(tracked) is small_and_sharpest


def test_one_place_gives_no_two_views():
    tracked = promoted(1, [crop_of(5.0), crop_of(4.0)])
    assert two_views(tracked) is None


def test_an_object_named_from_one_crop_is_asked_once_more_with_two_views(namer):
    tracked = TrackedObject(7, is_promoted=True)
    tracked.add(seen_from(0.0, crop_of(5.0)))
    ask(namer, [tracked])
    assert namer.client.second_jpegs == [None]
    tracked.add(seen_from(1.0, crop_of(5.0)))
    [result] = ask(namer, [tracked])
    assert len(result.views) == 2
    assert namer.client.second_jpegs[1] is not None
    tracked.add(seen_from(2.0, crop_of(9.0, object_px=200.0)))
    assert ask(namer, [tracked]) == []
    assert namer.client.requests == 2


def test_only_promoted_objects_that_stand_are_sent(namer):
    candidate_only = promoted(1, [crop_of(1.0)])
    candidate_only.is_promoted = False
    on_wall = promoted(2, [crop_of(1.0)])
    on_wall.structure = "wall"
    dropped = promoted(3, [crop_of(1.0)])
    dropped.hit_frames, dropped.miss_frames = 1, 20
    assert ask(namer, [candidate_only, on_wall, dropped, promoted(4, [None])]) == []
    assert namer.client.requests == 0


def test_a_refused_crop_is_not_sent_again_but_a_better_one_is(namer):
    namer.client.answer = ModelServerError("500")
    tracked = promoted(1, [crop_of(1.0)])
    [result] = ask(namer, [tracked])
    assert result.naming is None
    assert result.error is namer.client.answer
    ask(namer, [tracked])
    assert namer.client.requests == 1
    tracked.add(Sighting(3.0, np.zeros(2), np.ones(2), 0.1, 0.12, crop_of(9.0)))
    ask(namer, [tracked])
    assert namer.client.requests == 2


def test_an_absent_server_is_asked_again_when_it_is_back(namer):
    namer.client.answer = ModelServerUnavailable("timed out")
    tracked = promoted(1, [crop_of(1.0)])
    ask(namer, [tracked])
    namer.client.is_available = False
    ask(namer, [tracked])
    assert namer.client.requests == 1
    namer.client.is_available, namer.client.answer = True, CAN
    ask(namer, [tracked])
    assert namer.names == {1: CAN}


def scored_crop(score: float | None, sharpness: float = 1.0) -> ObjectCrop:
    return replace(crop_of(sharpness), score=score)


def seen_at(stamp_s: float, crop: ObjectCrop, height_m: float = 0.12) -> Sighting:
    return Sighting(stamp_s, np.zeros(2), np.ones(2), 0.1, height_m, crop)


def object_seen(*sightings: Sighting) -> TrackedObject:
    tracked = TrackedObject(7, is_promoted=True)
    for sighting in sightings:
        tracked.add(sighting)
    return tracked


def test_the_two_highest_scores_a_second_or_more_apart_are_chosen():
    best, too_soon, apart = scored_crop(0.9), scored_crop(0.8), scored_crop(0.6)
    tracked = object_seen(
        seen_at(10.0, best),
        seen_at(10.5, too_soon),
        seen_at(11.0, apart),
        seen_at(20.0, scored_crop(0.55)),
    )
    assert highest_scoring(tracked) == (best, apart)


@pytest.mark.parametrize(
    ("other_score", "other_stamp_s"), [(0.8, 10.9), (0.49, 20.0), (None, 20.0)]
)
def test_one_scored_view_when_there_is_no_second(other_score, other_stamp_s):
    best = scored_crop(0.9)
    tracked = object_seen(
        seen_at(10.0, best), seen_at(other_stamp_s, scored_crop(other_score))
    )
    assert highest_scoring(tracked) == (best,)


def test_a_high_score_does_not_bring_in_a_crop_of_the_wrong_size():
    fits = scored_crop(0.6)
    tracked = object_seen(
        seen_at(1.0, fits),
        seen_at(2.0, scored_crop(0.6)),
        seen_at(3.0, scored_crop(0.6)),
        seen_at(9.0, scored_crop(0.99), height_m=0.05),
    )
    assert highest_scoring(tracked)[0] is fits


@pytest.mark.parametrize("score", [None, 0.49])
def test_with_no_qualifying_score_the_sharpness_rule_chooses(score):
    sharpest = scored_crop(score, sharpness=5.0)
    tracked = object_seen(
        seen_at(1.0, sharpest), seen_at(5.0, scored_crop(score, sharpness=1.0))
    )
    assert highest_scoring(tracked) is None
    assert views_to_send(tracked, by_score=True) == (sharpest,)


def test_scores_count_only_when_views_are_chosen_by_score():
    sharpest = scored_crop(0.1, sharpness=5.0)
    surest = scored_crop(0.9, sharpness=1.0)
    tracked = object_seen(seen_at(1.0, sharpest), seen_at(5.0, surest))
    assert views_to_send(tracked, by_score=False) == (sharpest,)
    assert views_to_send(tracked, by_score=True) == (surest,)


def test_by_score_an_object_named_from_one_view_is_asked_once_more_with_two(namer):
    namer.by_score = True
    tracked = object_seen(seen_at(1.0, scored_crop(0.9)))
    ask(namer, [tracked])
    assert namer.client.second_jpegs == [None]
    # Too soon after the first to be another view.
    tracked.add(seen_at(1.5, scored_crop(0.95)))
    assert ask(namer, [tracked]) == []
    tracked.add(seen_at(3.0, scored_crop(0.7)))
    [result] = ask(namer, [tracked])
    assert [crop.score for crop in result.views] == [0.95, 0.7]
    tracked.add(seen_at(9.0, scored_crop(0.99)))
    assert ask(namer, [tracked]) == []
    assert namer.client.requests == 2
