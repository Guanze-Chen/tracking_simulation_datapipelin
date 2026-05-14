# IRA Follow Camera Anchor Result

Date: 2026-05-12

## Conclusion

Use `omni.anim.graph.core` joint runtime data as the follow-camera anchor.

The useful anchor is:

- Character skelroot: `/World/Characters/Character/ManRoot/female_adult_police_03`
- Joint: `Pelvis`
- Follow mode implemented: `--follow-camera-mode target-joint --target-joint Pelvis`

Do not use normal USD prim world transforms for moving IRA people. A 90-frame probe sampled 26,498 USD prims and found zero prims with `xy_displacement > 0.001m`, including the character root, SkelRoot, Skeleton, and Mesh prims.

## Evidence

Runtime probe:

- Script: `/data/cgz/tracking_sdg/scripts/probe_ira_anim_graph_runtime.py`
- Output: `/data/cgz/tracking_sdg/tmp/ira_anim_graph_probe_001/anim_graph_runtime.json`
- `Pelvis` joint result: 89 samples, `xy_displacement ~= 2.52m`, `max_step_xy ~= 0.041m`
- `character.get_world_transform()` is not reliable here, but `character.get_joint_transform("Pelvis", ...)` is usable after the runtime character is registered.

Smoke run:

- Raw output: `/data/cgz/tracking_sdg/tmp/ira_follow_pelvis_smoke_001/output`
- Episode: `/data/cgz/tracking_sdg/datasets/ira_follow_pelvis_smoke_001`
- Preview: `/data/cgz/tracking_sdg/datasets/ira_follow_pelvis_smoke_001/preview/overlay.mp4`
- QA: 60 frames, 60 RGB, 60 labels, 60 camera params, 60 boxes, 0 empty frames

## Current Limitation

The target direction for camera placement is estimated from consecutive `Pelvis` positions. This is robust for walking, but initial frames may use the waypoint fallback until the animation runtime character becomes available.

Next improvements should focus on:

- Smoothing the estimated forward vector across frames.
- Adding distance control checks around 1.0-1.6m.
- Testing longer and turning routes.
- Reducing startup time with lighter scenes or cached/pre-warmed assets.
