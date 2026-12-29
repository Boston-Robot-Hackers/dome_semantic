# I02 The discovery run's object list is not saved at shutdown

Raised and fixed 2026-12-29.

## Symptom

With `run_folder` set, `discovery_node` saved `objects.json` only on its
report timer (every 10 s). `candidates.jsonl` and `names.jsonl` are written as
things happen, so `objects.json` could be up to 10 s behind them.
`discovery.scoring` reads `objects.json`, so a score could miss the end of a
run.

## What has been checked

- `report()` was the only caller of `RunRecord.save_objects`.
- `main`'s `finally` went straight to `destroy_node()` on Ctrl-C (SIGINT) and
  on an external shutdown.
- A test that runs `main` with an interrupted spin found no `objects.json`.

## Fix

- `DiscoveryNode.save_object_list` holds the save, used by `report()` and by
  `main` before `destroy_node()`.
- It saves nothing without a run folder, or before the first key scan has
  started discovery, as the timer did.
- A process killed outright (SIGKILL) still keeps only the timer's last save.

Test: `test_shutdown_saves_the_object_list_once_discovery_has_started` in
`test/test_discovery_node.py`.
