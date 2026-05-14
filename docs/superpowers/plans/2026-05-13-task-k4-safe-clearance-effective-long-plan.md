# Task K4 Safe-Clearance Effective-Long Static Occlusion Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the K3 long static-occlusion sample with a physically safer and more useful long sequence: larger clearance around the obstacle and less idle tail.

**Architecture:** Keep the existing physical obstacle pipeline unchanged. Add a new scenario config that moves the target route farther from the obstacle footprint, positions the static occluder on the camera-to-target line instead of near the walking path, and uses post-occlusion waypoints to keep the target moving after reappearance.

**Tech Stack:** Python 3.10, Isaac Sim 4.5 Workstation, Workstation IRA, project YAML scenario configs, existing QA and obstacle trace analyzer.

---

## Files

Create:

- `configs/task_k_static_obstacle_long_002.yaml`
- `docs/superpowers/plans/2026-05-13-task-k4-safe-clearance-effective-long-plan.md`

Modify after generation:

- `configs/task_k_static_obstacle_long_002.yaml`: calibrate `approx_frame_range` from observed lost frames.
- `2026-05-12-memory.md`: record result and user-facing interpretation.
- `docs/superpowers/specs/2026-05-13-task-k-physical-obstacle-validity-design.md`: append K4 result if it passes.

---

## Acceptance

K4 is accepted as an engineering candidate only if:

```text
episode QA passes
obstacle trace pass=true
target_lost_frame_count > 0
target_reappeared_after_loss=true
target_bbox_policy=absent_expected during full static occlusion
min_clearance_by_character.Character >= 0.20m
effective moving frames >= 240, or idle tail <= 120 frames
```

Manual video review remains the final visual acceptance gate.

---

## Steps

- [ ] Write `configs/task_k_static_obstacle_long_002.yaml`.
- [ ] Dry-run the config.
- [ ] Check for residual Isaac/Kit processes and GPU compute users.
- [ ] Run Isaac generation.
- [ ] Measure observed lost ranges, trace clearance, moving-frame count, and idle tail.
- [ ] If the event exists and clearance/motion metrics pass, calibrate `approx_frame_range` and reconvert existing output.
- [ ] Run independent QA, obstacle trace analyzer, and full pytest.
- [ ] Update memory, K4 plan, and Task K design docs.

---

## Execution Result

Status:

```text
long_002 generated but rejected for clearance.
long_003 generated and accepted as engineering candidate.
Event window calibrated from observed frame evidence.
QA passed.
Obstacle trace validation passed.
Movement metrics passed.
Full tests passed.
User visual review pending.
```

Rejected candidate:

```text
config: /data/cgz/tracking_sdg/configs/task_k_static_obstacle_long_002.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_002
observed lost ranges: [(129, 168)]
moving_frame_count: 325
idle_tail: 91
min_clearance_by_character.Character: 0.18303004264831535
reason: below 0.20m clearance floor
```

Accepted engineering candidate:

```text
config: /data/cgz/tracking_sdg/configs/task_k_static_obstacle_long_003.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_003
episode: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003
preview: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003/preview/overlay.mp4
obstacle_report: /data/cgz/tracking_sdg/tmp/task_k_static_obstacle_long_003/static_obstacle_long_003/obstacle_report.json
trace_report: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003/obstacle_trace_report.json
```

Final metrics:

```text
frame_count: 420
observed lost ranges: [(109, 168)]
static_occlusion approx_frame_range: [109, 168]
target_lost_frame_count: 60
target_reappeared_after_loss: true
target_visible_ratio: 0.8571428571428571
empty_frame_ratio: 0.14285714285714285
bbox_valid_ratio: 1.0
moving_frame_count: 309
idle_tail: 107
movement_total_xy: 10.88m
min_clearance_by_character.Character: 0.2293978977203368
```

Verification:

```text
python scripts/qa_episode.py --episode-dir datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003 --json
event_success_flag=true
target_lost_frame_count=60
intended_lost_event_success=true

python scripts/analyze_obstacle_trace.py --trace tmp/task_k_static_obstacle_long_003/static_obstacle_long_003/character_trace.jsonl --metadata datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003/metadata.json --output datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003/obstacle_trace_report.json
pass=true

python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
102 passed in 0.66s
```
