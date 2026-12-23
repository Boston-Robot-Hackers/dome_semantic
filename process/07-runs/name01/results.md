# name01 — first live run with naming (2026-12-22)

Object finding with Roboflow naming on, one photo an object, driven with the
pad, about 13 m of the house. No recording was made and the photos were not
kept. 31 naming requests, no errors. At the end: 31 objects kept, 24 named.

Files: `objects.json` (the last object list), `discovery.log` (every decision
and name), `map.npz` (slam's map: `g` cells, `o` origin, `r` cell size).

## Placed objects

Placed by the user, relative to the start: (right, forward) in metres. In
`map`, x is forward and y is left.

| Object | Placed | # | Off by | Name |
|---|---|---|---|---|
| Fresca can | 0, 1 | 0 | 0.16 m | can |
| little box | 1, 1 | 7 | 0.15 m | block |
| big box | 1, 0 | 116 | 0.10 m | none: ruled out as "wall" |
| photo box | 0, -1 | 36 | 0.14 m | box |
| Diet Coke can | 1, -1 | 38 | 0.03 m | can |

**The big box** touches the end of a low wall on the lidar map (0.3 m
forward, 0.3 to 1.0 m right); together they are one 0.80 m piece, over the
0.40 m limit. The low wall itself is #106, rightly "wall".

## The user's verdicts on other finds

| # | Name given | Really |
|---|---|---|
| 50, 51 | shoe, shoe | the user's feet: right |
| 46 | pipe | probably a table leg: acceptable |
| 47 | fish tank | a small heater |
| 41 | sign | a post |
| 1 | bench | a dark corner; probably the one `disc3` named "tool" |
| 6, 34 | door, door | probably nothing there |
| 183 | none | nothing there |
| 13 | wheel | not seen by the user |

## Also seen

- A batch's placement grew from about 0.1 s to 1.0 s, at 236 objects.

## Two rules tried afterwards, offline; neither built

**1. Seen-through share.** Today an object is dropped when misses exceed hits
(50%). A limit of 25% removes #6 and #183, but also a real post and shoe
here, the photo box in `disc3` (34%), and the Diet Coke can (44%), tape
measure (29%) and little box (27%) in `sun01`. At 40% the Diet Coke can still
goes. Rejected.

**2. A box at a wall's end.** Set aside the cells under the object, and keep
it when what is left of its piece lies to one side (spread under 90°). It
brings back the big box here, and #51 in `sun01`, 0.16 m from where that run's
big box stood; but also 9 other objects here, 7 in `disc3` and 3 in `sun01`,
not identified. Not built.
