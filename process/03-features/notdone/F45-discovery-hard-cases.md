# F45 — Label-free discovery: the hard cases left open by F39

**Priority**: Medium (unranked; only the user ranks, in dome2's `stack/backlog-rank.md`)

**Date Created:** 2026-12-30

**Done:** no

**Tasks File Created:** yes

**Tests Written:** no

**Test Passing:** no

**Description**: F39 closed with label-free discovery running live, with
names and the object-or-not network (F43). On the hard-case recording
`room2hard` it keeps 5 to 8 of 12 listed things. This feature holds what
F39 left open: the cases the existing pipeline gets wrong, and the
proposals F39 did not build. **Nothing here is approved to start;** each
step waits on the user.

## Why

- **Four listed things are never kept** on `room2hard`, at any choice of
  frames: a glass paperweight, a book leaning against a wall, a little
  statue, and the brick that touches a can (`TF39-results.md`).
- **Four are kept at some frame offsets and not at others:** the tape
  dispenser, the little wooden box, the can by the chair, the can with the
  brick.
- **Names are wrong about half the time** on the hard cases (of 6 kept
  live: 2 right, 1 acceptable, 3 wrong).
- **One thing is often several objects,** and a thing that moves during a
  run becomes two.

## Scope

- **Two touching things as two objects** (the can against the brick).
- **The three things missed** live and replayed.
- **A low thing far away:** the 7 cm box at 5 m is seen through about as
  often as it is seen, at one depth image in five and at one in three.
- **Copies of one thing** (from TF39.16), which waits on a recording with
  known copies.
- **Better names:** voting over views, and a check of the name with CLIP
  (from TF39.13).
- **Appearance as a second proposer** (from TF39.8), on hold: it needs
  whole frames outlined, which Roboflow's hosted models do not do.
- **The final comparison** of the baseline against the existing pipeline
  on the hard-case recordings (from TF39.10).
- **On the robot: an object taken away disappears.** Tested in F39, never
  shown live.

## How every change is judged

**At all five frame offsets.** The node uses one depth image in five, and
the choice of which five moves the `room2hard` score between 5 and 8 of
12. One replay is good to about 2 of 12, so a change is replayed at each
offset (`prototypes/proto-6/replay_variants.py`, about 12 minutes on the
Pi) and judged on all five.

## Out of scope

- The object-or-not network itself (F43, closed), and its cost a frame.
- Can/cup detection (deprecated 2026-12-28).
- Ranking: only the user changes the rank file.

## How to Demo

**Setup**: the robot on a mark that is the answer sheet's origin, the
`room2hard` things on the floor, `dm discover MAP=<new>` running.

**Steps**:
1. Drive past each thing from two sides.
2. Take one thing away half way through and drive past its place again.
3. Score the run against the sheet, and replay its bag at the five offsets.

**Expected output**: more of the 12 listed things kept than F39's 5 to 8,
at every offset; the can and the brick as two objects; the thing taken
away gone from the list.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
