# stutter1221 — why the robot jerks under pad control (2026-12-21)

The user felt the robot stutter with the full stack running, not with
only the base. Recorded with a listener on the robot (arrival time of each
message, 90 s each, driving by pad):

- `base_only.csv`: `/joy`, `/cmd_vel_pad`, `/cmd_vel`; only `dome-base` up.
- `full_stack.csv`: the same, with slam, Nav2, the camera and discovery up.
- `full_stack_2.csv`: the same plus the pad's axes and buttons and the
  ESP32's `/odom/unfiltered`. First half normal driving, second half
  hand kept clear of the stop button.

## What it is not

- **Not CPU load or message delay on the robot.** While driving, the gap
  between commands is 107 ms median both ways; 99th percentile 138 ms
  (base) and 141 ms (full stack); longest 439 ms (base) and 189 ms (full).
  `/joy` to `/cmd_vel` adds nothing measurable.
- **Not the ESP32 link.** Its odometry arrived every 21 ms, never more than
  32 ms apart, and the wheels followed each command.
- **Not the watchdog.** It releases after 0.5 s of silence; the releases
  seen came about 100 ms after the previous message, from the pad itself.

## What it is

The pad itself sends a release (dead-man button 0 off, axes zero) in the
middle of a held arrow; the robot stops, then starts again when the arrow
comes back. Example at 29.26 s: turning at 0.30 rad/s, one release, the pad
silent 560 ms, the wheels at 0 for about 0.5 s, then turning again.

In `full_stack_2`, 24 releases were followed within 1.5 s by a press:

| Off for | Same arrow again | Count | Likely cause |
|---|---|---|---|
| 7–67 ms | yes | 6 | the switch opening for an instant (bounce, or the finger rolling) |
| 150–650 ms | yes | 5 | the finger slipping off and pressing again |
| 315–1140 ms | no | 13 | changing arrows: normal driving |

As many came in the careful second half as in the first. `base_only` had
as many lone stop commands (23) as `full_stack` (22), so the measured
stutter is the same with or without the stack.

## Open

- A fix belongs in dome_pad, for the pad firmware (debounce a release) or
  the robot side (hold a release briefly). Holding a release delays every
  stop by the same time.
