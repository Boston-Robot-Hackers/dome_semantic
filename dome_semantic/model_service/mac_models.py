#!/usr/bin/env python3
# mac_models — the models behind the Mac's model server, and its entry point
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-21
# Updated: 2026-12-21
# Open Source Under MIT license
"""The real models for `server`, run natively on the Mac (F39 H0).

Imported only where the models are installed (`requirements-mac.txt`); the
robot never imports it. Start the server with:

    python3 -m dome_semantic.model_service.mac_models --sam-weights PATH

It runs with Hugging Face offline unless `HF_HUB_OFFLINE` is set: on the VM
each SigLIP call otherwise waited on huggingface.co (52 s for 8 crops
against 4.9 s offline). The first start, which downloads SigLIP, needs
`HF_HUB_OFFLINE=0`.

- *Segment:* MobileSAM (`vit_t`) in its automatic mode, a grid of point
  prompts over the whole frame; each outline cut to its own box.
- *Describe:* SigLIP base, one unit-length image embedding per crop.
- *Nearest word:* SigLIP's text side, "a photo of a {word}", cosine against
  the crop's embedding. Word embeddings are remembered between requests.
- *Name:* a vision-language model through `mlx-vlm`, only if `--vlm` names
  one; without it `/name` answers 500. It is given the measured size and
  asked for JSON: a name, a sentence, and whether it sees one object.
"""

import argparse
import io
import json
import logging
import os

# Before transformers is imported: it reads this once, at import.
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np  # noqa: E402
import torch  # noqa: E402
from mobile_sam import SamAutomaticMaskGenerator, sam_model_registry  # noqa: E402
from PIL import Image  # noqa: E402
from transformers import AutoModel, AutoProcessor  # noqa: E402

from dome_semantic.model_service import server, wire  # noqa: E402

logger = logging.getLogger("model_server")

SIGLIP_NAME = "google/siglip-base-patch16-224"
NAME_PROMPT = (
    "This is a crop from a small robot's camera, looking at the floor of a "
    "room. Depth measured the thing in it as {width_m:.2f} m wide, "
    "{depth_m:.2f} m deep and {height_m:.2f} m tall. Reply with JSON only: "
    '{{"name": a short common noun, "description": one sentence, '
    '"one_object": true if the crop shows one whole object, false if it '
    "shows several objects, part of an object, or a wall}}."
)


class ModelReplyError(Exception):
    """A model's output could not be read; answered with 500."""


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


def outline_from_sam(found: dict) -> wire.Outline:
    """One of MobileSAM's automatic masks as an Outline cut to its box."""
    full_mask = found["segmentation"]
    rows, cols = np.nonzero(full_mask)
    box = (int(cols.min()), int(rows.min()), int(cols.max()) + 1, int(rows.max()) + 1)
    x0, y0, x1, y1 = box
    return wire.Outline(
        box_px=box,
        area_px=int(found["area"]),
        score=float(found["predicted_iou"]),
        mask=full_mask[y0:y1, x0:x1].copy(),
    )


def parse_naming(raw_text: str) -> wire.Naming:
    """The VLM's JSON answer; raises ModelReplyError if it is not there."""
    start, end = raw_text.find("{"), raw_text.rfind("}")
    try:
        fields = json.loads(raw_text[start : end + 1])
        return wire.Naming(
            name=str(fields["name"]),
            description=str(fields["description"]),
            is_one_object=bool(fields["one_object"]),
            raw_text=raw_text,
        )
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ModelReplyError(f"no JSON answer in {raw_text!r}") from error


class MacModels:
    """The four model methods `server.ModelSet` asks for."""

    def __init__(self, mask_maker, siglip, siglip_processor, vlm, device: str):
        self.mask_maker = mask_maker
        self.siglip = siglip
        self.siglip_processor = siglip_processor
        # (model, processor, name), or None when started without --vlm.
        self.vlm = vlm
        self.device = device
        self.word_embeddings: dict[str, np.ndarray] = {}
        self.names = {
            "segment": "MobileSAM vit_t, automatic",
            "describe": SIGLIP_NAME,
            "name": vlm[2] if vlm else "none",
        }

    @classmethod
    def load(cls, args: argparse.Namespace) -> "MacModels":
        sam = sam_model_registry["vit_t"](checkpoint=args.sam_weights)
        sam.to(args.device).eval()
        mask_maker = SamAutomaticMaskGenerator(
            sam, points_per_side=args.points_per_side
        )
        siglip = AutoModel.from_pretrained(SIGLIP_NAME).to(args.device).eval()
        siglip_processor = AutoProcessor.from_pretrained(SIGLIP_NAME)
        vlm = None
        if args.vlm:
            # Here, not at the top: mlx-vlm runs only on Apple silicon, and the
            # rest of the server also runs on Linux (`--device cpu` or `cuda`).
            import mlx_vlm

            vlm_model, vlm_processor = mlx_vlm.load(args.vlm)
            vlm = (vlm_model, vlm_processor, args.vlm)
        return cls(mask_maker, siglip, siglip_processor, vlm, args.device)

    def segment(self, jpeg: bytes) -> list[wire.Outline]:
        """Everything outlined in the frame, largest first."""
        rgb = np.asarray(decode_rgb(jpeg))
        with torch.no_grad():
            found = self.mask_maker.generate(rgb)
        outlines = [outline_from_sam(each) for each in found]
        return sorted(outlines, key=lambda outline: -outline.area_px)

    def describe(self, jpeg: bytes, boxes: list[wire.Box]) -> list[list[float]]:
        picture = decode_rgb(jpeg)
        crops = [crop(picture, box) for box in boxes] or [picture]
        inputs = self.siglip_processor(images=crops, return_tensors="pt")
        with torch.no_grad():
            features = self.siglip.get_image_features(
                pixel_values=inputs["pixel_values"].to(self.device)
            ).pooler_output
        features = features / features.norm(dim=-1, keepdim=True)
        return features.cpu().tolist()

    def embed_words(self, words: list[str]) -> np.ndarray:
        """Unit text embeddings, one row per word; new words are remembered."""
        new_words = [word for word in words if word not in self.word_embeddings]
        if new_words:
            inputs = self.siglip_processor(
                text=[f"a photo of a {word}" for word in new_words],
                padding="max_length",
                return_tensors="pt",
            )
            with torch.no_grad():
                features = self.siglip.get_text_features(
                    input_ids=inputs["input_ids"].to(self.device)
                ).pooler_output
            features = features / features.norm(dim=-1, keepdim=True)
            for word, row in zip(new_words, features.cpu().numpy(), strict=True):
                self.word_embeddings[word] = row
        return np.stack([self.word_embeddings[word] for word in words])

    def nearest_words(
        self, embeddings: list[list[float]], words: list[str], top_k: int
    ) -> list[list[wire.WordMatch]]:
        crops = np.asarray(embeddings, dtype=np.float32)
        crops = crops / np.linalg.norm(crops, axis=1, keepdims=True)
        scores = crops @ self.embed_words(words).T
        best_first = np.argsort(-scores, axis=1)[:, :top_k]
        return [
            [wire.WordMatch(words[i], float(row_scores[i])) for i in order]
            for row_scores, order in zip(scores, best_first, strict=True)
        ]

    def name(
        self, jpeg: bytes, box: wire.Box, size_m: tuple[float, float, float]
    ) -> wire.Naming:
        if self.vlm is None:
            raise ModelReplyError("the server was started without --vlm")
        import mlx_vlm  # loaded already by `load`, which needed --vlm
        from mlx_vlm.prompt_utils import apply_chat_template

        model, processor, _ = self.vlm
        width_m, depth_m, height_m = size_m
        question = NAME_PROMPT.format(
            width_m=width_m, depth_m=depth_m, height_m=height_m
        )
        prompt = apply_chat_template(processor, model.config, question, num_images=1)
        result = mlx_vlm.generate(
            model,
            processor,
            prompt,
            image=[crop(decode_rgb(jpeg), box)],
            max_tokens=200,
            verbose=False,
        )
        return parse_naming(result.text)


def main() -> None:
    parser = argparse.ArgumentParser(description="The Mac's model server (F39 H0)")
    parser.add_argument("--sam-weights", required=True, help="mobile_sam.pt")
    parser.add_argument("--host", default="0.0.0.0", help="all interfaces: the LAN")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--device", default="mps", help="torch device: mps, cuda or cpu")
    parser.add_argument("--points-per-side", type=int, default=16)
    parser.add_argument("--vlm", default=None, help="mlx-vlm model for /name")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    models = MacModels.load(args)
    http_server = server.make_server(models, args.host, args.port)
    logger.info("serving %s on %s:%d", models.names, args.host, args.port)
    http_server.serve_forever()


if __name__ == "__main__":
    main()
