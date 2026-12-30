#!/usr/bin/env python3
# test_model_service — the robot's model client against a fake model server
# Author: Pito Salas and Claude Code
# Version: 4
# Created: 2026-12-21
# Updated: 2026-12-30
# Open Source Under MIT license
"""The client and the server's HTTP layer, with fake models, on localhost.

No Mac and no network: `server.make_server` serves `FakeModels` on a free
local port. Covers the requests and replies of every endpoint, error
replies, timeouts, and the client counting a silent Mac as absent.
"""

import socket
import threading
import time

import numpy as np
import pytest

from dome_semantic.model_service import server, wire
from dome_semantic.model_service.client import (
    ModelClient,
    ModelServerError,
    ModelServerUnavailable,
)

JPEG = b"\xff\xd8 not really a picture \xff\xd9"
MASK = np.array([[True, False, True], [False, True, True]])
OUTLINE = wire.Outline(box_px=(10, 20, 13, 22), area_px=4, score=0.9, mask=MASK)
NAMING = wire.Naming("can", "A red can.", is_one_object=True, raw_text="{...}")


class FakeModels:
    """Records what it was given; `release` held unset makes segment hang."""

    def __init__(self):
        self.names = {"segment": "fake"}
        self.calls: list[tuple] = []
        self.release = threading.Event()
        self.release.set()
        self.failure: Exception | None = None

    def segment(self, jpeg):
        self.calls.append(("segment", jpeg))
        self.release.wait()
        if self.failure is not None:
            raise self.failure
        return [OUTLINE]

    def describe(self, jpeg, boxes):
        self.calls.append(("describe", jpeg, boxes))
        return [[float(len(boxes)), 0.0]] * max(1, len(boxes))

    def nearest_words(self, embeddings, words, top_k):
        self.calls.append(("nearest_words", embeddings, words, top_k))
        return [[wire.WordMatch(words[0], 0.5)] for _ in embeddings]

    def name(self, jpeg, box, size_m, second_jpeg):
        self.calls.append(("name", jpeg, box, size_m, second_jpeg))
        return NAMING


class FakeClock:
    def __init__(self):
        self.now_s = 100.0

    def __call__(self) -> float:
        return self.now_s


@pytest.fixture
def models():
    fake = FakeModels()
    yield fake
    fake.release.set()


@pytest.fixture
def url(models):
    http_server = server.make_server(models, "127.0.0.1", 0)
    thread = threading.Thread(target=http_server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{http_server.server_address[1]}"
    models.release.set()
    http_server.shutdown()
    http_server.server_close()


def closed_port_url() -> str:
    """A localhost URL nothing listens on."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def test_mask_survives_packing_when_not_a_multiple_of_eight():
    unpacked = wire.outline_from_json(wire.outline_to_json(OUTLINE))
    assert unpacked.box_px == OUTLINE.box_px
    assert np.array_equal(unpacked.mask, MASK)


def test_health_names_the_models(url):
    assert ModelClient(url).health() == {"segment": "fake"}


def test_segment_sends_the_jpeg_and_returns_outlines(url, models):
    reply = ModelClient(url).segment(JPEG)
    assert models.calls == [("segment", JPEG)]
    [outline] = reply.value
    assert outline.box_px == (10, 20, 13, 22)
    assert np.array_equal(outline.mask, MASK)
    assert 0.0 <= reply.server_s <= reply.round_trip_s


def test_describe_sends_boxes(url, models):
    reply = ModelClient(url).describe(JPEG, [(0, 0, 4, 4), (1, 2, 3, 5)])
    assert models.calls == [("describe", JPEG, [(0, 0, 4, 4), (1, 2, 3, 5)])]
    assert reply.value == [[2.0, 0.0], [2.0, 0.0]]


def test_describe_with_no_boxes_asks_for_the_whole_frame(url, models):
    ModelClient(url).describe(JPEG, [])
    assert models.calls == [("describe", JPEG, [])]


def test_nearest_words_round_trip(url, models):
    reply = ModelClient(url).nearest_words([[1.0, 0.0]], ["can", "cup"], 2)
    assert models.calls == [("nearest_words", [[1.0, 0.0]], ["can", "cup"], 2)]
    assert reply.value == [[wire.WordMatch("can", 0.5)]]


def test_name_sends_box_and_size(url, models):
    reply = ModelClient(url).name(JPEG, (1, 2, 30, 40), (0.07, 0.07, 0.12))
    assert models.calls == [("name", JPEG, (1, 2, 30, 40), (0.07, 0.07, 0.12), None)]
    assert reply.value == NAMING


def test_name_sends_a_second_view_when_given(url, models):
    ModelClient(url).name(JPEG, (1, 2, 30, 40), (0.07, 0.07, 0.12), b"second view")
    [(_, _, _, _, second_jpeg)] = models.calls
    assert second_jpeg == b"second view"


def test_unreadable_request_is_an_error_but_the_mac_stays_available(url, models):
    client = ModelClient(url)
    with pytest.raises(ModelServerError) as caught:
        client.describe(JPEG, [(5, 5, 5, 5)])
    assert not isinstance(caught.value, ModelServerUnavailable)
    assert client.is_available
    assert models.calls == []


def test_failing_model_is_an_error_but_the_mac_stays_available(url, models):
    models.failure = RuntimeError("out of GPU memory")
    client = ModelClient(url)
    with pytest.raises(ModelServerError) as caught:
        client.segment(JPEG)
    assert not isinstance(caught.value, ModelServerUnavailable)
    assert client.is_available


def test_fault_that_is_not_a_model_failure_gets_no_reply_and_serving_goes_on(
    url, models
):
    models.failure = AttributeError("a fault in the package, not a model failing")
    with pytest.raises(ModelServerUnavailable):
        ModelClient(url).segment(JPEG)
    models.failure = None
    assert len(ModelClient(url).segment(JPEG).value) == 1


def test_mac_not_listening_counts_it_absent():
    client = ModelClient(closed_port_url(), timeout_s=1.0)
    with pytest.raises(ModelServerUnavailable):
        client.segment(JPEG)
    assert not client.is_available


def test_slow_mac_times_out_within_the_timeout(url, models):
    models.release.clear()
    client = ModelClient(url, timeout_s=0.2)
    start_s = time.monotonic()
    with pytest.raises(ModelServerUnavailable):
        client.segment(JPEG)
    assert time.monotonic() - start_s < 1.0
    assert not client.is_available


def test_absent_mac_is_not_asked_again_until_retry_time(url, models):
    clock = FakeClock()
    models.release.clear()
    client = ModelClient(url, timeout_s=0.2, retry_after_s=30.0, clock=clock)
    with pytest.raises(ModelServerUnavailable):
        client.segment(JPEG)
    models.release.set()

    clock.now_s += 29.0
    start_s = time.monotonic()
    with pytest.raises(ModelServerUnavailable):
        client.segment(JPEG)
    assert time.monotonic() - start_s < 0.05
    assert len(models.calls) == 1

    clock.now_s += 1.0
    assert client.segment(JPEG).value[0].box_px == OUTLINE.box_px
    assert len(models.calls) == 2
    assert client.is_available
