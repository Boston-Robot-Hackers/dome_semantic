---
description: Write or update a system explainer for a set of interlocking algorithms
allowed-tools: Bash(git log *) Bash(git diff *) Bash(git ls-files *) Bash(/usr/bin/python3 *) Read Edit Write Glob Grep
---
Write or update one system explainer in `process/06-algorithms/`. These are
for the user, about the algorithms they want to understand; write one only
when asked. **On trial in this repo**, not yet part of the `j3` kit.

$ARGUMENTS names the system, in the user's words. With no argument, list the
docs that exist, say which are stale, and stop.

1. Read `.claude/algorithm.md` (the prompt).
2. Find the system's edges: its one input, its one output, and the stages
   between. Read every source file the data passes through, and the results
   files for the runs that tested it.
3. Show the user the plan before writing: the one-sentence system, the
   stages in order, the files it touches, and the example you intend to
   carry through. **Wait for the user's go.**
4. Produce the example's numbers at every stage by running the code on the
   recorded run. Keep throwaway scripts in the scratchpad, not in the repo.
5. Write the doc by applying the prompt. Make the pictures from real data.
6. Check the finished doc against the source and the prompt: every number,
   every stage's inputs and outputs, the section order, the length, and no
   file name outside the last table.
7. Report what was written, any place the code and its comments or results
   files disagree, any bug found, and anything in the prompt that was
   unclear or got in the way. Do not commit.
