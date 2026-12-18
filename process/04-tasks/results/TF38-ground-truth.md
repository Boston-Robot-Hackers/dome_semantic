# TF38.2 — Ground-truth sheet

Given by the user by voice on 2026-12-18, transcribed by speech
recognition. **Read back to the user, who confirmed it the same day**
("you have it all correct"): the positions, the frame, and the objects
lying beside and behind the robot at the start. Positions in metres.

| # | Object | x | y |
|---|---|---|---|
| 1 | Blue ball | 0 | -1 |
| 2 | Box ("little box" in the first telling) | 1 | -1 |
| 3 | Diet Coke can | 1.5 | -1 |
| 4 | Middle box | 1.5 | 0 |
| 5 | Fresca can | 0.95 | 0 |

## The frame (the user, by voice, 2026-12-18)

- **(0, 0) is a mark on the floor.**
- **Standing on the mark: y points ahead, x points to the right.**
- **The robot starts on the mark, facing the same way,** so along +y.
- **These five are all the objects** ("that's all").

## The same positions in the robot's starting frame

ROS convention: x ahead of the robot, y to its left. So robot x is the
sheet's y, and robot y is minus the sheet's x.

| # | Object | Ahead | Left | Where that is |
|---|---|---|---|---|
| 1 | Blue ball | -1 | 0 | 1 m straight behind |
| 2 | Box | -1 | -1 | behind, to the right |
| 3 | Diet Coke can | -1 | -1.5 | behind, to the right |
| 4 | Middle box | 0 | -1.5 | level with the robot, to the right |
| 5 | Fresca can | 0 | -0.95 | level with the robot, to the right |

**No object is ahead of the robot at the start,** as the user intends. It
sees none of them until it turns.

## Not yet known

- **Each object's rough height.**

## Notes

- **The box and the can are 0.5 m apart,** on one line with the ball. That
  is the close pair a loose association gate would merge (design note,
  section 8: the gate starts at about 0.3 m).
- **The first telling on the call matches rows 4 and 5:** "can at (1, 0)"
  is the Fresca can and "box at (1.5, 0)" the middle box.
- **The middle box was first given at (2, 0),** then corrected by the user
  to (1.5, 0).
- **Two rows of objects, 1 m apart:** the ball, box and Diet Coke can at
  y = -1; the Fresca can and middle box at y = 0.
- **Two close pairs, each 0.5 m apart:** box and Diet Coke can; Fresca can
  and middle box.
- **The Fresca can was corrected to (0.95, 0)** by the user on 2026-12-18,
  after the first proposer run found nothing can-sized at (1, 0).
