#!/usr/bin/env python3
# roboflow_models — Roboflow's hosted models behind the model server
# Author: Pito Salas and Claude Code
# Version: 4
# Created: 2026-12-22
# Updated: 2026-12-29
# Open Source Under MIT license
"""Describe, nearest word and name through Roboflow's Serverless Cloud API.

A stand-in for `mac_models` that needs no Mac and no GPU: it runs on the
robot, and the robot's client calls it on localhost. Start it with the key
in the environment:

    python3 -m dome_semantic.model_service.roboflow_models

**Every image it is given to describe or name goes to Roboflow over the
internet.** With boxes, `/describe` sends only the crops, and `/name` sends
the box's crop of its first image and all of a second view. `/describe` with
no boxes sends the whole image.

- *Describe:* CLIP ViT-B/16, one request per crop, several at once: eight
  crops took 0.23 s so, against 0.67 s in one request. These embeddings
  cannot be compared with the Mac's, which are SigLIP's.
- *Nearest word:* CLIP's text side, "a photo of a {word}"; word embeddings
  are remembered between requests.
- *Name:* Qwen3.5 2B, which named the crops of two rooms better than
  Qwen3-VL 2B did, as fast. The prompt was settled with Qwen3-VL: the
  measured size is not in it, where it did not help, nor is the robot
  mentioned, since the model then names the object "robot". With a second
  view of the object, the two are put side by side in one picture and the
  prompt says both show the same object: on ten objects of two rooms that
  named three better and none worse.
  `is_one_object` is None: asked, Qwen3-VL always said yes.
- *Segment:* not offered; Roboflow's segmenters outline only what they are
  pointed at. Answered with 500.

CLIP takes about 8 s to answer after some minutes unused, longer than the
client waits, and the naming model has also been seen to take too long. So
each is called once before serving, the naming model with a blank picture.
If one goes cold later, the first call times out, which wakes it for the
client's next try.
"""

import argparse
import io
import json
import logging
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

from dome_semantic.model_service import server, wire
from dome_semantic.model_service.model_common import (
    ModelReplyError,
    crop,
    decode_rgb,
    json_answer,
    rank_words,
)

logger = logging.getLogger("model_server")

BASE_URL = "https://serverless.roboflow.com"
KEY_VARIABLE = "ROBOFLOW_API_KEY"
CLIP_VERSION = "ViT-B-16"
NAMING_MODEL = "qwen3_5-2b"
NAME_PROMPT = (
    "Name the main object in this picture. Reply with JSON only: "
    '{"name": a short common noun, "description": one sentence}.'
)
# For two views of one object, shown side by side in one picture.
PAIR_PROMPT = (
    "The two pictures side by side show the same object from two directions. "
    "Name that object. Reply with JSON only: "
    '{"name": a short common noun, "description": one sentence}.'
)
PAIR_SIDE_PX = 320
PAIR_GAP_PX = 16
MAX_NAME_TOKENS = 200
PARALLEL_CROPS = 8
# Long enough for a model that has gone cold.
TIMEOUT_S = 30.0


def side_by_side(left: Image.Image, right: Image.Image) -> Image.Image:
    """Both pictures at one size in one picture, a white gap between them."""
    sheet = Image.new("RGB", (2 * PAIR_SIDE_PX + PAIR_GAP_PX, PAIR_SIDE_PX), "white")
    square = (PAIR_SIDE_PX, PAIR_SIDE_PX)
    sheet.paste(left.resize(square), (0, 0))
    sheet.paste(right.resize(square), (PAIR_SIDE_PX + PAIR_GAP_PX, 0))
    return sheet


def image_field(picture: Image.Image) -> dict:
    """The picture as Roboflow takes it: base64 JPEG in an object."""
    jpeg = io.BytesIO()
    picture.save(jpeg, "JPEG", quality=95)
    return {"type": "base64", "value": wire.encode_bytes(jpeg.getvalue())}


class RoboflowModels:
    """The four model methods `server.ModelSet` asks for."""

    def __init__(self, api_key: str, base_url: str = BASE_URL):
        self.api_key = api_key
        self.base_url = base_url
        self.word_embeddings: dict[str, np.ndarray] = {}
        self.names = {
            "segment": "none",
            "describe": f"Roboflow CLIP {CLIP_VERSION}",
            "name": f"Roboflow {NAMING_MODEL}",
        }

    def segment(self, jpeg: bytes) -> list[wire.Outline]:
        raise ModelReplyError("Roboflow does not outline whole frames")

    def describe(self, jpeg: bytes, boxes: list[wire.Box]) -> list[list[float]]:
        picture = decode_rgb(jpeg)
        crops = [crop(picture, box) for box in boxes] or [picture]
        with ThreadPoolExecutor(max_workers=PARALLEL_CROPS) as pool:
            return list(pool.map(self.embed_picture, crops))

    def embed_picture(self, picture: Image.Image) -> list[float]:
        """The picture's embedding, scaled to unit length."""
        body = {"image": image_field(picture), "clip_version_id": CLIP_VERSION}
        [embedding] = self.ask("/clip/embed_image", body, "embeddings")
        return (np.asarray(embedding) / np.linalg.norm(embedding)).tolist()

    def embed_words(self, words: list[str]) -> np.ndarray:
        """Unit text embeddings, one row per word; new words are remembered."""
        new_words = [word for word in words if word not in self.word_embeddings]
        if new_words:
            body = {
                "text": [f"a photo of a {word}" for word in new_words],
                "clip_version_id": CLIP_VERSION,
            }
            rows = np.asarray(self.ask("/clip/embed_text", body, "embeddings"))
            rows = rows / np.linalg.norm(rows, axis=1, keepdims=True)
            self.word_embeddings.update(zip(new_words, rows, strict=True))
        return np.stack([self.word_embeddings[word] for word in words])

    def nearest_words(
        self, embeddings: list[list[float]], words: list[str], top_k: int
    ) -> list[list[wire.WordMatch]]:
        return rank_words(embeddings, words, self.embed_words(words), top_k)

    def name(
        self,
        jpeg: bytes,
        box: wire.Box,
        size_m: tuple[float, float, float],
        second_jpeg: bytes | None,
    ) -> wire.Naming:
        """A name for the box's object, from that picture or from it and a
        second view; `size_m` is not used (see the module)."""
        picture = crop(decode_rgb(jpeg), box)
        if second_jpeg is None:
            raw_text = self.ask_for_name(picture, NAME_PROMPT)
        else:
            pair = side_by_side(picture, decode_rgb(second_jpeg))
            raw_text = self.ask_for_name(pair, PAIR_PROMPT)
        fields = json_answer(raw_text)
        if "name" not in fields or "description" not in fields:
            raise ModelReplyError(f"no name or description in {raw_text!r}")
        return wire.Naming(
            name=str(fields["name"]),
            description=str(fields["description"]),
            is_one_object=None,
            raw_text=raw_text,
        )

    def ask_for_name(self, picture: Image.Image, prompt: str) -> str:
        """The naming model's answer, as it wrote it."""
        body = {
            "image": image_field(picture),
            "model_id": NAMING_MODEL,
            "prompt": prompt,
            "max_new_tokens": MAX_NAME_TOKENS,
        }
        return self.ask("/infer/lmm", body, "response")

    def wake(self) -> None:
        """Call each model once. What they answer does not matter."""
        self.embed_words(["object"])
        self.ask_for_name(Image.new("RGB", (96, 96), "white"), NAME_PROMPT)

    def ask(self, path: str, body: dict, field: str):
        """One request to Roboflow; the named field of its JSON reply.

        Raises ModelReplyError if Roboflow does not answer, refuses, or
        leaves the field out.
        """
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(body).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                return json.loads(response.read())[field]
        except urllib.error.HTTPError as error:
            reason = error.read().decode(errors="replace")[:300]
            raise ModelReplyError(
                f"Roboflow answered {error.code} on {path}: {reason}"
            ) from error
        except (OSError, json.JSONDecodeError, KeyError) as error:
            raise ModelReplyError(
                f"no usable answer from Roboflow on {path}: {error!r}"
            ) from error


def main() -> None:
    parser = argparse.ArgumentParser(description="Roboflow as the model server")
    parser.add_argument("--host", default="127.0.0.1", help="this machine only")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    api_key = os.environ.get(KEY_VARIABLE)
    if not api_key:
        parser.error(f"set {KEY_VARIABLE} to the Roboflow API key")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    models = RoboflowModels(api_key)
    logger.info("waking the models")
    models.wake()
    http_server = server.make_server(models, args.host, args.port)
    logger.info("serving %s on %s:%d", models.names, args.host, args.port)
    http_server.serve_forever()


if __name__ == "__main__":
    main()
