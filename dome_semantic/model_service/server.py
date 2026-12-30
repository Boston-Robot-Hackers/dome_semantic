#!/usr/bin/env python3
# server — the model server: segment, describe, nearest word, name
# Author: Pito Salas and Claude Code
# Version: 5
# Created: 2026-12-21
# Updated: 2026-12-30
# Open Source Under MIT license
"""A stateless HTTP server in front of the models, for the robot.

It is started by a model set: `roboflow_models`, which the robot uses and
runs on itself, or `mac_models`, which runs natively on the Mac. The HTTP
layer knows nothing of the models: it takes any object with the
methods of `ModelSet`, so the tests run it on the Pi with fakes.

Endpoints, all JSON (shapes in `wire`):

- `GET /health`: the name of each loaded model.
- `POST /segment`: a whole frame in, its outlines out.
- `POST /describe`: a frame and boxes in, one embedding per box out.
- `POST /nearest_word`: embeddings and words in, the best words out.
- `POST /name`: a frame, a box and the measured size in, a name out; with
  `second_image`, another view of the same object, the name is for both.

Every reply carries `server_s`, the time the model took. A request that
cannot be read gets 400, a model that fails 500, each with an `error` text.
A model fails by raising `MODEL_FAILURES`: `ModelReplyError`, which the
model sets raise themselves, or a `RuntimeError`, which is what PyTorch
raises (out of memory, for one). Any other exception is a fault in this
package: it is not answered, the connection closes, and the standard
library's server prints the traceback and goes on serving.
Requests are served on threads; the model set is called one request at a
time, under a lock, whichever set it is (`mac_models` has one GPU).
"""

import json
import logging
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Protocol

from dome_semantic.model_service import wire
from dome_semantic.model_service.model_common import ModelReplyError

logger = logging.getLogger("model_server")


class ModelSet(Protocol):
    names: dict[str, str]

    def segment(self, jpeg: bytes) -> list[wire.Outline]: ...

    def describe(self, jpeg: bytes, boxes: list[wire.Box]) -> list[list[float]]: ...

    def nearest_words(
        self, embeddings: list[list[float]], words: list[str], top_k: int
    ) -> list[list[wire.WordMatch]]: ...

    def name(
        self,
        jpeg: bytes,
        box: wire.Box,
        size_m: tuple[float, float, float],
        second_jpeg: bytes | None,
    ) -> wire.Naming: ...


# What a model set raises when a model fails; answered with 500.
MODEL_FAILURES = (ModelReplyError, RuntimeError)


class BadRequest(Exception):
    """The request could not be read; answered with 400."""


def segment_reply(models: ModelSet, body: dict) -> dict:
    outlines = models.segment(wire.decode_bytes(body["image"]))
    return {"outlines": [wire.outline_to_json(outline) for outline in outlines]}


def describe_reply(models: ModelSet, body: dict) -> dict:
    boxes = [wire.box_from_json(values) for values in body.get("boxes", [])]
    return {"embeddings": models.describe(wire.decode_bytes(body["image"]), boxes)}


def nearest_word_reply(models: ModelSet, body: dict) -> dict:
    matches = models.nearest_words(
        body["embeddings"], list(body["words"]), int(body["top_k"])
    )
    return {
        "matches": [
            [{"word": match.word, "score": match.score} for match in row]
            for row in matches
        ]
    }


def name_reply(models: ModelSet, body: dict) -> dict:
    width_m, depth_m, height_m = (float(value) for value in body["size_m"])
    second = body.get("second_image")
    naming = models.name(
        wire.decode_bytes(body["image"]),
        wire.box_from_json(body["box"]),
        (width_m, depth_m, height_m),
        None if second is None else wire.decode_bytes(second),
    )
    return wire.naming_to_json(naming)


ROUTES: dict[str, Callable[[ModelSet, dict], dict]] = {
    "/segment": segment_reply,
    "/describe": describe_reply,
    "/nearest_word": nearest_word_reply,
    "/name": name_reply,
}


def read_body(handler: BaseHTTPRequestHandler) -> dict:
    """The request's JSON object; raises BadRequest if it is not one."""
    length = int(handler.headers.get("Content-Length", "0"))
    try:
        body = json.loads(handler.rfile.read(length))
    except json.JSONDecodeError as error:
        raise BadRequest(f"body is not JSON: {error}") from error
    if not isinstance(body, dict):
        raise BadRequest("body is not a JSON object")
    return body


def make_handler(models: ModelSet) -> type[BaseHTTPRequestHandler]:
    """A request handler class bound to these models."""
    model_lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/health":
                self.send_json(404, {"error": f"no endpoint {self.path}"})
                return
            self.send_json(200, {"models": models.names})

        def do_POST(self) -> None:
            route = ROUTES.get(self.path)
            if route is None:
                self.send_json(404, {"error": f"no endpoint {self.path}"})
                return
            try:
                body = read_body(self)
                with model_lock:
                    start_s = time.perf_counter()
                    reply = route(models, body)
                    reply["server_s"] = time.perf_counter() - start_s
            except (BadRequest, KeyError, TypeError, ValueError) as error:
                self.send_json(400, {"error": f"{type(error).__name__}: {error}"})
                return
            except MODEL_FAILURES as error:
                logger.exception("model failed on %s", self.path)
                self.send_json(500, {"error": f"{type(error).__name__}: {error}"})
                return
            self.send_json(200, reply)

        def send_json(self, status: int, reply: dict) -> None:
            payload = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args) -> None:
            logger.info(format, *args)

    return Handler


def make_server(models: ModelSet, host: str, port: int) -> ThreadingHTTPServer:
    """A server bound to host and port (0: any free port), not yet serving."""
    server = ThreadingHTTPServer((host, port), make_handler(models))
    server.daemon_threads = True
    return server
