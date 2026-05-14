# Task L2-B Parallel Dynamic Occlusion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate and validate one same-direction two-person partial occlusion episode where a nearby moving distractor partially occludes the tracked target and v2 metadata marks `partial_occluded`.

**Architecture:** Reuse the existing scenario YAML, Workstation IRA runner, v2 metadata converter, and strict QA. No Python behavior change is planned for the first candidate; the work is a controlled new config plus evidence-based event-window calibration.

**Tech Stack:** Python 3.10, Isaac Sim 4.5 Workstation, Workstation IRA People commands, YAML scenario configs, existing QA and preview tooling.

---

## Files

Create:

- `configs/task_l2_parallel_occlusion_001.yaml`
- `configs/task_l2_parallel_occlusion_002.yaml`
- `configs/task_l2_parallel_occlusion_003.yaml`
- `configs/task_l2_parallel_occlusion_004.yaml`
- `configs/task_l2_parallel_occlusion_005.yaml`
- `docs/superpowers/specs/2026-05-14-task-l2b-parallel-dynamic-occlusion-design.md`
- `docs/superpowers/plans/2026-05-14-task-l2b-parallel-dynamic-occlusion-plan.md`

Modify after generation:

- `configs/task_l2_parallel_occlusion_005.yaml`: calibrate `person_partial_occlusion approx_frame_range` from observed overlap frames.
- `2026-05-12-memory.md`: record L2-B result, evidence, and next recommendation.

---

## Acceptance

L2-B is an engineering candidate only if:

```text
episode QA passes
target_visible_ratio == 1.0
target remains visible during calibrated event window
target bbox is present during calibrated event window
every calibrated event frame has visible target/distractor bbox overlap
target_event_state=partial_occluded during calibrated event window
target_bbox_policy=required during calibrated event window
target person has occlusion_role=occluded_target
distractor has occlusion_role=dynamic_occluder
event_evidence.visible_non_target_overlap=true
event_evidence.dynamic_occluder_ids includes Character_01
partial_occlusion_area_ratio <= 0.75
manual video review confirms same-direction nearby walking, not a fake crossing or path intersection
```

---

## Steps

- [x] Create `configs/task_l2_parallel_occlusion_001.yaml` with a broad initial event window.
- [x] Run `python scripts/run_scenario_set.py --config configs/task_l2_parallel_occlusion_001.yaml --dry-run`.
- [x] Check for residual Isaac/Kit processes before launching generation.
- [x] Run `python scripts/run_scenario_set.py --config configs/task_l2_parallel_occlusion_001.yaml --run --stop-on-failure`.
- [x] Compute actual target/distractor overlap ranges from `frame_labels.jsonl`.
- [x] Reject 001 because the route hit navmesh failures and produced only 4 weak overlap frames.
- [x] Create and run 002 with closer same-direction lateral approach.
- [x] Reject 002 because it caused mid-route nav errors and did not meet the material bbox area-drop threshold.
- [x] Create and run 003 with a physically safer parallel lane.
- [x] Reject 003 because the target-follow camera produced zero bbox overlap.
- [x] Create and run 004 with the distractor lagging the target so it sits between camera and target.
- [x] Reject 004 because overlap improved but did not meet the material bbox area-drop threshold.
- [x] Create and run 005 with closer follow distance and a lagging same-direction distractor.
- [x] Select the strongest contiguous overlap window that satisfies `partial_occlusion_area_ratio <= 0.75`.
- [x] Update `configs/task_l2_parallel_occlusion_005.yaml` with calibrated `approx_frame_range: [185,191]`.
- [x] Run `python scripts/run_scenario_set.py --config configs/task_l2_parallel_occlusion_005.yaml --convert-existing --stop-on-failure`.
- [x] Run `python scripts/qa_episode.py --episode-dir datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005 --json`.
- [x] Spot-check metadata before, inside, and after the calibrated event window.
- [x] Run `python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache`.
- [x] Update `2026-05-12-memory.md` and this plan with the result.

---

## Candidate 001 Config

Use this initial geometry:

```yaml
scenario_set_id: task_l2_parallel_occlusion_001
output_root: /data/cgz/tracking_sdg/datasets/task_l2_parallel_occlusion_001
work_root: /data/cgz/tracking_sdg/tmp/task_l2_parallel_occlusion_001

render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 420
  seed: 123456

follow_camera:
  enabled: true
  mode: target-joint
  target_joint: Pelvis
  follow_distance: 1.6
  camera_height: 0.45
  look_at_height: 1.2
  follow_frame_lag: 0
  stationary_lock_frames: 30
  stationary_movement_epsilon: 0.01
  max_forward_turn_degrees_per_frame: 1.5

episodes:
  - episode_id: parallel_occlusion_001
    scenario_type: parallel_dynamic_occlusion
    route_template: two_person_cross
    target_character_name: Character
    target_waypoints:
      - [0.0, 0.0, 0.0]
      - [3.0, 0.0, 0.0]
      - [6.0, 0.0, 0.0]
      - [9.5, 0.0, 0.0]
    distractors:
      - character_name: Character_01
        waypoints:
          - [-0.8, -0.70, 0.0]
          - [2.4, -0.45, 0.0]
          - [5.2, -0.18, 0.0]
          - [7.4, -0.28, 0.0]
          - [9.8, -0.75, 0.0]
    intended_events:
      - type: person_partial_occlusion
        approx_frame_range: [120, 230]
```

If no calibrated window passes QA, do not force the event label. Create a second candidate with a slightly smaller lateral offset or adjusted timing.

---

## Result

Status: accepted by manual video review.

Rejected candidates:

```text
001:
  route extended too far and hit navmesh failures near x=9.5
  overlap_count=4
  top_overlap=0.067

002:
  closer same-direction geometry produced some overlap but caused mid-route nav errors
  overlap_ranges=[(6,22), (34,73)]
  area_ratios=0.876 and 0.928

003:
  physically safer parallel lane produced no image overlap under the target-follow camera
  overlap_count=0

004:
  lagging distractor geometry improved overlap
  overlap_ranges=[(11,33), (45,68), (87,89)]
  best area ratios remained above 0.75
```

Accepted engineering candidate:

```text
config: configs/task_l2_parallel_occlusion_005.yaml
episode: datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005
preview: datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005/preview/overlay.mp4
calibrated approx_frame_range: [185,191]
partial_occlusion_area_ratio: 0.739938197166114
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
qa_pass: true
```

Metadata evidence:

```text
frame 184:
  target_event_state=visible
  active_intended_events=[]
  max_non_target_overlap_ratio=0.2153846153846154

frame 185:
  target_event_state=partial_occluded
  target_bbox_policy=required
  target role=occluded_target
  Character_01 role=dynamic_occluder
  max_non_target_overlap_ratio=0.6172839506172839

frame 191:
  target_event_state=partial_occluded
  target_bbox_policy=required
  max_non_target_overlap_ratio=1.0

frame 192:
  target_event_state=visible
  active_intended_events=[]
  max_non_target_overlap_ratio=0.9519230769230769
```

Verification:

```text
python scripts/run_scenario_set.py --config configs/task_l2_parallel_occlusion_005.yaml --convert-existing --stop-on-failure
qa_pass=true

python scripts/qa_episode.py --episode-dir datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005 --json
event_success_flag=true
intended_partial_occlusion_success=true
partial_occlusion_area_ratio=0.739938197166114

python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
102 passed in 0.66s
```

Known limitation:

```text
The calibrated strict-QA event window is short, [185,191]. Frames outside that window can still have visible non-target overlap, but are not marked as partial_occluded because they did not belong to the calibrated material target bbox area-drop window. Manual video review is required before accepting this as the L2-B baseline.
```

Manual review:

```text
User accepted the visual result as a valid same-direction dynamic person occlusion baseline.
Observation: the occlusion is strong, even close to full occlusion at peak frames.
Current label remains person_partial_occlusion / partial_occluded because target bbox is still required in the calibrated event window.
```
