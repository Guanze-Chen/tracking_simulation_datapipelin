# Task L2-C Identity Interference Design

## Goal

Generate and validate a two-person episode where a non-target person stays close to the tracked target long enough to create ID confusion risk without requiring physical occlusion.

The target remains visible, its bbox remains required, and the event is labeled as `identity_interference`.

## Semantics

`identity_interference` is not an occlusion event.

During the event window:

```text
target_event_state: visible
target_bbox_policy: required
target identity_role: tracked_target
near non-target identity_role: identity_confuser
occlusion_role: none unless real bbox overlap/occlusion semantics independently apply
```

The event should be accepted from measurable evidence:

```text
visible_identity_confuser_ids is non-empty
identity_confuser_count >= 1
min_target_confuser_center_distance_px <= 120
target remains visible in every event frame
event duration >= 30 frames
```

Do not require a target bbox area drop. That rule belongs to `partial_occlusion` / `person_partial_occlusion`.

## Metadata Additions

Add a person-level field independent of `occlusion_role`:

```text
identity_role:
  none
  tracked_target
  identity_confuser
```

Add frame-local evidence:

```text
visible_identity_confuser_ids: list[str]
identity_confuser_count: int
min_target_confuser_center_distance_px: float | null
max_target_confuser_iou: float
```

`identity_confuser` should be assigned only when `identity_interference` is active and a visible non-target is within the configured image-space center-distance threshold from a visible target.

## QA Policy

For every intended `identity_interference` window, QA must verify:

```text
the window exists
duration is at least 30 frames
target_visible is true for every frame in the window
target_event_state is visible for every v2 frame in the window
target_bbox_policy is required for every v2 frame in the window
there is at least one visible non-target confuser in every event frame
the minimum target/confuser center distance is <= 120 px in every event frame
identity_role and evidence agree with the measured bboxes
```

QA must not check `partial_occlusion_area_ratio` for this event.

## Scenario Shape

Use two characters:

```text
target: Character
confuser: Character_01
```

The confuser should walk close and roughly parallel to the target for a sustained interval, but should not be forced to overlap strongly. This scenario is about ID ambiguity from proximity and motion, not hiding the target.

Start from the accepted L2-B same-direction baseline, but widen the lateral separation or camera distance enough that the target remains clearly visible and the event is not a partial-occlusion label.

## Acceptance

The first L2-C dataset candidate is accepted when:

```text
episode QA passes
target_visible_ratio == 1.0
intended_identity_interference_success == true
min_identity_confuser_distance_px <= 120
target_event_state remains visible during the event
target_bbox_policy remains required during the event
identity_role marks target/confuser correctly during the event
manual video review confirms sustained close non-target interference without fake occlusion labeling
```
