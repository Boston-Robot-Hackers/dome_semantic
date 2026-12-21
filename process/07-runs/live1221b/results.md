# live1221b — discovery before the wall test (2026-12-21)

Second live run of TF39.4's first cut, before the map rules existed. Driven
by hand; discovery ran about 90 s (10:55:27 to 10:56:55) after waiting
30 s for slam's first key scan. Node log on the pi:
`~/.ros/log/python3_27459_1797868496892.log`; slam map
`~/.dome/slam_maps/live1221b`.

`live1221b_guesses.png`: every object ever promoted, on that map, coloured
by Claude's guess before the user's answers (wall, open floor, on an
obstacle, crowded together).

## Counts at the end

59 objects made; 19 ever promoted, 14 still promoted, 12 dropped. 18 of
19 placements came at a key scan, 1 by the standing-still rule. A batch
took 79 ms on average at first and 450 ms (615 ms at worst) by the end.

## Against what was on the floor (named by the user)

| # | What it is |
|---|---|
| 9 | small photo box |
| 2 | small wood box |
| 26 | soda can lying on its side |
| 1 | a pillar |
| 7 (candidate) | the red block, near (1, 1.5): one sighting, one viewpoint, never promoted |

The other promoted ones were walls: 5, 10, 18, 28, 29, 31, 32, 33, 38,
39, 40, 44, 57 (and 27, 43, which ended restored and dropped).

## What the map rules would have done (offline, on the saved map)

The wall test (0.15 m reach, 0.40 m pieces) removed 5, 10, 18, 27, 28,
29, 33, 38, 40, 44, 57 and kept all three real objects. It kept 31, 32
and 39, which lie in unknown cells just behind the wall line, and the
pillar, whose lidar piece is 0.30 m. That gave the unknown-space rule
(user, 2026-12-21); the two together leave the three real objects and
the pillar. Run with both: `live1221c`.

## Seen here first

- Placement slows as objects accumulate (fixed after `live1221c`).
- #43 was promoted and dropped in the same batch: no rule yet on whether
  a dropped object may be promoted.
- Nav2's `controller_server` lost its heartbeat at 10:57:18 and Nav2
  shut down, after discovery had stopped; the second time.
