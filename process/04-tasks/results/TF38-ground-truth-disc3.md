# Ground-truth sheet for `disc3`

The same layout was first driven as `disc2`, from the wrong starting spot; that run was abandoned.

Given by the user by voice on 2026-12-18, transcribed by speech
recognition, and read back on the call. Positions in metres; heights
approximate.

| # | Object | x | y | Height |
|---|---|---|---|---|
| 1 | Fresca can A | 0 | 1 | about 12 cm (a can) |
| 2 | Little box | 1 | 1 | about 6 cm |
| 3 | Fresca can B | 1 | 0 | about 12 cm (a can) |
| 4 | Photo box | 0 | -1 | about 5 cm |
| 5 | Red block | 2 | 0 | about 20 cm |
| 6 | Diet Coke can | 2 | -1 | about 12 cm (a can) |

## The frame

The same as `disc1`'s sheet (`TF38-ground-truth.md`):

- **(0, 0) is a mark on the floor.**
- **Standing on the mark: y points ahead, x points to the right.**
- **The robot starts on the mark, facing along +y** (the user confirmed,
  2026-12-18). **The mark was at the robot's front, not its centre** (the
  user, after the run): the robot's centre started about 0.17 m behind
  (0, 0), at sheet (0, −0.17). The 0.17 m is measured from the run, not
  from the robot.

In the `map` frame, map (x, y) = (sheet y, −sheet x).

## Notes

- **Two Fresca cans,** 1.4 m apart: open-ended discovery should keep them
  as two objects.
- **Fresca can A is 1 m straight ahead at the start,** so it is in view
  from the first frame.
- **The little box and the photo box are 5 to 6 cm tall,** just above the
  proposer's 4 cm floor cut, like `disc1`'s blue ball.
- **The nearest pairs are 1 m apart,** so this layout does not test close
  pairs or objects in a row.
- **The can heights are assumed,** not given.
