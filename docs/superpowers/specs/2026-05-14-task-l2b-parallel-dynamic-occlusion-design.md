# Task L2-B Parallel Dynamic Occlusion Design

## Goal

Generate and validate one dynamic multi-person episode where a non-target person walks near the tracked target in the same direction and creates a short, physically plausible partial body occlusion. The event is labeled as `person_partial_occlusion`, with the target remaining visible and its bbox required.

## Baseline

Task L1 established a valid two-person crossing baseline:

```text
config: configs/task_l1_dynamic_cross_002.yaml
episode: datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002
accepted by manual video review
event window: [150,163]
partial_occlusion_area_ratio: 0.7360981464195226
```

L2-B should reuse the same metadata semantics and QA rules, but change the visual pattern from a crossing event to same-direction nearby walking.

## Scenario Shape

Use two characters:

```text
target: Character
distractor: Character_01
```

The target walks forward along the X axis for a longer route. The distractor starts behind and to one side, then drifts closer to the target for a short side-by-side overlap interval, then separates again. This should produce a more natural crowd-like partial occlusion than a direct perpendicular crossing.

Initial geometry for the first candidate:

```text
target waypoints:
  [0.0, 0.0, 0.0]
  [3.0, 0.0, 0.0]
  [6.0, 0.0, 0.0]
  [9.5, 0.0, 0.0]

distractor waypoints:
  [-0.8, -0.70, 0.0]
  [2.4, -0.45, 0.0]
  [5.2, -0.18, 0.0]
  [7.4, -0.28, 0.0]
  [9.8, -0.75, 0.0]
```

The distractor is intentionally kept offset instead of intersecting the target path. If this does not produce enough bbox overlap, adjust lateral offset and timing in a new candidate rather than marking a false event.

## Camera

Reuse the stable L1 follow-camera profile:

```text
mode: target-joint
target_joint: Pelvis
follow_distance: 1.6
camera_height: 0.45
look_at_height: 1.2
follow_frame_lag: 0
stationary_lock_frames: 30
stationary_movement_epsilon: 0.01
max_forward_turn_degrees_per_frame: 1.5
```

This keeps L2-B focused on dynamic human interference rather than reintroducing camera instability.

## Metadata And QA

The first generated config should use a broad event window, then be calibrated from actual frame evidence.

Acceptance requires:

```text
episode QA passes
target_visible_ratio == 1.0
target bbox exists during event window
every calibrated event frame has visible target/distractor bbox overlap
target_event_state=partial_occluded during calibrated event window
target_bbox_policy=required during calibrated event window
target role=occluded_target during calibrated event window
distractor role=dynamic_occluder during calibrated event window
event_evidence.visible_non_target_overlap=true during calibrated event window
event_evidence.dynamic_occluder_ids includes Character_01
partial_occlusion_area_ratio <= 0.75
manual video review confirms same-direction nearby walking, not a fake crossing or path intersection
```

## Calibration Rule

Do not accept the broad window. After generation, compute actual overlap ranges from `frame_labels.jsonl`, select the strongest contiguous same-direction overlap window that satisfies the QA area-drop threshold, update `approx_frame_range`, and reconvert existing output.

If no window satisfies the threshold, reject the candidate and create `task_l2_parallel_occlusion_002.yaml` with adjusted lateral offset or timing.

## Verification

Run:

```bash
python scripts/run_scenario_set.py --config configs/task_l2_parallel_occlusion_001.yaml --dry-run
python scripts/run_scenario_set.py --config configs/task_l2_parallel_occlusion_001.yaml --run --stop-on-failure
python scripts/run_scenario_set.py --config configs/task_l2_parallel_occlusion_001.yaml --convert-existing --stop-on-failure
python scripts/qa_episode.py --episode-dir datasets/task_l2_parallel_occlusion_001/episodes/parallel_occlusion_001 --json
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Manual review of `preview/overlay.mp4` remains the final acceptance gate.

## Result Update

The first QA-passing engineering candidate is:

```text
config: configs/task_l2_parallel_occlusion_005.yaml
episode: datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005
preview: datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005/preview/overlay.mp4
calibrated approx_frame_range: [185,191]
partial_occlusion_area_ratio: 0.739938197166114
qa_pass: true
```

The accepted geometry differs from the initial proposal: the distractor lags the target by about 0.6m in the target motion direction, which places the distractor between the camera and the target without intersecting the target path. This is the key finding from candidates 001-005.

Manual review accepted this candidate as a valid same-direction dynamic person occlusion baseline. The user noted that the occlusion is visually strong, even close to full occlusion at peak frames. The event remains labeled `person_partial_occlusion` / `partial_occluded` because the target bbox is still required in the calibrated event window.
