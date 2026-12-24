#!/usr/bin/env python3
# test_roboflow_models — the Roboflow models against a fake Roboflow
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-22
# Updated: 2026-12-23
# Open Source Under MIT license
"""`RoboflowModels` talking to a fake Roboflow on localhost.

No internet, no key, no real picture. Covers what is sent (the crop only,
the key), what is made of the replies, and Roboflow failing, as seen
through the model server by the robot's client.
"""

import base64
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest
from PIL import Image

from dome_semantic.model_service import server
from dome_semantic.model_service.client import (
    ModelClient,
    ModelServerError,
    ModelServerUnavailable,
)
from dome_semantic.model_service.model_common import ModelReplyError
from dome_semantic.model_service.roboflow_models import RoboflowModels

RED_BOX = (0, 0, 40, 30)
BLUE_BOX = (60, 0, 100, 50)
SIZE_M = (0.1, 0.1, 0.1)


def frame_jpeg() -> bytes:
    """A 100 by 50 picture, red on the left and blue on the right."""
    picture = Image.new("RGB", (100, 50), (255, 0, 0))
    picture.paste((0, 0, 255), (50, 0, 100, 50))
    jpeg = io.BytesIO()
    picture.save(jpeg, "JPEG", quality=95)
    return jpeg.getvalue()


def sent_picture(body: dict) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(body["image"]["value"])))


class FakeRoboflow:
    """Embeds a picture as its mean (red, blue), and words from a table."""

    def __init__(self):
        self.requests: list[tuple[str, str, dict]] = []
        self.status = 200
        self.answer = '```json\n{"name": "can", "description": "A can."}\n```'
        self.word_vectors = {"a photo of a fire": [3, 0], "a photo of a sea": [0, 5]}

    def reply(self, path: str, body: dict) -> dict:
        if path == "/clip/embed_image":
            red, _, blue = np.asarray(sent_picture(body)).mean(axis=(0, 1))
            return {"embeddings": [[float(red), float(blue)]]}
        if path == "/clip/embed_text":
            return {"embeddings": [self.word_vectors[text] for text in body["text"]]}
        return {"response": self.answer}


def serve(http_server) -> str:
    threading.Thread(target=http_server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{http_server.server_address[1]}"


@pytest.fixture
def roboflow():
    fake = FakeRoboflow()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            fake.requests.append((self.path, self.headers["Authorization"], body))
            payload = json.dumps(fake.reply(self.path, body)).encode()
            self.send_response(fake.status)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format, *args):
            pass

    http_server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fake.url = serve(http_server)
    yield fake
    http_server.shutdown()
    http_server.server_close()


@pytest.fixture
def models(roboflow):
    return RoboflowModels("test-key", roboflow.url)


@pytest.fixture
def client(models):
    http_server = server.make_server(models, "127.0.0.1", 0)
    yield ModelClient(serve(http_server))
    http_server.shutdown()
    http_server.server_close()


def test_describe_gives_unit_embeddings_in_the_order_of_the_boxes(models):
    red, blue = models.describe(frame_jpeg(), [RED_BOX, BLUE_BOX])
    assert red == pytest.approx([1.0, 0.0], abs=0.02)
    assert blue == pytest.approx([0.0, 1.0], abs=0.02)


def test_only_the_crop_is_sent_with_the_key(models, roboflow):
    models.name(frame_jpeg(), RED_BOX, SIZE_M, None)
    [(_, authorization, body)] = roboflow.requests
    assert sent_picture(body).size == (40, 30)
    assert authorization == "Bearer test-key"


def test_two_views_go_as_one_picture_with_their_own_prompt(models, roboflow):
    models.name(frame_jpeg(), RED_BOX, SIZE_M, None)
    models.name(frame_jpeg(), RED_BOX, SIZE_M, frame_jpeg())
    [(_, _, one_view), (_, _, two_views)] = roboflow.requests
    pair = sent_picture(two_views)
    assert pair.width > 2 * pair.height
    assert two_views["prompt"] != one_view["prompt"]


def test_a_box_outside_the_picture_sends_nothing(models, roboflow):
    with pytest.raises(ValueError):
        models.name(frame_jpeg(), (60, 0, 101, 50), SIZE_M, None)
    assert roboflow.requests == []


def test_nearest_words_ranks_and_asks_for_each_word_once(models, roboflow):
    [matches] = models.nearest_words([[0.0, 2.0]], ["fire", "sea"], 2)
    assert [match.word for match in matches] == ["sea", "fire"]
    assert matches[0].score == pytest.approx(1.0)
    models.nearest_words([[1.0, 0.0]], ["sea", "fire"], 1)
    assert len(roboflow.requests) == 1


def test_name_reaches_the_client_with_one_object_unknown(client):
    naming = client.name(frame_jpeg(), RED_BOX, SIZE_M).value
    assert (naming.name, naming.description) == ("can", "A can.")
    assert naming.is_one_object is None


@pytest.mark.parametrize("answer", ["I see a can.", '{"name": "can"}'])
def test_an_answer_that_is_not_the_json_asked_for_is_an_error(models, roboflow, answer):
    roboflow.answer = answer
    with pytest.raises(ModelReplyError):
        models.name(frame_jpeg(), RED_BOX, SIZE_M, None)


def test_roboflow_refusing_is_an_error_but_the_server_stays_available(client, roboflow):
    roboflow.status = 402
    with pytest.raises(ModelServerError) as caught:
        client.describe(frame_jpeg(), [RED_BOX])
    assert not isinstance(caught.value, ModelServerUnavailable)
    assert client.is_available


def test_roboflow_unreachable_is_a_model_error():
    models = RoboflowModels("test-key", "http://127.0.0.1:1")
    with pytest.raises(ModelReplyError):
        models.embed_words(["can"])


def test_waking_calls_both_models_whatever_the_answer(models, roboflow):
    roboflow.word_vectors["a photo of a object"] = [1, 0]
    roboflow.answer = "The picture is blank."
    models.wake()
    assert [path for path, _, _ in roboflow.requests] == [
        "/clip/embed_text",
        "/infer/lmm",
    ]


def test_whole_frames_are_refused_without_sending_them(client, roboflow):
    with pytest.raises(ModelServerError):
        client.segment(frame_jpeg())
    assert roboflow.requests == []
