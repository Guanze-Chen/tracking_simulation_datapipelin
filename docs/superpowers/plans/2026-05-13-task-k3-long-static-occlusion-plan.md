# Task K3 Long Static Occlusion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the accepted Task K2 physical static-occlusion probe into a longer single-target sequence while preserving physical validity, no target bbox during full disappearance, and evidence-based event-window calibration.

**Architecture:** Reuse the existing physical occluder schema, USD collision reporting, joint-based obstacle trace analyzer, v2 metadata, and QA checks. Add one scenario-set config that preserves K2 obstacle geometry and camera behavior, extends route/context length, then calibrates `approx_frame_range` only from generated frame-label evidence.

**Tech Stack:** Python 3.10, pytest, Isaac Sim 4.5 Workstation, Workstation IRA, project scenario YAML configs.

---

## File Structure

Create:

- `configs/task_k_static_obstacle_long_001.yaml`: long single-target static-occlusion scenario.
- `docs/superpowers/plans/2026-05-13-task-k3-long-static-occlusion-plan.md`: this execution plan.

Modify after generation:

- `configs/task_k_static_obstacle_long_001.yaml`: replace broad initial event window with observed lost range.
- `2026-05-12-memory.md`: record K3 artifacts and verification evidence.
- `docs/superpowers/specs/2026-05-13-task-k-physical-obstacle-validity-design.md`: append K3 result if generated successfully.

---

### Task 1: Add Long Scenario Config

- [ ] Create `configs/task_k_static_obstacle_long_001.yaml` by reusing K2 obstacle/camera settings.
- [ ] Use `simulation_length: 540` for longer context.
- [ ] Use the existing `straight` route template with a longer target waypoint list at `y=0.85`, outside the blocking footprint but behind the occluder from the camera view.
- [ ] Use broad initial `static_occlusion approx_frame_range: [40, 220]` only as a capture window; final window must be calibrated after generation.

### Task 2: Validate Config Before Isaac

- [ ] Run scenario dry-run:

```bash
python scripts/run_scenario_set.py --config configs/task_k_static_obstacle_long_001.yaml --dry-run
```

- [ ] Confirm route validation passes and config expands.
- [ ] Check existing Isaac/Kit processes and GPU users before launching a new run.

### Task 3: Generate Long Episode

- [ ] Run:

```bash
python scripts/run_scenario_set.py --config configs/task_k_static_obstacle_long_001.yaml --run --stop-on-failure
```

- [ ] If QA fails only because the broad event window missed the observed loss, inspect lost frames and calibrate.
- [ ] If trace/collision fails or no lost frames exist, do not accept the episode.

### Task 4: Calibrate From Evidence

- [ ] Read `annotations/frame_labels.jsonl`.
- [ ] Compute observed `target_visible=false` ranges.
- [ ] Update `approx_frame_range` to the observed lost range that represents static occlusion.
- [ ] Reconvert existing output:

```bash
python scripts/run_scenario_set.py --config configs/task_k_static_obstacle_long_001.yaml --convert-existing --stop-on-failure
```

### Task 5: Verify QA And Physical Trace

- [ ] Run independent QA:

```bash
python scripts/qa_episode.py --episode-dir datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001 --json
```

- [ ] Run trace analyzer and write report:

```bash
python scripts/analyze_obstacle_trace.py \
  --trace tmp/task_k_static_obstacle_long_001/static_obstacle_long_001/character_trace.jsonl \
  --metadata datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001/metadata.json \
  --output datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001/obstacle_trace_report.json
```

- [ ] Spot-check invisible frames inside the calibrated event window:

```text
target_visible=false
target_event_state=fully_occluded
target_bbox_policy=absent_expected
persons=[]
```

- [ ] Run full regression tests:

```bash
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

### Task 6: Document Result

- [ ] Update `2026-05-12-memory.md` with K3 paths, lost ranges, QA, trace, and preview.
- [ ] Update Task K design doc with K3 result if generation/QA/trace pass.
- [ ] Leave user visual review as the final acceptance gate for dataset expansion.

---

## Execution Result

Status:

```text
K3 generated.
Event window calibrated from observed frame evidence.
QA passed.
Obstacle trace validation passed.
Full tests passed.
User visual review pending.
```

Artifacts:

```text
config: /data/cgz/tracking_sdg/configs/task_k_static_obstacle_long_001.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_001
episode: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001
preview: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001/preview/overlay.mp4
obstacle_report: /data/cgz/tracking_sdg/tmp/task_k_static_obstacle_long_001/static_obstacle_long_001/obstacle_report.json
trace_report: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001/obstacle_trace_report.json
```

Calibrated event:

```text
observed lost ranges: [(93, 129)]
static_occlusion approx_frame_range: [93, 129]
target_lost_frame_count: 37
target_reappeared_after_loss: true
```

Final QA:

```text
frame_count: 540
target_visible_ratio: 0.9314814814814815
empty_frame_ratio: 0.06851851851851852
bbox_valid_ratio: 1.0
event_success_flag: true
failures: []
```

Physical trace:

```text
pass: true
violations: []
min_clearance_by_character.Character: 0.03831428289413452
```

Verification:

```text
python scripts/qa_episode.py --episode-dir datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001 --json
event_success_flag=true

python scripts/analyze_obstacle_trace.py --trace tmp/task_k_static_obstacle_long_001/static_obstacle_long_001/character_trace.jsonl --metadata datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001/metadata.json --output datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001/obstacle_trace_report.json
pass=true

python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
102 passed in 0.67s
```

Review note:

```text
The analyzer passes, but minimum clearance is only 0.038m. User video review should confirm no visible clipping or brushing through the obstacle before expanding this into a larger static-occlusion dataset.
```
