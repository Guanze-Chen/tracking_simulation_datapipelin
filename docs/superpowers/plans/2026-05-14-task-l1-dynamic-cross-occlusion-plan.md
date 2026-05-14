# Task L1 Dynamic Cross Occlusion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate and validate one two-person dynamic crossing episode where a distractor briefly occludes the tracked target and v2 metadata marks the target as `partial_occluded` with a `dynamic_occluder`.

**Architecture:** Reuse the existing `person_partial_occlusion` event schema, v2 converter role derivation, and strict QA. Add one scenario config, generate with a broad initial event window, measure actual bbox-overlap frames, then reconvert with the calibrated overlap-only event window.

**Tech Stack:** Python 3.10, Isaac Sim 4.5 Workstation, Workstation IRA, project YAML scenario configs, existing QA and metadata converter.

---

## Files

Create:

- `configs/task_l1_dynamic_cross_001.yaml`
- `configs/task_l1_dynamic_cross_002.yaml`
- `docs/superpowers/plans/2026-05-14-task-l1-dynamic-cross-occlusion-plan.md`

Modify after generation:

- `configs/task_l1_dynamic_cross_002.yaml`: calibrate `person_partial_occlusion approx_frame_range` from observed overlap frames.
- `2026-05-12-memory.md`: record Task L1 result and next-step recommendation.

---

## Acceptance

Task L1 is an engineering candidate only if:

```text
episode QA passes
target remains visible during calibrated event window
at least one distractor overlaps target in every calibrated event frame
target_event_state=partial_occluded during calibrated event window
target_bbox_policy=required during calibrated event window
target person has occlusion_role=occluded_target
distractor has occlusion_role=dynamic_occluder
event_evidence.visible_non_target_overlap=true
event_evidence.dynamic_occluder_ids is non-empty
partial_occlusion_area_ratio <= 0.75
target and distractor both move naturally through the crossing
```

Manual video review remains the final acceptance gate.

---

## Steps

- [x] Write `configs/task_l1_dynamic_cross_001.yaml`.
- [x] Dry-run the config.
- [x] Check for residual Isaac/Kit processes and GPU compute users.
- [x] Run Isaac generation with the broad initial event window.
- [x] Compute observed target-distractor overlap ranges and area ratios from `frame_labels.jsonl`.
- [x] Reject `task_l1_dynamic_cross_001` because calibrated overlap windows did not provide a sufficient material target bbox area drop.
- [x] Write `configs/task_l1_dynamic_cross_002.yaml` using the previously successful two-person crossing geometry.
- [x] Run Isaac generation with a broad initial event window.
- [x] Compute observed target-distractor overlap ranges and area ratios from `frame_labels.jsonl`.
- [x] Update `approx_frame_range` to the strongest contiguous overlap window and reconvert existing output.
- [x] Run independent `qa_episode.py`.
- [x] Spot-check metadata roles and evidence inside/outside the calibrated window.
- [x] Run full pytest.
- [x] Update memory and this plan with evidence.

---

## Result

Status: accepted by manual video review.

Rejected:

```text
config: configs/task_l1_dynamic_cross_001.yaml
episode: datasets/task_l1_dynamic_cross_001/episodes/dynamic_cross_001
observed overlap ranges: [(144,154), (159,194)]
reason: visible overlap existed, but candidate windows did not produce a reliable material target bbox area drop under strict QA.
```

Accepted engineering candidate:

```text
config: configs/task_l1_dynamic_cross_002.yaml
episode: datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002
preview: datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002/preview/overlay.mp4
observed overlap range: [(144,165)]
calibrated approx_frame_range: [150,163]
partial_occlusion_area_ratio: 0.7360981464195226
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
qa_pass: true
```

Metadata evidence:

```text
frame 150:
  target_event_state=partial_occluded
  target_bbox_policy=required
  target role=occluded_target
  Character_01 role=dynamic_occluder
  visible_non_target_overlap=true
  dynamic_occluder_ids=["Character_01"]

frame 163:
  target_event_state=partial_occluded
  target_bbox_policy=required
  max_non_target_overlap_ratio=0.6022727272727273

frame 164:
  target_event_state=visible
  target_bbox_policy=required
  active_intended_events=[]
```

Verification:

```text
python scripts/run_scenario_set.py --config configs/task_l1_dynamic_cross_002.yaml --convert-existing --stop-on-failure
qa_pass=true

python scripts/qa_episode.py --episode-dir datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002 --json
event_success_flag=true
intended_partial_occlusion_success=true
partial_occlusion_area_ratio=0.7360981464195226

python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
102 passed in 0.69s
```

Manual review:

```text
User accepted the visual result as a valid first dynamic person-to-person partial occlusion baseline.
```
