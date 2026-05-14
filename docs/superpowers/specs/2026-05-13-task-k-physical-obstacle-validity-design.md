# Task K Physical Obstacle Validity Design

## Goal

Task K establishes a credible static obstacle foundation before generating static wall or column occlusion datasets. A `static_occlusion` episode is only useful if the object is physically present, annotated as a static occluder, and the people routes do not pass through its footprint.

## Problem

The current occluder path can inject visible USD cubes, but earlier visual review showed an unacceptable failure mode: people can walk through the object. That makes the video physically implausible even if bbox loss and metadata look correct.

Task4 already provides the annotation vocabulary:

```text
target_event_state: fully_occluded
target_bbox_policy: absent_expected
person.occlusion_role: static_occluder
```

Task K must make those labels trustworthy by validating the physical scene mechanism first.

## Scope

Task K includes:

- Static obstacle schema fields for collision and navigation blocking intent.
- Conservative 2D footprint validation for target and distractor routes.
- USD collision API application for injected occluders.
- Obstacle report artifacts for later audit.
- Trace analysis that detects whether a character entered an obstacle footprint.
- A short static obstacle probe only after the validators exist.

Task K does not include:

- Large dataset generation.
- Pixel masks, depth supervision, or segmentation.
- Full dynamic NavMesh rebaking.
- A robot body or robot collision model.
- Claiming a final static occlusion dataset before the probe passes visual and trace QA.

## Design Choice

Recommended approach: conservative pre-validation plus Isaac probe verification.

Reasoning:

- Isaac People/NavMesh may not automatically replan around runtime-injected objects.
- USD collider application alone does not prove Agent SDG path planning respects the object.
- A route/footprint validator catches impossible configs before spending Isaac time.
- Character trace analysis catches actual runtime penetration after generation.

This is more reliable than only adding `UsdPhysics.CollisionAPI` and assuming the planner behaves correctly.

## Occluder Schema

Extend per-episode `occluders` with optional physical fields:

```yaml
occluders:
  - name: column_001
    position: [1.8, -0.45, 0.8]
    scale: [0.18, 0.18, 0.8]
    color: [0.08, 0.08, 0.08]
    semantic_role: static_occluder
    collision: true
    blocks_navigation: true
    footprint_margin: 0.35
```

Defaults:

```text
legacy occluder without physical fields:
  semantic_role: visual_occluder
  collision: false
  blocks_navigation: false
  footprint_margin: 0.0

explicit semantic_role=static_occluder:
  collision: true
  blocks_navigation: true
  footprint_margin: 0.35
```

The validator treats `scale[0]` and `scale[1]` as conservative XY half-extents for the USD cube footprint. `footprint_margin` approximates character body radius and route uncertainty.

The legacy default is intentionally non-blocking because older Task H panel probes used visible occluders as camera-line artifacts, not as physically walkable obstacles. Task K physical obstacles must opt in explicitly with `semantic_role=static_occluder` or `blocks_navigation=true`.

## Route Footprint Validation

For every occluder with `blocks_navigation=true`, validate every target and distractor route segment against an expanded axis-aligned footprint:

```text
expanded_min_x = position_x - scale_x - footprint_margin
expanded_max_x = position_x + scale_x + footprint_margin
expanded_min_y = position_y - scale_y - footprint_margin
expanded_max_y = position_y + scale_y + footprint_margin
```

If any route segment intersects the expanded footprint, config loading fails with a clear message. This intentionally rejects borderline cases. For the current project, a false rejection is cheaper than generating physically invalid video.

## USD Collision

Runtime occluder injection should apply static collision to injected prims:

```text
UsdPhysics.CollisionAPI
```

Do not make the obstacle a dynamic rigid body. The first milestone only needs a static collider and explicit audit metadata.

The scheduler writes an obstacle report:

```text
tmp/<scenario_set>/<episode>/obstacle_report.json
```

Report fields:

```json
{
  "occluders": [
    {
      "name": "column_001",
      "path": "/World/TrackingSDG/Occluders/column_001",
      "semantic_role": "static_occluder",
      "collision_requested": true,
      "collision_applied": true,
      "blocks_navigation": true,
      "footprint": {
        "min_x": 1.27,
        "max_x": 2.33,
        "min_y": -0.98,
        "max_y": 0.08
      }
    }
  ]
}
```

## Runtime Trace Validation

The current follow-camera patch already writes:

```text
tmp/<scenario_set>/<episode>/character_trace.jsonl
```

Task K adds a trace analyzer that reads character positions and obstacle footprints. It fails if the target or distractor enters an expanded obstacle footprint.

The analyzer must prefer `joint_position` when present and only fall back to `root_position`. Agent SDG character root transforms can remain near spawn while the runtime animated joint moves through the scene.

Minimum output:

```json
{
  "pass": true,
  "violations": [],
  "min_clearance_by_character": {
    "Character": 0.42
  }
}
```

## Metadata And QA

Episode metadata should preserve occluder physical fields:

```json
{
  "occluders": [
    {
      "name": "column_001",
      "semantic_role": "static_occluder",
      "collision": true,
      "blocks_navigation": true,
      "footprint_margin": 0.35
    }
  ]
}
```

V2 QA should add static occlusion checks:

- `static_occlusion` episodes must declare at least one `semantic_role=static_occluder` occluder.
- Invisible frames inside an active `static_occlusion` window must use `target_event_state=fully_occluded`.
- Those invisible frames must use `target_bbox_policy=absent_expected`.
- The intended static occlusion event still requires later target reappearance.

Do not require every frame in the intended window to be invisible. The approximate window can include approach and exit frames.

## Probe Acceptance

Task K probe acceptance requires all of:

```text
unit tests pass
dry-run expands the config
route footprint validation passes
Isaac run produces obstacle_report.json
trace analyzer pass=true
episode QA pass=true
manual video review shows no person-through-obstacle motion
```

The first accepted probe should be short, likely 180 to 240 frames. Long sequences and dataset expansion should wait until the short probe is accepted.

## Probe 001 Result

Task K probe 001 validated the physical pipeline but did not create a static occlusion event:

```text
collision_applied: true
trace analyzer pass: true
trace violations: []
minimum joint clearance: 0.08255057516925737
target_lost_frame_count: 0
qa_pass: false
failure: intended lost event static_occlusion has no target-invisible frame in [90, 150]
```

Conclusion: the obstacle was physically/audit-valid and not penetrated, but placement did not block the target bbox. It is a physical validity pass, not a static occlusion dataset pass.

## Probe 002 Result

Probe 002 tuned the obstacle placement and size while reusing the same physical validation chain:

```text
config: /data/cgz/tracking_sdg/configs/task_k_static_obstacle_probe_002.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_002
preview: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_002/episodes/static_obstacle_probe_002/preview/overlay.mp4
```

Geometry:

```text
target route: [0.0, 0.85, 0.0] -> [4.0, 0.85, 0.0]
occluder position: [2.1, 0.15, 0.85]
occluder scale: [0.35, 0.35, 1.2]
footprint_margin: 0.25
expanded footprint: x=[1.5, 2.7], y=[-0.45, 0.75]
```

Physical evidence:

```text
collision_requested: true
collision_applied: true
blocks_navigation: true
trace analyzer pass: true
trace violations: []
minimum joint clearance: 0.08018070459365845
```

Event evidence:

```text
observed lost ranges: [(68, 104)]
calibrated static_occlusion approx_frame_range: [68, 104]
target_lost_frame_count: 37
target_reappeared_after_loss: true
qa_pass: true
```

Important metadata outcome:

```text
Invisible target frames in the calibrated static_occlusion window have:
  target_visible=false
  target_event_state=fully_occluded
  target_bbox_policy=absent_expected
  persons=[]
```

Conclusion: Probe 002 is the first short static obstacle probe where the target actually disappears and reappears while the obstacle remains physically/audit-valid. It should still receive user visual review before expansion to longer static-occlusion sequences.

## K3 Long Static Occlusion Result

After user visual acceptance of Probe 002, K3 expanded the same mechanism into a longer single-target sequence:

```text
config: /data/cgz/tracking_sdg/configs/task_k_static_obstacle_long_001.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_001
preview: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_001/episodes/static_obstacle_long_001/preview/overlay.mp4
simulation_length: 540
```

K3 intentionally kept the K2 obstacle and camera mechanism stable:

```text
target route: [-0.8, 0.85, 0.0] -> [4.0, 0.85, 0.0] -> [6.4, 0.85, 0.0]
occluder position: [2.1, 0.15, 0.85]
occluder scale: [0.35, 0.35, 1.2]
footprint_margin: 0.25
expanded footprint: x=[1.5, 2.7], y=[-0.45, 0.75]
```

Evidence:

```text
observed lost ranges: [(93, 129)]
calibrated static_occlusion approx_frame_range: [93, 129]
target_lost_frame_count: 37
target_reappeared_after_loss: true
qa_pass: true
trace analyzer pass: true
trace violations: []
minimum joint clearance: 0.03831428289413452
```

Metadata outcome:

```text
Frames 93-129:
  target_visible=false
  target_event_state=fully_occluded
  target_bbox_policy=absent_expected
  persons=[]
```

Conclusion: K3 validates the long-sequence version of the static obstacle pipeline. The minimum trace clearance is close, so the next manual review should check visual clipping before using this as a seed for larger dataset generation.

## K4 Safer Clearance And Effective Motion Result

K3 manual review found two quality problems: the target passed too close to the obstacle, and the sequence was mostly idle after an early movement. K4 keeps the same physical-static-occlusion mechanism but moves the walking route farther from the expanded obstacle footprint and uses post-occlusion waypoints to preserve motion after reappearance.

Rejected intermediate candidate:

```text
task_k_static_obstacle_long_002
lost_ranges: [(129, 168)]
moving_frame_count: 325
idle_tail: 91
minimum joint clearance: 0.18303004264831535
decision: rejected because clearance stayed below the 0.20m engineering floor
```

Accepted engineering candidate:

```text
config: /data/cgz/tracking_sdg/configs/task_k_static_obstacle_long_003.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_003
preview: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003/preview/overlay.mp4
simulation_length: 420
```

Geometry:

```text
target route:
  [-2.0, 1.20, 0.0]
  [4.8, 1.20, 0.0]
  [4.8, 2.25, 0.0]
  [3.2, 2.85, 0.0]
  [1.8, 2.65, 0.0]
occluder position: [2.1, 0.45, 0.85]
occluder scale: [0.75, 0.22, 1.2]
footprint_margin: 0.20
expanded footprint: x=[1.15, 3.05], y=[0.03, 0.87]
```

Evidence:

```text
observed lost ranges: [(109, 168)]
calibrated static_occlusion approx_frame_range: [109, 168]
target_lost_frame_count: 60
target_reappeared_after_loss: true
qa_pass: true
trace analyzer pass: true
trace violations: []
minimum joint clearance: 0.2293978977203368
moving_frame_count: 309
idle_tail: 107
movement_total_xy: 10.88m
```

Metadata outcome:

```text
Frames 109-168:
  target_visible=false
  target_event_state=fully_occluded
  target_bbox_policy=absent_expected
  persons=[]
```

Conclusion: K4 fixes K3's engineering-level issues. It is a better candidate for manual visual review and for seeding larger static-occlusion dataset generation, pending human confirmation that the obstacle and route look natural.

## Risks

- Agent SDG may ignore runtime colliders for path planning. The route validator and trace analyzer handle this by rejecting route penetration before and after generation.
- A wall placed exactly between camera and target may block view while not intersecting the target route. That is acceptable if trace analysis proves no physical penetration.
- A too-conservative footprint margin may reject usable configs. Start conservative, then tune only with evidence from character traces.
