# dome_semantic — Spec

## Purpose

Semantic map for the DOME robot (F33). Tracks confirmed object targets in
the SLAM `map` frame, so `dome_mission`'s go-to-label behavior can resolve a
label (e.g. "can") to a pose without either `dome_nav` or `dome_mission`
depending on the object-detection stack directly.

## Behaviors

- **Track**: ingest `(xyz, label, frame_num, track_id, size_est)` observations
  into a two-tier state machine — `PotentialTarget` accumulates evidence,
  `ConfirmedTarget` holds a reliable estimate once enough frames/time have
  accumulated. Association is label-constrained (a cup observation never
  merges into a can's track).
- **Record in `map` at observation time**: each detection is transformed
  `camera_link → map` at its own stamp. Stored targets are **not re-based**
  when SLAM steps `map → odom` (F36).
- **Persist across visibility gaps**: a confirmed target unseen for
  `lost_timeout_s` is marked lost (F36). It is **kept indefinitely if it
  had at least `min_keep_obs` observations**; otherwise it is deleted once
  lost, since a short burst of evidence is more likely a false confirmation
  than a real object (F37). Kept lost targets keep publishing (consumers
  judge them by `last_seen`), are drawn dimmed in RViz, and are saved.
  Same-label confirmed targets closer than the class's `merge_radius_m`
  merge into the older ID. Potentials still expire after `lost_timeout_s`.
  `to_json`/`from_json` round-trip confirmed targets across process
  restarts.
- **Publish** (later task): `SemanticTargetArray` on `/semantic/targets`, the
  contract `dome_mission` already consumes.
- **Discover** (label-free; the merged design,
  `process/02-doc/object-identification-merged-design.md`): find objects on
  the floor with no list of classes. Candidates are proposed from the depth
  image and judged from the colour image.
  - Each depth frame proposes clusters standing on the floor (the F38
    proposer).
  - **Object filter** (F43): a small classifier judges each candidate from
    its own tile, the colour pixels of the cluster and the 5 cm around it.
    The filter is strict: only an accepted candidate is kept, so one the
    colour image does not show, or a frame with no colour image, places
    nothing. It is on by default when the classifier loads (ONNX Runtime,
    rosdep key `python3-onnxruntime-pip`; the file ships in the package).
    `object_filter` switches the filtering and `classifier_views` the choice
    of views to name by score. With no classifier both are off, and
    discovery proposes from depth alone. The run record keeps each verdict
    in `candidates.jsonl`.
  - Each kept candidate is placed in `map` through the robot's pose at its
    stamp.
  - Sightings join by centre distance, under a gate sized by the object
    (0.20–0.40 m); an object is promoted at 5 sightings from 2 viewpoints.
  - An object is removed when more frames see past its place than see it
    (H1).
  - Objects on a long wall of the lidar map are set aside as structure,
    judged where the sightings of the object's usual height are.
  - **A post or column is not an object** (the user, 2026-12-29; it
    replaces the view of 2026-12-23 that a post is like a table leg). On a
    scoring sheet a post or column is a `fixed` row. TF39.14's rule, which
    keeps a post that the unknown-space test would set aside, predates this
    and has not been changed.
  - **Kept apart from Track:** no shared state, and Track's label-constrained
    association is unchanged. Discovered objects get their own output; the
    `SemanticTargetArray` contract does not change until objects have names.
  - **Naming** (H5) is off by default: it comes from an optional model
    server over HTTP: Roboflow's hosted models, reached from the robot. Outlining whole
    frames is not offered. Discovery works without the server.

## Origin

`world_tracker.py` and its pure dependency closure (`association.py`,
`class_profiles.py`, `size_estimate.py`, `targets.py`, `tracker_config.py`,
`geometry.py`) were ported from `dome_vision` (F33 T02), behavior-preserving —
same tolerances/thresholds, same test suite. One deviation: `cosine_sim` was
split out of `dome_vision`'s `embedding.py` into a small local
`embedding_similarity.py`, so this package avoids `embedding.py`'s
`torch`/`torchvision`/`cv2` dependencies (needed only by `EmbeddingExtractor`,
which stays in `dome_vision` — the tracker only ever compares
already-extracted embedding vectors, never runs extraction itself).

These modules now live in `dome_semantic/tracker/` (F44).

See `process/03-features/deferred/F33-semantic-exploration.md` and
`process/04-tasks/deferred/TF33-semantic-exploration.md` for the full feature/task
record.
