# Task L2-C Identity Interference Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add first-class metadata and QA support for `identity_interference`, then generate a two-person close-proximity episode that is not labeled as partial occlusion.

**Architecture:** Extend the v2 event schema with identity roles and frame-local proximity evidence. Keep occlusion semantics unchanged. QA validates intended identity interference from actual visible target/confuser bboxes and sustained distance evidence.

**Tech Stack:** Python 3.10, pytest, Isaac Sim 4.5 Workstation, Workstation IRA output conversion, YAML scenario configs.

---

## Files

Modify:

- `tracking_sdg/event_schema.py`: add identity role constants, identity role assignment, center-distance/IoU evidence.
- `tracking_sdg/ira_output.py`: apply identity roles during conversion and expose `person_identity_roles` in metadata taxonomy.
- `tracking_sdg/qa.py`: validate `identity_role`, evidence keys, and intended `identity_interference` windows.
- `tests/test_event_schema.py`: cover role/evidence derivation.
- `tests/test_ira_output.py`: cover IRA conversion semantics for `identity_interference`.
- `tests/test_qa.py`: cover passing and failing identity interference QA.
- `2026-05-12-memory.md`: record L2-C implementation and generated candidate result.

Create:

- `docs/superpowers/specs/2026-05-14-task-l2c-identity-interference-design.md`
- `docs/superpowers/plans/2026-05-14-task-l2c-identity-interference-plan.md`
- `configs/task_l2_identity_interference_001.yaml`

## Steps

- [x] Write failing schema tests for `apply_identity_roles` and identity evidence.
- [x] Run targeted tests and confirm the new tests fail before implementation.
- [x] Implement identity roles and evidence in `tracking_sdg/event_schema.py`.
- [x] Write failing QA tests for accepted identity interference and distance/window failures.
- [x] Implement intended identity interference QA in `tracking_sdg/qa.py`.
- [x] Write failing IRA conversion test for `identity_interference` v2 output.
- [x] Update `tracking_sdg/ira_output.py` to apply identity roles and metadata taxonomy.
- [x] Run `pytest tests/test_event_schema.py tests/test_qa.py tests/test_ira_output.py -q`.
- [x] Run full `python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache`.
- [x] Create L2-C candidate configs from the same-direction walking geometry.
- [x] Run dry runs for the L2-C configs.
- [x] Check for residual Isaac/Kit processes and GPU jobs before launch.
- [x] Run L2-C scenario candidates 001-003.
- [x] Analyze `frame_labels.jsonl` for target/confuser center-distance ranges and calibrate `approx_frame_range`.
- [x] Reconvert existing raw output with the calibrated event window.
- [x] Run episode QA and spot-check metadata frames.
- [x] Update memory docs with result, evidence, and next recommendation.

## Acceptance

```text
tests pass
episode QA passes
target remains visible during identity_interference
target_event_state=visible during identity_interference
target_bbox_policy=required during identity_interference
identity_confuser_count >= 1 in every event frame
min_identity_confuser_distance_px <= 120
manual review sees close sustained ID interference, not a mislabeled occlusion
```

## Result

Status: engineering candidate generated and QA-passed; pending user video review.

Implementation result:

```text
tracking_sdg/event_schema.py:
  added PERSON_IDENTITY_ROLES
  added apply_identity_roles()
  added identity evidence keys

tracking_sdg/ira_output.py:
  applies identity roles during conversion
  writes person_identity_roles taxonomy

tracking_sdg/qa.py:
  validates identity_role in v2 frames
  validates intended identity_interference windows
  reports intended_identity_interference_success
  reports min_identity_confuser_distance_px
```

Verification:

```text
red tests before implementation:
  missing apply_identity_roles
  missing intended_identity_interference_success
  missing identity_role in IRA conversion

targeted after implementation:
  8 passed in 0.17s

related modules:
  31 passed in 0.28s

full suite:
  107 passed in 0.70s
```

Generated candidates:

```text
001:
  follow_distance: 1.55
  lateral offset: 0.75m
  result: rejected, nearest center distance 173.934px; no <=120px window

002:
  follow_distance: 1.55
  lateral offset: 0.50m
  result: rejected, only short <=120px windows [(26,35), (140,145)]

003:
  follow_distance: 1.80
  lateral offset: 0.50m
  result: accepted engineering candidate after calibration
```

Accepted engineering candidate:

```text
config snapshot: configs_l2c/task_l2_identity_interference_003.yaml
runtime config used: /tmp/task_l2_identity_interference_003.yaml
dataset: datasets/task_l2_identity_interference_003/episodes/identity_interference_003
preview: datasets/task_l2_identity_interference_003/episodes/identity_interference_003/preview/overlay.mp4
calibrated identity_interference approx_frame_range: [137,220]
frame_count: 300
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
intended_identity_interference_success: true
min_identity_confuser_distance_px: 98.7484177088423
overlap_ranges: []
qa_pass: true
```

Metadata spot check:

```text
frame 136:
  active_intended_events: []
  identity roles: none / none
  distance: 121.594
  visible_non_target_overlap: false

frame 137:
  target_event_state: visible
  target_bbox_policy: required
  active_intended_events: ["identity_interference"]
  target identity_role: tracked_target
  Character_01 identity_role: identity_confuser
  occlusion roles: none / none
  distance: 116.023
  visible_non_target_overlap: false

frame 180:
  distance: 110.908
  identity_confuser_count: 1

frame 220:
  distance: 111.993
  identity_confuser_count: 1

frame 221:
  active_intended_events: []
  identity roles: none / none
```

Note:

```text
The normal configs/ directory is root-owned and not writable for creating new files.
Candidate configs were persisted under configs_l2c/ for this run.
If configs/ should remain the canonical location, fix directory ownership before moving these files.
```
