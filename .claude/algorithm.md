Explain how a functionality works. A functionality is the code that solves
one broad goal, such as generic object recognition or localization. It is
made of a cohesive set of algorithms and data structures. Some are specific
to this project, but often they borrow from known computer science: image
processing, decision trees, geometry and trigonometry, and so on. Explain the
broader goal in further detail, then the functionality. Then explain the key
data structures, with unnecessary detail removed so that what remains is the
essence. Then explain the individual algorithms.

The reader is a knowledgeable software engineer. Don't explain common data
structures or algorithms (a linked list, a hash table, a bitmap) or common
mathematical operations.

Write it like a short conference paper: enough detail that a reader could
rebuild the method and predict its behaviour, and nothing below that. Leave
out what a competent reader would assume, what doesn't change the results,
and anything the code already records.

# What a functionality is

* A **functionality** is one chain of data, from its inputs to one output:
  "depth images and the robot's path go in, a list of objects on the map
  comes out." Inputs may join at any stage.
* It is made of **stages**. Each stage is one algorithm: it takes something
  in, hands something on, and assumes things about what it receives.
* A single algorithm is a functionality with one stage.
* Two parts that share no data are two functionalities, and two docs.

# What to include, in this order

1. **Title and abstract.** The title is the functionality in one sentence:
   what goes in, what comes out. The abstract, three or four sentences, adds
   the method and how well it works.
2. **The problem.** What goes wrong without it, shown with a real case from
   this project. One paragraph.
3. **The chain.** A diagram of the stages, then a table with one row per
   stage: what it takes in, what it hands on, and what it assumes about what
   it receives. The assumptions matter most: they are where interlocking
   parts break.
4. **One section per stage**, in the order the data flows, each with:
   * **The idea**, in a paragraph.
   * **The data structures**, with a diagram if necessary. Remove unneeded
     detail.
   * **The specific algorithms**, again without unnecessary detail. They can
     be written in Python, but not meant to be executed.
   * **What it depends on**: only the thresholds that decide the outcome,
     each with its value and how it was chosen (measured, fitted to one run,
     a guess).
   * **What it gets wrong on its own**, with the reason.
5. **Where it lives.** A table at the very end: stage, file, function.
   This is the only place file names appear.

# How to write it

* **No framework.** Describe points, poses, distances, time and sets, not
  nodes, topics, messages or callbacks. If the framework imposes a real
  constraint (data arrives late, out of order, at a fixed rate), state the
  constraint in plain terms.
* **Data structures before algorithms.** Every name the pseudocode uses
  (an input, an intermediate, an output, a field) is described first, under
  that exact name: what it holds,
  its shape and units, and what a missing or empty value means. Show it with
  a small diagram, simplified, with real values from a run where possible; a
  schematic is labelled as one. Made-up function names in pseudocode are
  fine; made-up data is not.
* **Plain reasons, not locations.** When a rule names a place or a number
  (an image edge, a margin), say first what it is for, then where.
* **Pictures the reader can read at a glance**, made from real data. Show
  what the robot saw as a photograph with overlays, not as a false-colour
  depth map; show positions on the floor plan the reader knows. Every mark
  is explained in the caption.
* **Define each term once**, inline where it is first used, in plain words,
  with its unit. Use the code's name for a thing only after saying what it
  is. Never explain a term by pointing at the code.
* **Mark what is known and how.** Measured on a run, checked by a test, read
  from the code, or inferred. A threshold fitted to a single recording is
  labelled as such.
* **No history**, except a rejected design whose failure explains the
  present one, in a sentence or two in its stage. No dates or feature, task
  or issue numbers; recording names are fine.

# Be accurate

* Every stage is checked against the source as it is now. Where the doc and
  the code disagree, the code is right, and the disagreement goes to the
  user.
* Numbers match the source. Results match the results files.
* Any number from a run comes from a script or a recorded run, not
  imagined. Say which.
* A real bug found while writing is reported to the user, not written into
  the doc.

# Form

* About 2,500 words of prose for several stages; about 1,000 for one.
  Diagrams, pseudocode and tables are not counted. A target, not a limit:
  explaining the data structures fully comes before staying under it. Cut
  repetition and detail below the paper's level, never a data structure.
* Short paragraphs, one idea each. Tables for anything enumerable.
* The writing rules of `.claude/process.md` apply.

# The file

* `process/06-algorithms/<functionality>.md`, named for what it does.
  Images go in `process/06-algorithms/img/`.
* Frontmatter: `system` (the title sentence), `touches` (every source file
  the functionality lives in, as paths from the repo root), `checked` (the
  commit the doc was last compared against).
* A doc is stale when `git diff <checked> -- <touches>` shows a change in
  behaviour. Stale docs are reported, never rewritten unasked.
