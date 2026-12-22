#!/usr/bin/env python3
# model_common — what every set of models behind the model server shares
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-22
# Updated: 2026-12-22
# Open Source Under MIT license
"""Cropping, word ranking and reading a model's JSON answer.

Used by `mac_models` and `roboflow_models`. Pillow and numpy only, so it
runs on the robot as well as on the Mac.
"""

import io
import json

import numpy as np
from PIL import Image

from dome_semantic.model_service import wire


class ModelReplyError(Exception):
    """A model gave no usable answer; answered with 500."""


def decode_rgb(jpeg: bytes) -> Image.Image:
    """The JPEG as an RGB picture; raises ValueError if it does not decode."""
    try:
        return Image.open(io.BytesIO(jpeg)).convert("RGB")
    except OSError as error:
        raise ValueError(f"picture does not decode: {error}") from error


def crop(picture: Image.Image, box: wire.Box) -> Image.Image:
    """The box's part of the picture; raises ValueError if it is outside."""
    x0, y0, x1, y1 = box
    if x0 < 0 or y0 < 0 or x1 > picture.width or y1 > picture.height:
        raise ValueError(f"box {box} outside the {picture.size} picture")
    return picture.crop(box)


def rank_words(
    embeddings: list[list[float]],
    words: list[str],
    word_embeddings: np.ndarray,
    top_k: int,
) -> list[list[wire.WordMatch]]:
    """Per embedding, its top_k words by cosine, best first.

    `word_embeddings` has one unit row per word.
    """
    crops = np.asarray(embeddings, dtype=np.float32)
    crops = crops / np.linalg.norm(crops, axis=1, keepdims=True)
    scores = crops @ word_embeddings.T
    best_first = np.argsort(-scores, axis=1)[:, :top_k]
    return [
        [wire.WordMatch(words[i], float(row_scores[i])) for i in order]
        for row_scores, order in zip(scores, best_first, strict=True)
    ]


def json_answer(raw_text: str) -> dict:
    """The JSON object in a model's text, which may have words or a code
    fence around it; raises ModelReplyError if there is none."""
    start, end = raw_text.find("{"), raw_text.rfind("}")
    try:
        return json.loads(raw_text[start : end + 1])
    except json.JSONDecodeError as error:
        raise ModelReplyError(f"no JSON answer in {raw_text!r}") from error
