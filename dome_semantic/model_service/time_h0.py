#!/usr/bin/env python3
# time_h0 — times the Mac's model server on a recording's colour frames
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-21
# Updated: 2026-12-22
# Open Source Under MIT license
"""The H0 measurement (F39 TF39.7): the Mac's models on recorded frames.

Run on the robot, with the server running on the Mac:

    python3 -m dome_semantic.model_service.time_h0 --url http://MAC:8765 \\
        --bag ~/.dome/bags/disc3 --csv h0.csv

It reads the recording's colour pictures (`/oak/image/compressed`, the
camera's own JPEG), one in `--every`. For each:

1. the whole frame to `/segment`;
2. its eight largest outlines, as boxes, to `/describe` in one request;
3. those embeddings to `/nearest_word` against `WORDS`.

Every call goes to the CSV; the median and 90th percentile of the model's
time and of the round trip are printed per endpoint. H0 passes when
`/segment`'s median is about a second or less.
"""

import argparse
import csv
import statistics
from collections.abc import Iterator
from pathlib import Path

import rosbag2_py
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import CompressedImage

from dome_semantic.model_service.client import ModelClient, Reply

COLOUR_TOPIC = "/oak/image/compressed"
CROPS_PER_FRAME = 8
WORDS = [
    "can", "cup", "box", "bottle", "shoe", "book", "chair", "table leg",
    "record sleeve", "bag", "toy", "cable", "wall", "floor", "door",
]  # fmt: skip


def colour_frames(bag_dir: Path, every: int) -> Iterator[tuple[float, bytes]]:
    """(stamp in seconds, JPEG bytes) of one colour picture in `every`."""
    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=str(bag_dir), storage_id="mcap"),
        rosbag2_py.ConverterOptions("", ""),
    )
    reader.set_filter(rosbag2_py.StorageFilter(topics=[COLOUR_TOPIC]))
    index = 0
    while reader.has_next():
        _, raw, _ = reader.read_next()
        if index % every == 0:
            message = deserialize_message(raw, CompressedImage)
            stamp_s = message.header.stamp.sec + message.header.stamp.nanosec * 1e-9
            yield stamp_s, bytes(message.data)
        index += 1


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def summary_lines(rows: list[dict]) -> list[str]:
    """Per endpoint: calls, and median and 90th percentile of each time."""
    lines = []
    for endpoint in dict.fromkeys(row["endpoint"] for row in rows):
        mine = [row for row in rows if row["endpoint"] == endpoint]
        line = f"{endpoint}: {len(mine)} calls"
        for column in ("server_s", "round_trip_s"):
            times = [row[column] for row in mine]
            line += (
                f"  {column} median {statistics.median(times):.3f}"
                f" p90 {percentile(times, 0.9):.3f}"
            )
        lines.append(line)
    return lines


def time_frame(client: ModelClient, stamp_s: float, jpeg: bytes) -> list[dict]:
    """The three calls on one frame, one CSV row each."""
    rows = []

    def record(endpoint: str, reply: Reply, box_count: int) -> None:
        rows.append({
            "stamp_s": f"{stamp_s:.3f}",
            "endpoint": endpoint,
            "boxes": box_count,
            "server_s": reply.server_s,
            "round_trip_s": reply.round_trip_s,
        })  # fmt: skip

    outlines = client.segment(jpeg)
    record("segment", outlines, len(outlines.value))
    boxes = [outline.box_px for outline in outlines.value[:CROPS_PER_FRAME]]
    if not boxes:
        return rows
    embeddings = client.describe(jpeg, boxes)
    record("describe", embeddings, len(boxes))
    record("nearest_word", client.nearest_words(embeddings.value, WORDS, 3), 0)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Time the Mac's models (H0)")
    parser.add_argument("--url", required=True, help="e.g. http://mac.local:8765")
    parser.add_argument("--bag", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--every", type=int, default=20)
    parser.add_argument("--limit", type=int, default=None, help="frames at most")
    parser.add_argument("--timeout-s", type=float, default=30.0)
    args = parser.parse_args()

    client = ModelClient(args.url, timeout_s=args.timeout_s)
    print(f"models: {client.health()}")
    rows = []
    for count, (stamp_s, jpeg) in enumerate(colour_frames(args.bag, args.every)):
        if args.limit is not None and count >= args.limit:
            break
        rows += time_frame(client, stamp_s, jpeg)
        print(f"frame {count + 1} at {stamp_s:.1f} s: {rows[-1]['endpoint']} done")
    with args.csv.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("\n".join(summary_lines(rows)))


if __name__ == "__main__":
    main()
