# Decisions

**Every question asked of the user that applies to dome_semantic, in one list.** Each has an id, `D` and a number. To answer, name it: "D75: yes".

- **Open** questions come first, oldest first. *Blocks* says what cannot go ahead until the answer comes, or "Nothing".
- **Answered** ones follow, in number order, each with the answer and its date.
- A question moves from the first table to the second when it is answered. Nothing is deleted.
- **Ids are this repo's own, from D1** (user, 2026-12-30). An id is never reused. **The next id is D76.** A decision in another repo's list is written with the repo: "dome2 D5".

**A trial (2026-12-30).** Every DOME repo with a `process/` folder has this file. Whether it becomes the rule in `.claude/process.md` is dome_semantic D74.

**The numbers have gaps.** Until 2026-12-30 one sequence, kept here, served every DOME repo. The questions about other repos moved to those repos' lists and were renumbered there; their old numbers are not reused here. D75 was used for a question now in dome2's list.

The definitions, measurements and options behind D1 to D58 are in `process/07-runs/decisions-2026-12-29.md` (local to the Pi, gitignored).

D64 to D72 were open in `current.md` without an id; they are numbered here, with the date they were first asked where it is known.

## Open (15)

| Id | Asked | Question | Repo | Recommended | Blocks |
|---|---|---|---|---|---|
| D64 | 2026-12-22 | TF39.9: keep the model-server client's 2 s timeout and 30 s absence window (after a call fails, the robot does not try the server again for 30 s)? | dome_semantic | No recommendation: no run has shown either figure to be wrong | Closing TF39.9, and so F39 |
| D65 | 2026-12-22 | TF39.9: `model_service/server.py` catches every exception (`except Exception`), which the style guide forbids. Narrow it to the errors the models raise? | dome_semantic | Yes | Closing TF39.9, and so F39 |
| D66 | 2026-12-23 | `room2` answer sheet: is "statue", "white block" or "small Buddha figurine" an acceptable name for the squishy doll? | dome_semantic | No recommendation: the user's judgement | Nothing. `room2`'s name score (1 right, 1 acceptable of 4) is provisional until then |
| D67 | 2026-12-23 | `room2` answer sheet: is "beer can" acceptable for the Fresca can? | dome_semantic | No recommendation: the user's judgement | Nothing. `room2`'s name score is provisional until then |
| D68 | 2026-12-23 | `room2`: is the black thing one object or two, and what is it? | dome_semantic | None: a question of fact | Scoring the three objects at the black thing in `room2` as copies or as found; a known case for joining copies (TF39.16) |
| D69 | 2026-12-23 | Answer sheets: is "table" an acceptable name for a table leg? | dome_semantic | No recommendation: the user's judgement | Nothing. Name scores where a table leg is kept are provisional |
| D70 | 2026-12-23 | `room2`: the robot's start pose is fitted, not measured (heading 14.5°, right −0.35 m, forward −0.24 m). Confirm it or give the measured one? | dome_semantic | Confirm: with it the listed things fall on their objects | Nothing. `room2`'s scores rest on the fitted pose until then |
| D49 | 2026-12-29 | Add tests for the scorer `discovery/scoring.py`, which has none, with its two edge cases recorded as today's behaviour | dome_semantic | Yes | Closing F39: its test audit (D61) would count the scorer as untested |
| D54 | 2026-12-29 | Photographs of rooms in the user's home in dome_semantic's explainers: the GitHub repository is public, eight images are tracked under `process/06-algorithms/img/`, and *Judging Candidates* adds one (uncommitted) | dome_semantic | a. Keep the new image out of git and list what the eight existing ones show | Committing the photograph in *Judging Candidates*; the eight already public stay as they are |
| D56 | 2026-12-29 | Stop cutting crops nobody reads when the filter is on and naming is off; rename one of the two classes named `Verdict` | dome_semantic | Yes for the crops; no recommendation on the rename | Nothing |
| D71 | by 2026-12-29 | Delete the abandoned `disc2` bag and map, or keep them? | dome_semantic | No recommendation | Nothing |
| D72 | by 2026-12-29 | The j3 kit's ruff hook and `/checkpoint` call `uv`, which is not on the robot. Adapt them to this repo, or install `uv`? | dome_semantic | No recommendation | Running `/checkpoint` in this repo as written |
| D60 | 2026-12-30 | Move F33, its task file and issue I01 (all can/cup detection) to `deferred/`. | dome_semantic | Yes | Nothing. F33 stays on the backlog's open list until then |
| D61 | 2026-12-30 | Audit F39's tests against TF39.11 as the next step toward closing F39. | dome_semantic | Yes | Closing F39 |
| D74 | 2026-12-30 | Add this master list to `.claude/process.md` as the rule, in place of the dated decision sheets in `process/07-runs/`? | dome_semantic, then j3 | Yes, after this trial | Nothing |

## Answered (18 rows)

| Id | Question | Repo | Recommended | Answer |
|---|---|---|---|---|
| D1 | Build the object classifier into the pipeline as a filter, as a view chooser, or not at all | dome_semantic | a. Filter and view chooser | **a** (29 Dec) |
| D2 | Run two replay checks before building (only if D1 is a) | dome_semantic | Yes | **Yes** (29 Dec) |
| D3 | Whether a post or column is an object, as a general rule | dome_semantic | a. Not an object, as a general rule | **a. Not an object** (29 Dec) |
| D12 | New: TF39.14 keeps a post in the catalogue, which D3 now contradicts | dome_semantic | a. Leave it until the filter is built | **a. Leave it** (29 Dec) |
| D13 | Fit a start pose for `hard01` and re-score its three replays (asked in chat) | dome_semantic | Yes | **No** (29 Dec) |
| D15 | Promotion rule once the filter is on | dome_semantic | a. Keep 5 sightings, 2 viewpoints | **a. Keep 5 and 2** (29 Dec) |
| D16 | Start TF43.5 (where the classifier runs: the Pi or the camera) | dome_semantic | Yes | **Decided without the step: it runs on the Pi; no analysis** (29 Dec) |
| D22 | Where the trained classifier file (3.8 MB) lives | dome_semantic | a. In the package, committed to git | **a. In the package, in git** (29 Dec); passed to the teammate building TF43.6 |
| D23 | Which library runs the classifier in the package | dome_semantic | a. ONNX Runtime | **a. ONNX Runtime** (29 Dec); export and score check in hand |
| D24 | Start TF43.6, the filter in the package | dome_semantic | Yes | **Yes** (29 Dec); in hand, built behind an interface until D22 and D23 are answered |
| D40 | Commit the F43 package code and the model file in dome_semantic, no push (asked in chat) | dome_semantic | Yes | **Yes** (29 Dec); done |
| D44 | dome_semantic: fix the stale and inaccurate module docstrings and add the missing licence lines (comments only; not the seven missing docstrings in the deprecated can/cup modules) | dome_semantic | Yes | **Yes** (29 Dec); done |
| D45 | dome_semantic's Mechanism list: keep the five explained today, add *Judging Candidates* (the filter) and *Scoring a Run*, leave the deprecated can/cup tracking unwritten | dome_semantic | Yes | **Yes** (29 Dec); the explainers are TF43.7 |
| D46 | Fix the missing final save of `objects.json` when the discovery node shuts down (a bug fix with a test) | dome_semantic | Yes | **Yes** (29 Dec); done (issue I02) |
| D47 | Rename `LiveChain` and `live_chain.py` to drop the retired word "chain" | dome_semantic | a. Rename, since TF43.7 is about to rewrite the explainers that name it | **Rename to `LabelFreeDiscoveryPipeline`** (the user's name, 29 Dec); done |
| D48 | Commit the docstring fixes (D44) and the shutdown save fix (D46) in dome_semantic, two commits, no push (asked in chat) | dome_semantic | Yes | **Yes** (29 Dec); done, two commits, the rename included |
| D55 | Commit TF43.7 and TF43.8 in dome_semantic, without the new photograph (asked in chat) | dome_semantic | Yes | **Yes** (29 Dec: "commit and push everything"); done and pushed; the photograph is not in git |
| D59 | Close F43, waiving TF43.1 (judging the tiles again after some days) and TF43.7's leftovers (PDFs, figures, the user's read). Asked in chat on 30 Dec as "D24", an id already used above | dome_semantic | Yes | **TF43.1 waived; TF43.7 waived: "Explainers (algorithms) should only be updated by explicit request"** (30 Dec) |
