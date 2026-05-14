# Task M Re-Lock Risk Design

## Goal

Generate and validate one short two-person episode that combines identity interference with a later target loss/reappearance risk.

The purpose is to move from isolated events to a tracking-relevant sequence:

```text
target and confuser walk close together
target remains visible during identity interference
target later becomes temporarily absent or partially occluded
target reappears while the confuser is still nearby or recently nearby
```

This creates a realistic re-lock risk: after an interruption, a tracker may lock onto the nearby non-target.

## Scope

Task M is a single engineering slice, not a full benchmark.

In scope:

- One accepted short episode.
- Two characters only: `Character` target and `Character_01` confuser.
- Existing Workstation IRA pipeline.
- Existing v2 metadata fields where possible.
- One combined event sequence with calibrated windows.
- QA summary and metadata spot checks.

Out of scope:

- Three-person crowds.
- New tracker model evaluation.
- Automatic ID-switch scoring from tracker output.
- Full long-sequence dataset generation.
- New visual effects or fake labels.

## Event Sequence

Recommended first Task M pattern:

```text
Phase 1: identity_interference
  target visible
  target_bbox_policy required
  target identity_role tracked_target
  confuser identity_role identity_confuser
  occlusion_role none unless actual overlap happens

Phase 2: interruption
  preferred first attempt: out_of_view
  fallback if geometry is easier: person_partial_occlusion

Phase 3: reappearing / post-interruption ambiguity
  target visible again
  target_event_state reappearing for the first visible frame after loss
  target_bbox_policy required
  confuser remains visible nearby for several frames if the scene supports it
```

The first implementation should prefer `identity_interference -> out_of_view -> reappearing` because this creates a clearer re-lock risk than another pure partial-occlusion clip. If camera/geometry makes this difficult, use a short `person_partial_occlusion` interruption, but do not relabel it as lost unless the target bbox is actually absent.

## Metadata Semantics

Use already-defined v2 semantics:

```text
identity_interference:
  target_event_state: visible
  target_bbox_policy: required
  identity_role: tracked_target / identity_confuser

out_of_view:
  target_event_state: out_of_view when target bbox is absent
  target_bbox_policy: absent_expected

reappearing:
  target_event_state: reappearing on first visible frame after absence
  target_bbox_policy: required

person_partial_occlusion:
  target_event_state: partial_occluded
  target_bbox_policy: required
  occlusion_role: occluded_target / dynamic_occluder
```

Do not introduce a new `relock_risk` frame state yet. Instead, record the episode-level `scenario_type` as `relock_risk` and represent the actual frame events with the existing event taxonomy. A future tracker-evaluation phase can add explicit ID-switch labels if needed.

## QA Requirements

The accepted episode must satisfy:

```text
episode QA passes
target visible at the start
identity_interference window passes QA
there is a later interruption window
if interruption is out_of_view:
  target_lost_frame_count > 0
  intended_lost_event_success is true
  target_reappeared_after_loss is true
if interruption is person_partial_occlusion:
  intended_partial_occlusion_success is true
  target remains visible during the partial occlusion
post-interruption frames contain a visible target bbox
manual video review confirms plausible re-lock ambiguity
```

Additional Task M analysis should report:

```text
identity_interference window
interruption window
first reappearing frame
whether Character_01 is visible within 30 frames after reappearance
minimum target/confuser distance before interruption
minimum target/confuser distance after reappearance when both are visible
```

These can initially be computed by an analysis script or inline inspection, without changing core QA if the existing report already passes.

## Candidate Geometry

Start from the accepted L2-C identity-interference geometry:

```text
target: Character
confuser: Character_01
lateral offset: about 0.50m
follow_distance: about 1.8
```

Then add a target route turn or camera-lag segment that briefly sends the target out of view while the confuser remains visible or re-enters nearby.

First candidate shape:

```text
target waypoints:
  [0.0, 0.0, 0.0]
  [3.5, 0.0, 0.0]
  [3.5, 2.0, 0.0]
  [5.0, 2.0, 0.0]

confuser waypoints:
  [-0.25, 0.50, 0.0]
  [3.25, 0.50, 0.0]
  [3.25, 1.8, 0.0]
  [4.8, 1.8, 0.0]
```

Use a broad initial `identity_interference` window and a broad initial `out_of_view` window. After generation, calibrate both windows from actual frame evidence before accepting.

## Acceptance

Task M is accepted when one candidate has:

```text
qa_pass: true
scenario_type: relock_risk
identity_interference success: true
interruption event success: true
target reappears after interruption
metadata spot checks match the intended state transitions
manual video review accepts the clip as a plausible re-lock risk example
```

The first accepted clip can be short. The important output is a correct combined-event metadata baseline, not a long dataset.
