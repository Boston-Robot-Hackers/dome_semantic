#!/usr/bin/env python3
# wire — what the robot and the model server send each other
# Author: Pito Salas and Claude Code
# Version: 4
# Created: 2026-12-21
# Updated: 2026-12-29
# Open Source Under MIT license
"""The shapes the model server's endpoints take and give, and their packing.

Shared by the robot's client and the server, with either model set
(`roboflow_models` or `mac_models`), so both ends agree.
Standard library and numpy only.

- Pictures travel as the camera's JPEG bytes, base64 in the JSON.
- A mask covers only its outline's box: one bit per pixel, row after row,
  packed eight to a byte (`numpy.packbits`), base64. Its shape is the box's.
- A box is (x0, y0, x1, y1) in pixels, x1 and y1 one past the last pixel.
"""

import base64
from dataclasses import dataclass

import numpy as np

Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class Outline:
    """One thing the segmenter outlined in a whole frame."""

    box_px: Box
    area_px: int
    score: float
    # True where the thing is, over the box only: shape (y1 - y0, x1 - x0).
    mask: np.ndarray


@dataclass(frozen=True)
class WordMatch:
    word: str
    # Cosine between the crop's embedding and the word's.
    score: float


@dataclass(frozen=True)
class Naming:
    """The vision-language model's answer for one crop."""

    name: str
    description: str
    # None when the model cannot tell.
    is_one_object: bool | None
    raw_text: str


def encode_bytes(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def decode_bytes(text: str) -> bytes:
    """Base64 text back to bytes; raises ValueError if it is not base64."""
    return base64.b64decode(text, validate=True)


def box_from_json(values: list) -> Box:
    """A box from its JSON list; raises ValueError if it is not one."""
    if len(values) != 4:
        raise ValueError(f"a box has 4 numbers, got {values!r}")
    x0, y0, x1, y1 = (int(value) for value in values)
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"empty box {values!r}")
    return (x0, y0, x1, y1)


def outline_to_json(outline: Outline) -> dict:
    return {
        "box": list(outline.box_px),
        "area_px": outline.area_px,
        "score": outline.score,
        "mask": encode_bytes(np.packbits(outline.mask.ravel()).tobytes()),
    }


def outline_from_json(fields: dict) -> Outline:
    box_px = box_from_json(fields["box"])
    x0, y0, x1, y1 = box_px
    pixel_count = (y1 - y0) * (x1 - x0)
    packed = np.frombuffer(decode_bytes(fields["mask"]), dtype=np.uint8)
    bits = np.unpackbits(packed, count=pixel_count)
    return Outline(
        box_px=box_px,
        area_px=int(fields["area_px"]),
        score=float(fields["score"]),
        mask=bits.reshape(y1 - y0, x1 - x0).astype(bool),
    )


def naming_to_json(naming: Naming) -> dict:
    return {
        "name": naming.name,
        "description": naming.description,
        "is_one_object": naming.is_one_object,
        "raw_text": naming.raw_text,
    }


def naming_from_json(fields: dict) -> Naming:
    return Naming(
        name=fields["name"],
        description=fields["description"],
        is_one_object=fields["is_one_object"],
        raw_text=fields["raw_text"],
    )
