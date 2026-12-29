#!/usr/bin/env python3
# onnx_judge — the object classifier, run from its ONNX file with ONNX Runtime
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license
"""The `Judge` of `object_filter`. The only module that needs `onnxruntime`,
so it is imported when a classifier is loaded and not before.

The file takes `tiles`, float32 in [0, 1], (count, 3, 224, 224), RGB, and
gives `scores`, float32 in [0, 1], (count,). The ImageNet scaling and the
sigmoid are inside it.
"""

from pathlib import Path

import numpy as np
import onnxruntime

# One thread: the robot's other nodes need the Pi's other cores, and a second
# thread saved about 10 ms a frame for about 10 ms more processor time (F43).
THREAD_COUNT = 1


class OnnxJudge:
    def __init__(self, model_path: Path):
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = THREAD_COUNT
        options.inter_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(model_path), options, providers=["CPUExecutionProvider"]
        )

    def scores(self, tiles: np.ndarray) -> np.ndarray:
        """Inputs: (count, 224, 224, 3) uint8 RGB tiles, at least one.
        Outputs: (count,) scores in [0, 1]."""
        channel_first = tiles.astype(np.float32).transpose(0, 3, 1, 2) / 255.0
        [scores] = self.session.run(["scores"], {"tiles": channel_first})
        return scores
