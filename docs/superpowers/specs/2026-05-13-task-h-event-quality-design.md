# Task H Event Quality Design

## Goal

Improve Task G event quality by generating more natural long `out_of_view` sequences and introducing deterministic obstacle-driven `partial_occlusion` probes.

Task H should keep the Task G guardrail: labels and QA must reflect actual rendered/writer output. Do not fake target loss or occlusion in metadata.

## Current Baseline

Task G already proves that the pipeline can generate real target bbox absence and reappearance:

```text
task_g_events_mvp_001
corner_disappear_probe_001: lost frames [205, 218]
static_occlusion_probe_001: lost frames [206, 245]
```

The caveat is visual quality. The current turn/lost behavior is a useful demonstration, but the corner is abrupt and the static probe is closer to follow-lag out-of-view than true obstacle occlusion.

`occlusionRatio` in current IRA output is not usable as a quality signal because existing frames report `-1.0`.

## Event Types

### `out_of_view`

The target leaves the camera frame because the robot follower lags behind, the target rounds a corner, or the path geometry causes temporary loss. A valid `out_of_view` episode requires:

- target visible near the beginning,
- one or more consecutive target-invisible frames,
- target reappears after the lost segment,
- `target_event_state="out_of_view"` during the intended lost window,
- visible-object-only YOLO labels.

### `partial_occlusion`

The target remains at least partly visible while a deterministic obstacle blocks part of the body. A valid first-stage `partial_occlusion` probe requires:

- target bbox remains present during the intended window,
- target bbox area or width changes materially during the window compared with nearby baseline frames,
- preview video shows the obstacle between camera and target,
- `target_event_state` can remain `visible` for the initial probe unless the target bbox fully disappears.

If the target bbox fully disappears behind the obstacle, the event should be treated as `static_occlusion` or `occluded`, not `partial_occlusion`.

## Approach

Task H will run in two slices.

### Slice 1: Long `out_of_view`

Create a new scenario set:

```text
configs/task_h_out_of_view_long_001.yaml
datasets/task_h_out_of_view_long_001
tmp/task_h_out_of_view_long_001
```

Use a longer 600-900 frame sequence with more waypoints than Task G. The route should be smoother and less like a single artificial L turn:

- multiple short segments,
- at least one corner/curve-like sequence,
- `follow_frame_lag` in the 120-180 range,
- target-joint `Pelvis` follow camera baseline retained.

Acceptance:

- at least one episode QA pass,
- observed lost/reappear segment,
- dataset summary written,
- preview available for visual review.

### Slice 2: Short Deterministic Occluder Probe

Add deterministic occluder support to the Workstation IRA route without modifying the Isaac Sim installation.

Implementation direction:

- Extend scenario specs with optional `occluders`.
- Thread occluders through `ScenarioSetSpec -> WorkstationIraEpisodeRequest -> build_workstation_ira_command -> scripts/sdg_scheduler_profiled.py`.
- In `sdg_scheduler_profiled.py`, patch Agent SDG after scene setup and create simple stage geometry such as cube/panel prims.
- Keep occluder config explicit: name, position, scale, color.

Create a short probe:

```text
configs/task_h_partial_occlusion_short_001.yaml
datasets/task_h_partial_occlusion_short_001
```

Acceptance:

- short episode generates successfully,
- preview shows a deterministic obstacle,
- QA reports a material bbox-area reduction during the intended `partial_occlusion` window, or documents that IRA writer does not expose partial occlusion in 2D bbox output.

## QA Strategy

Do not rely on `occlusionRatio` until it is proven non-placeholder.

For `out_of_view`, reuse Task G lost/reappear QA.

For `partial_occlusion`, add a conservative bbox-shape probe:

- compute target bbox area per frame,
- compare median area inside the intended window with median area in nearby visible frames,
- pass the probe only if the ratio drops below a configurable threshold, initially around `0.75`,
- require target remains visible for at least part of the intended window.

This is a probe-quality metric, not final scientific occlusion labeling.

## Non-Goals

- No depth/segmentation requirement in Task H.
- No ROS2 or real robot control.
- No replacement of the accepted Task F baseline.
- No fake labels or metadata-only occlusion.
- No large route randomization until deterministic probes are validated.

## Risks

- Injected geometry may interfere with navmesh or People movement if placed on the route. Mitigation: place thin occluder near the camera-target line first, not directly as a walking obstacle.
- IRABasicWriter may keep full-body bboxes even under visual partial occlusion. Mitigation: record this as a writer limitation and defer stronger occlusion QA to segmentation/depth or a custom visibility calculation.
- Longer out-of-view routes increase Isaac runtime. Mitigation: run one long episode first and avoid parallel Isaac jobs.
