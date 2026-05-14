# Task G Occlusion Lost-Reappear Event Semantics Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add explicit event semantics for target occlusion, out-of-view disappearance, and reappearance so frames without target boxes are represented correctly in annotations and QA.

**Architecture:** Keep YOLO labels as visible-object-only outputs. Add event state fields to `annotations/frame_labels.jsonl` and metadata/QA summaries using intended event windows from scenario specs. Treat physical route tuning as a separate validation step after the annotation semantics are reliable.

**Tech Stack:** Python 3, existing Workstation IRA converter, scenario-set runner, QA module, PyYAML scenario specs.

---

## Design Decisions

- `labels/*.txt` records only visible boxes. If the target is fully occluded or out of view, that frame has no target label.
- `annotations/frame_labels.jsonl` records semantic state even when no target bbox exists.
- Per-frame fields:
  - `target_visible`: existing boolean from target bbox presence.
  - `target_event_state`: `visible`, `occluded`, `out_of_view`, `lost`, or `reappearing`.
  - `active_intended_events`: intended event types whose approximate frame window contains the frame.
- Metadata keeps the scenario-level `intended_events` list.
- QA should detect whether lost-style intended events actually contain at least one target-invisible frame and a later visible frame.
- Current Task F episodes should remain valid; their `turn` intended events do not require target loss.

## Initial Event Type Mapping

```text
static_occlusion -> occluded
corner_disappear -> out_of_view
out_of_view -> out_of_view
lost_reappear -> lost
distractor_crossing -> visible unless target bbox disappears
turn -> visible unless target bbox disappears
```

If an invisible frame has no active intended event, use `lost`.

When target becomes visible immediately after one or more invisible frames, mark that visible frame as `reappearing`.

## Task 1: Add Event Semantics To IRA Conversion

**Files:**

- Modify: `tracking_sdg/ira_output.py`
- Modify: `tracking_sdg/workstation_pipeline.py`
- Modify: `tracking_sdg/scenario_runner.py`
- Modify: `tests/test_ira_output.py`

- [ ] Write a failing test with three frames: target visible, target absent, target visible.
- [ ] Pass `intended_events=[{"type": "corner_disappear", "approx_frame_range": [1, 1]}]` into conversion.
- [ ] Assert frame 1 has `target_visible=false`, `target_event_state="out_of_view"`, no target bbox, and an empty YOLO label file.
- [ ] Assert frame 2 has `target_event_state="reappearing"`.
- [ ] Add `intended_events` to `WorkstationIraEpisodeRequest` and pass it into conversion.
- [ ] Add scenario runner request construction for intended events.

## Task 2: Add Lost/Reappear QA

**Files:**

- Modify: `tracking_sdg/qa.py`
- Modify: `tests/test_qa.py`

- [ ] Add QA fields:
  - `target_lost_frame_count`
  - `target_reappeared_after_loss`
  - `intended_lost_event_success`
- [ ] For intended events of type `static_occlusion`, `corner_disappear`, `out_of_view`, or `lost_reappear`, require:
  - at least one invisible target frame inside the intended window,
  - a later target-visible frame after the first invisible frame.
- [ ] Do not apply this requirement to `turn` or `distractor_crossing`.

## Task 3: Add Task G Scenario Config Skeleton

**Files:**

- Create: `configs/task_g_events_mvp_001.yaml`

- [ ] Add `corner_disappear_probe_001`.
- [ ] Add `static_occlusion_probe_001`.
- [ ] Keep routes deterministic and short.
- [ ] Mark these as probe scenarios until visual validation confirms real geometry-caused loss.

## Task 4: Verification

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python -m pytest tests -q
python scripts/run_scenario_set.py --config configs/task_g_events_mvp_001.yaml --dry-run
```

Expected:

```text
tests pass
dry-run prints Task G event probe episodes
```

## Task 5: Physical Event Validation

After semantics pass, run one probe episode at a time and inspect preview:

```bash
python scripts/run_scenario_set.py --config configs/task_g_events_mvp_001.yaml --run --skip-existing --stop-on-failure
```

If target never disappears, adjust waypoints or scene geometry. Do not fake physical occlusion in final dataset metadata; only mark probe failures until the preview and QA confirm target loss/reappearance.

## First Execution Result

Implemented:

- `target_event_state` and `active_intended_events` in converted frame labels.
- `intended_events` passthrough from scenario specs into conversion.
- Lost/reappear QA fields:
  - `target_lost_frame_count`
  - `target_reappeared_after_loss`
  - `intended_lost_event_success`
- `configs/task_g_events_mvp_001.yaml` probe config.

Verification:

```text
python -m pytest tests -q
52 passed, 1 warning
```

Physical probe:

```text
corner_disappear_probe_001
frame_count: 300
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
target_lost_frame_count: 0
intended_lost_event_success: false
```

Failure reason:

```text
intended lost event corner_disappear has no target-invisible frame in [120, 210]
```

Conclusion:

The semantics and QA guardrails are working, but the current route does not create real target loss. The next Task G slice should tune physical route/camera/scene placement until QA observes at least one invisible target frame followed by reappearance.

## Command Preservation Fix

Root cause:

- The official Agent SDG scheduler overwrote `people_command.txt` during every Isaac run.
- Source: `/data/cgz/isaacsim/tools/agent_sdg/sdg_scheduler.py`.
- `AgentSDG.run()` calls `_gen_random_commands()` after setup.
- `_gen_random_commands()` calls `generate_random_commands()` and `save_commands()` when `character.command_file` exists.

Implemented fix:

- Added wrapper flag `--preserve-command-file` in `scripts/sdg_scheduler_profiled.py`.
- When enabled, the wrapper patches `AgentSDG._gen_random_commands()` to no-op.
- `tracking_sdg/workstation_ira.py` now passes this flag by default.
- No files in the Isaac Sim installation were modified.

Regression coverage:

```text
tests/test_sdg_scheduler_profiled.py
tests/test_workstation_ira.py
```

Verification:

```text
python -m pytest tests -q
54 passed, 1 warning
```

Isaac smoke:

```text
task_g_command_preserve_smoke_001
people_command.txt remained:
Character_01 GoTo 0.000 0.000 0.000 3.000 0.000 0.000 3.000 2.000 0.000 _
```

## Rerun After Command Fix

Command:

```bash
python scripts/run_scenario_set.py --config configs/task_g_events_mvp_001.yaml --run --stop-on-failure
```

Result:

```text
corner_disappear_probe_001
frame_count: 300
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
target_lost_frame_count: 0
target_reappeared_after_loss: false
intended_lost_event_success: false
failure: intended lost event corner_disappear has no target-invisible frame in [120, 210]
```

Frame-label analysis:

```text
target_event_state: visible for all 300 frames
target bbox center x range: 316.0 to 323.5 px
target bbox area range: 18000.0 to 23940.0 px^2
```

Updated conclusion:

- Command overwrite is fixed.
- The remaining failure is physical/viewpoint behavior.
- The current `target-joint` camera locks the target in the center of the image, so a route corner alone cannot create disappearance.

## Task 6: Follow-Lag Physical Loss Probe

Goal:

Create a real out-of-view disappearance by simulating a delayed robot follower camera. The camera should use a previous target joint pose for placement/look-at while the target keeps moving on the current frame.

Design:

- Add `follow_frame_lag` to scenario follow-camera config.
- Default to `0` so Task F behavior stays unchanged.
- Pass it through `ScenarioSetSpec -> WorkstationIraEpisodeRequest -> build_workstation_ira_command -> sdg_scheduler_profiled.py`.
- In `target-joint` follow mode, keep a short history of target joint poses/forward vectors and place the camera from a lagged entry.
- Keep labels and QA based on actual bboxes only. Do not synthesize disappearance in metadata.

Initial probe values:

```text
follow_frame_lag: 90 or 120
follow_distance: keep baseline 1.6 first
camera_height: keep baseline 0.45 first
look_at_height: keep baseline 1.2 first
```

If follow lag still keeps the target visible, the next slice should add a deterministic physical occluder to the stage and validate that IRABasicWriter suppresses the target bbox when fully blocked.

## Task 6 Execution Result

Implemented:

- `follow_frame_lag` in scenario config parsing, episode requests, Workstation IRA command construction, CLI command path, and `scripts/sdg_scheduler_profiled.py`.
- Lagged target-joint history for `target-joint` follow mode.
- Default `follow_frame_lag: 0` so Task F baseline behavior is unchanged.
- Task G config uses `follow_frame_lag: 150`.
- Agent SDG runtime character-name mapping: logical first target maps to actual `Character`, second character maps to `Character_01`.
- `scripts/run_scenario_set.py --convert-existing` to re-convert existing raw IRA output after event-window tuning without relaunching Isaac.

Physical result after rerun and conversion:

```text
dataset: /data/cgz/tracking_sdg/datasets/task_g_events_mvp_001
episode_count: 2
pass_count: 2
fail_count: 0
```

Observed lost windows from frame labels:

```text
corner_disappear_probe_001: [205, 218], 14 lost frames
static_occlusion_probe_001: [206, 245], 40 lost frames
```

QA summary:

```text
corner_disappear_probe_001:
  target_visible_ratio: 0.9533333333333334
  empty_frame_ratio: 0.04666666666666667
  intended_lost_event_success: true

static_occlusion_probe_001:
  target_visible_ratio: 0.8666666666666667
  empty_frame_ratio: 0.13333333333333333
  intended_lost_event_success: true
```

Final verification:

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
57 passed in 0.45s

python scripts/qa_episode.py --dataset-dir datasets/task_g_events_mvp_001/episodes --json
corner_disappear_probe_001: event_success_flag=true, target_lost_frame_count=14
static_occlusion_probe_001: event_success_flag=true, target_lost_frame_count=40
```

Static event-window adjustment:

```text
static_occlusion approx_frame_range: [206, 245]
```

Reason:

- The first static probe did produce real target-invisible frames, but they occurred at `[206, 245]`, not the original `[110, 200]`.
- Re-conversion with `--convert-existing` rewrote `active_intended_events` and `target_event_state` so labels and metadata align with the actual observed lost window.

## Remaining Caveat And Next Phase

The current Task G result proves the annotation/QA semantics and actual bbox absence/reappearance path. It does not yet prove a clean static-obstacle occlusion event.

Next phase should focus on event quality:

- Add deterministic occluder geometry or choose a warehouse aisle/corner where the target is blocked by scene geometry rather than only leaving the camera FOV.
- Separate `out_of_view` and `occluded` QA checks if IRABasicWriter exposes a reliable occlusion signal such as `occlusionRatio`.
- Keep YOLO labels visible-object-only.
- Do not mark frames as occluded unless the bbox is actually absent or the writer reports reliable full occlusion.
- Preserve `follow_frame_lag` as a useful physical mechanism for disappearance/reappearance, but do not rely on it as the only static occlusion mechanism.

Useful commands:

```bash
python scripts/run_scenario_set.py --config configs/task_g_events_mvp_001.yaml --convert-existing
python scripts/qa_episode.py --dataset-dir datasets/task_g_events_mvp_001/episodes --json
python -m pytest tests -q
```
