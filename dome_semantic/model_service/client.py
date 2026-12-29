#!/usr/bin/env python3
# client — the robot's client for the model server
# Author: Pito Salas and Claude Code
# Version: 4
# Created: 2026-12-21
# Updated: 2026-12-29
# Open Source Under MIT license
"""Calls the model server from the robot. No ROS.

The server fronts hosted models with either model set, `roboflow_models`
(what the robot uses) or `mac_models`.

Each call returns a `Reply`: the value, the time the model took as the server
measured it (`server_s`) and the whole round trip (`round_trip_s`). Or it
raises:

- `ModelServerUnavailable` when the server does not answer: connection
  refused, a timeout, or a reply that cannot be read. The client then
  counts the server as absent for `retry_after_s`, and every call in that
  time raises at once, with no request. A missing server so costs the robot
  one timeout per `retry_after_s`, not one per call.
- `ModelServerError` (of which the above is a kind) when the server answers
  with an error, 400 or 500. That says nothing about the server being absent.

Callers catch `ModelServerError` and carry on without the answer. The calls
block for up to `timeout_s`, so callers make them from a worker thread, never
from the frame loop.
"""

import http.client
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from dome_semantic.model_service import wire


class ModelServerError(Exception):
    """The model server did not give a usable answer."""


class ModelServerUnavailable(ModelServerError):
    """The model server did not answer at all, or is counted as absent."""


@dataclass(frozen=True)
class Reply[T]:
    value: T
    server_s: float
    round_trip_s: float


class ModelClient:
    def __init__(
        self,
        base_url: str,
        timeout_s: float = 2.0,
        retry_after_s: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.retry_after_s = retry_after_s
        self.clock = clock
        # While the clock reads less than this, the server counts as absent.
        self.absent_until_s: float | None = None

    @property
    def is_available(self) -> bool:
        """False while the server counts as absent after a failed call."""
        return self.absent_until_s is None or self.clock() >= self.absent_until_s

    def health(self) -> dict[str, str]:
        """The name of each model the server has loaded."""
        return self.call("/health", None)["models"]

    def segment(self, jpeg: bytes) -> Reply[list[wire.Outline]]:
        """Everything the segmenter outlines in one whole frame."""
        fields = self.call("/segment", {"image": wire.encode_bytes(jpeg)})
        outlines = [wire.outline_from_json(each) for each in fields["outlines"]]
        return self.reply(outlines, fields)

    def describe(self, jpeg: bytes, boxes: list[wire.Box]) -> Reply[list[list[float]]]:
        """One embedding per box of the frame; no boxes: the whole frame."""
        body = {"image": wire.encode_bytes(jpeg), "boxes": [list(b) for b in boxes]}
        fields = self.call("/describe", body)
        return self.reply(fields["embeddings"], fields)

    def nearest_words(
        self, embeddings: list[list[float]], words: list[str], top_k: int
    ) -> Reply[list[list[wire.WordMatch]]]:
        """For each embedding, its top_k nearest words, best first."""
        body = {"embeddings": embeddings, "words": words, "top_k": top_k}
        fields = self.call("/nearest_word", body)
        matches = [
            [wire.WordMatch(each["word"], float(each["score"])) for each in row]
            for row in fields["matches"]
        ]
        return self.reply(matches, fields)

    def name(
        self,
        jpeg: bytes,
        box: wire.Box,
        size_m: tuple[float, float, float],
        second_jpeg: bytes | None = None,
    ) -> Reply[wire.Naming]:
        """A name for the object in the box; size_m is (width, depth, height).
        `second_jpeg` is another view of the same object, all of it."""
        body = {
            "image": wire.encode_bytes(jpeg),
            "box": list(box),
            "size_m": list(size_m),
        }
        if second_jpeg is not None:
            body["second_image"] = wire.encode_bytes(second_jpeg)
        fields = self.call("/name", body)
        return self.reply(wire.naming_from_json(fields), fields)

    def reply[T](self, value: T, fields: dict) -> Reply[T]:
        return Reply(value, float(fields["server_s"]), fields["round_trip_s"])

    def call(self, path: str, body: dict | None) -> dict:
        """One request; GET if body is None, else POST. Its JSON reply, with
        `round_trip_s` added.

        Raises ModelServerUnavailable at once while the server counts as absent.
        """
        if not self.is_available:
            raise ModelServerUnavailable(
                f"{self.base_url} counted absent for "
                f"{self.absent_until_s - self.clock():.1f} s more"
            )
        start_s = time.perf_counter()
        try:
            fields = self.send(path, body)
        except urllib.error.HTTPError as error:
            raise ModelServerError(
                f"{path} answered {error.code}: {error.read().decode(errors='replace')}"
            ) from error
        except (OSError, http.client.HTTPException, ValueError) as error:
            self.absent_until_s = self.clock() + self.retry_after_s
            raise ModelServerUnavailable(f"{self.base_url}{path}: {error}") from error
        self.absent_until_s = None
        fields["round_trip_s"] = time.perf_counter() - start_s
        return fields

    def send(self, path: str, body: dict | None) -> dict:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
            return json.loads(response.read())
