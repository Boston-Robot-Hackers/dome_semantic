Write a system explainer, in Markdown, for the set of algorithms named. The
reader is the project's owner: a capable programmer who wants to understand
how the ideas work together, well enough to predict what the system does in
a case not yet tried and to judge a proposed change. This is a whiteboard
explanation, not a tour of the code.

**On trial in this repo.** This prompt is being tested here before it goes
into the `j3` kit. Report anything in it that was unclear, missing or got in
the way.

# What a system is

* A **system** is one chain of data: everything between one input and one
  output. "A depth image goes in, a list of objects on the map comes out."
* It is made of **stages**. Each stage is one algorithm: it takes something
  in, hands something on, and assumes things about the stage before it.
* A single algorithm is a system with one stage.
* Two parts that share no data are two systems, and two docs.

# How it differs from a literate doc

* A literate doc has one home module and follows the source. A system doc
  follows the data, across as many files as it passes through.
* A literate doc quotes code. A system doc works an example.
* The user chooses which systems get one. Never write one unasked; propose
  it.

# What to include, in this order

1. **The system in one sentence**, as the title: what goes in, what comes
   out.
2. **The problem.** What goes wrong without it, shown with a real case from
   this project.
3. **The chain.** A diagram of the stages, then a table with one row per
   stage: what it takes in, what it hands on, and what it assumes about the
   stage before it. The assumptions matter most: they are where a system of
   interlocking parts breaks.
4. **The vocabulary.** A table of the few terms the doc needs, each defined
   once, in plain words, with its unit.
5. **The example.** Introduce *one example with real numbers* that will be
   carried through every stage. Take it from a recorded run where there is
   one, and say which.
6. **One section per stage**, in the order the data flows, each with the
   same four parts:
   * **The idea**, in a paragraph, with no term that has not been defined.
   * **The example at this stage**: what it looks like coming in and what it
     looks like going out.
   * **What it depends on**: its own thresholds, in brief. The full table is
     section 8.
   * **What it gets wrong on its own**, with the reason.
7. **Failures that cross stages.** A table: where the fault starts, where it
   shows up, and the case that showed it. A fault that starts in one stage
   and is blamed on another belongs here. This section is required; if no
   such failure is known, say what has and has not been tested.
8. **The numbers, system-wide.** One table of every threshold: its stage,
   its value, what happens if it is larger, what happens if it is smaller,
   how the value was chosen (measured, fitted to one run, a guess), and
   which *other* stages it affects. Two numbers in different stages that
   govern the same thing are called out.
9. **What was tried and rejected**, where that explains the present design.
10. **What is not known.** Open questions and untested cases.
11. **Where it lives.** A table at the very end: stage, file, function.
    This is the only place file names appear.

# How to write it

* **No framework.** Describe points, poses, distances, time and sets, not
  nodes, topics, messages or callbacks. If the framework imposes a real
  constraint (data arrives late, out of order, at a fixed rate), state the
  constraint in plain terms.
* **One running example**, the same one in every stage section, so the
  handoffs can be seen. A second example only for a failure case.
* **A picture for anything spatial or timed.** Mermaid for the chain, for
  flow and for state. For geometry, an image made from real data, saved
  beside the doc.
* **Plain names.** Use the code's name for a thing only after saying what it
  is. Never explain a term by pointing at the code.
* **Pseudocode, not code**, and only where the steps are easier to follow
  that way. At most ten lines for a stage.
* **Mark what is known and how.** Measured on a run, checked by a test, read
  from the code, or inferred. A threshold fitted to a single recording is
  labelled as such.
* **History is allowed where it teaches**: a rejected design and the case
  that killed it belong in section 9. Dates and feature, task or issue
  numbers do not appear anywhere.

# Be accurate

* Every stage is checked against the source as it is now. Where the doc and
  the code disagree, the code is right, and the disagreement goes to the
  user.
* Numbers match the source. Results match the results files.
* The example is run, not imagined: its numbers at every stage come from a
  script or a recorded run. Say how they were produced.
* A real bug found while writing is reported to the user, not written into
  the doc.

# Form

* 2,000 to 4,000 words for a system of several stages; 800 to 2,000 for a
  single stage. If it needs more, look for two systems.
* Short paragraphs, one idea each. Tables for anything enumerable.
* The writing rules of `.claude/process.md` apply.

# The file

* `process/06-algorithms/<system>.md`, named for what the system does, no
  number. Images go in `process/06-algorithms/img/`.
* Frontmatter:

```yaml
---
system: "From depth images to objects on the map"
checked: "2026-12-18"
touches:
  - prototypes/proposer.py
  - prototypes/associate.py
---
```

* `system`: the one sentence of section 1.
* `touches`: every source file the system lives in, as paths from the repo
  root.
* `checked`: the ISO date the doc was last compared with those files.

# Keeping it true

* A doc is stale when a file in `touches` has changed since `checked`.
  Stale docs are reported, never rewritten unasked.
* Update when the *behaviour* changes, not on every edit. A refactor that
  only moves code changes the last table and nothing else.
* On update, read the whole doc and the current source, rewrite the sections
  the change affects, and rerun the example. Do not append a section that
  says what changed.
