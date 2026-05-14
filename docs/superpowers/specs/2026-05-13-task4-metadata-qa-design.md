# Task4 Metadata And QA Design

## Goal

Task4 establishes a stable metadata and QA foundation for tracking events before adding more scene types. The dataset must distinguish normal visibility, partial occlusion, full occlusion, out-of-view loss, unexpected loss, and reappearance without forcing downstream consumers to infer everything from bbox presence.

## Scope

This task upgrades frame-level annotations and QA for bbox-level tracking events. It does not add pixel masks, segmentation, depth reasoning, navmesh obstacle validation, or new Isaac scene generation. It must remain backward compatible with already generated legacy episodes.

## Schema Version

Newly converted Workstation IRA episodes write:

```json
{
  "annotation_schema_version": "tracking_sdg.v2"
}
```

QA enforces v2 strict checks only when this field is present. Legacy episodes without this field keep the existing QA behavior.

## Target Event States

Frame field: `target_event_state`.

Allowed values:

```text
visible
partial_occluded
fully_occluded
out_of_view
lost
reappearing
```

Definitions:

- `visible`: target is visible, has a valid bbox, and no active target event says it is occluded/lost.
- `partial_occluded`: target is visible and should still have a valid bbox, but an active partial-occlusion event applies.
- `fully_occluded`: target is not visible because a physical occluder is expected to hide it.
- `out_of_view`: target is not visible because the camera/route makes it leave the view.
- `lost`: target is not visible without a matching intended disappearance event.
- `reappearing`: target is visible again after a prior invisible frame.

## Target BBox Policy

Frame field: `target_bbox_policy`.

Allowed values:

```text
required
optional
absent_expected
absent_unexpected
```

Policy rules:

- `required`: target bbox must exist and be valid. Used by `visible`, `partial_occluded`, and `reappearing`.
- `absent_expected`: target bbox should be absent. Used by intended `fully_occluded` and `out_of_view` frames.
- `absent_unexpected`: target bbox is absent but no intended event explains it. This is a QA failure.
- `optional`: reserved for future ambiguous event types; Task4 does not emit it.

## Event Evidence

Frame field: `event_evidence`.

Minimum v2 shape:

```json
{
  "active_events": ["person_partial_occlusion"],
  "target_bbox_area": 17908.0,
  "visible_non_target_overlap": true,
  "max_non_target_overlap_ratio": 0.676,
  "dynamic_occluder_ids": ["Character_01"]
}
```

Evidence is per-frame and factual. QA can aggregate it across event windows. Area-drop ratios remain QA-level aggregate values because they need inside/outside window comparison.

## Person Occlusion Role

Each `persons[]` item gets:

```text
occlusion_role: none | occluded_target | dynamic_occluder | static_occluder
```

Task4 emits:

- `occluded_target` for the target person during active partial-occlusion frames.
- `dynamic_occluder` for visible non-target people whose bbox overlaps the target during active `person_partial_occlusion`.
- `none` otherwise.

`static_occluder` is reserved for the later physical obstacle phase.

## QA Rules

V2 schema QA:

- Every frame must have a valid `target_event_state`, `target_bbox_policy`, `event_evidence`, and list-valued `active_intended_events`.
- `required` policy must have `target_visible=true` and a valid target bbox.
- `absent_expected` policy must have `target_visible=false` and no target bbox.
- `absent_unexpected` is always a failure.

Partial occlusion QA:

- Intended partial-occlusion windows must keep the target visible.
- Frames inside the intended partial window must use `target_event_state=partial_occluded`.
- `person_partial_occlusion` requires at least one visible non-target overlap in the window.
- For v2, at least one inside-window target person must have `occlusion_role=occluded_target`.
- For v2 `person_partial_occlusion`, at least one inside-window non-target person must have `occlusion_role=dynamic_occluder`.
- Median target bbox area inside the window must remain below the existing ratio threshold.

Lost/out-of-view QA:

- Intended lost windows must contain at least one invisible target frame.
- `out_of_view`, `corner_disappear`, and `lost_reappear` invisible frames should use `target_event_state=out_of_view` and `target_bbox_policy=absent_expected`.
- `static_occlusion` invisible frames should use `target_event_state=fully_occluded` and `target_bbox_policy=absent_expected`.
- Intended lost events still require later reappearance unless future metadata explicitly marks a terminal loss.

## Implementation Boundaries

Add a small schema helper module instead of growing `ira_output.py` and `qa.py` with repeated string literals:

```text
tracking_sdg/event_schema.py
```

Responsibilities:

- Define schema version and allowed enums.
- Classify active event types.
- Compute bbox overlap evidence.
- Select target state and bbox policy.
- Assign person occlusion roles.

`ira_output.py` consumes these helpers during conversion.

`qa.py` consumes the same enum constants for strict v2 validation.

## Backward Compatibility

Existing datasets without `metadata.annotation_schema_version == "tracking_sdg.v2"` are not required to have new fields. They keep existing QA behavior. Re-running `--convert-existing` on an episode writes v2 metadata and v2 frame labels.

## Success Criteria

- Unit tests cover v2 conversion for partial occlusion and out-of-view disappearance.
- Unit tests cover v2 QA failures for schema inconsistency.
- `task_i_person_partial_occlusion_long_002` can be re-converted and still QA-passes.
- All project tests pass.
