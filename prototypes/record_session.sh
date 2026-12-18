#!/usr/bin/env bash
# record_session.sh — record one object-discovery session to a single bag (F38)
# Usage: prototypes/record_session.sh <name>      Ctrl-C to stop.
# The stack (slam and the camera) must already be running.
set -euo pipefail

name="${1:?usage: record_session.sh <name>}"
bag="$HOME/.dome/bags/$name"

topics=(
  /oak/depth
  /oak/depth_small
  /oak/depth_small/camera_info
  /oak/image/compressed
  /oak/camera_info
  /oak/detections_3d
  /scan
  /odom
  /imu/data
  /tf
  /tf_static
  /map
  /telemetry/battery
)

live="$(ros2 topic list)"
for topic in "${topics[@]}"; do
  grep -qx "$topic" <<<"$live" || { echo "not published: $topic" >&2; exit 1; }
done

echo "throttled before: $(vcgencmd get_throttled)"
echo "recording to $bag  (Ctrl-C to stop)"
exec ros2 bag record -s mcap -o "$bag" --max-bag-duration 10 \
  --storage-preset-profile zstd_fast --topics "${topics[@]}"
