# live1221c — discovery with the wall and unknown-space rules (2026-12-21)

First live run with the map's verdicts wired in (TF39.4): an object on a
wall, or whose centre is in unknown space, is ruled out. About 4 minutes,
driven by hand, starting 12:18. Node log: `~/.ros/log/python3_47316_1797873497695.log`
on the pi. `objects.png` is drawn on slam's live map, saved here as
`map_live.pgm`; the saved `live1221c` map in `~/.dome/slam_maps/` is from an
aborted start at 12:16 and is not this run's.

## Counts at the end

84 objects; 32 ever promoted. Ruled out: 19 wall, 15 unknown. Dropped by
H1: 27. Kept (promoted, not ruled out): 9.

## The kept nine, named by the user

| # | Where (map) | Size | What it is |
|---|---|---|---|
| 0 | 3.31, 1.89 | 0.18 | soda can, knocked over |
| 42 | 0.93, 2.20 | 0.12 | soda can |
| 26 | 2.68, 1.02 | 0.09 | wood box |
| 37 | 1.54, 2.94 | 0.17 | photo box |
| 52, 69 | 1.66, 1.82 / 1.92, 1.96 | 0.29 / 0.51 | the red block is one of them; the other sits on the pillar (the black blob there) |
| 50, 68 | 1.43, 0.62 / 1.81, 0.33 | 0.12 / 0.22 | maybe a heater; the user is not sure |
| 30 | 2.26, 1.38 | 0.17 | nothing |

Every object the user placed was kept. One kept object is nothing (30),
one is the pillar, and two are possibly a heater.

## Still open

- Placing a batch grew to 1.2 s at 84 objects (79 ms at the start of
  `live1221b`).
- 30 is strong for a false one: 19 sightings, 3 viewpoints, 27 hits, 0
  misses. Not explained.
