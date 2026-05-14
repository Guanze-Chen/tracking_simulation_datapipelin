# Official Animated People Route Smoke Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Validate Isaac Sim's official People animation route stack for the tracking SDG pipeline: a human should walk with skeletal animation, the camera should follow from behind at a less cramped distance, and the run should produce RGB, 2D bbox metadata, and an MP4 preview.

**Architecture:** Keep the current deterministic MVP generator intact. Add a separate official-People smoke path that enables `isaacsim.replicator.agent.core`/`omni.anim.people`, writes a deterministic `GoTo` command file, attaches NVIDIA's behavior script and animation graph to a People character, follows the animated character with the existing robot-dog camera model, and writes the same episode directory structure for visual inspection.

**Tech Stack:** Isaac Sim 4.5 / Isaac Lab, `omni.anim.people`, `isaacsim.replicator.agent.core`, local People assets, Python, pytest, ffmpeg preview.

---

## Task 8.6.1: Lock Official People Command Utilities

**Files:**
- Modify: `tracking_sdg/assets.py`
- Create: `tracking_sdg/official_people.py`
- Create: `tests/test_official_people.py`

- [x] Add constants for local People demo scene and command file.
- [x] Add a small `PeopleGoToCommand` formatter/writer for official `Character GoTo ...` command files.
- [x] Verify the official demo assets exist and generated commands match NVIDIA command syntax.

## Task 8.6.2: Increase Follow Distance For People Visual Config

**Files:**
- Modify: `configs/dataset_people_mvp.yaml`
- Modify: `tests/test_generator.py`

- [x] Change `camera.target_distance` from `1.0-1.5m` to `1.6-2.4m`, default `2.0m`.
- [x] Keep quadruped camera forward offset metadata unchanged.
- [x] Verify config loading test asserts the new distance range.

## Task 8.6.3: Add Official Animated People Smoke Script

**Files:**
- Create: `scripts/run_official_people_route_smoke.py`

- [x] Start Isaac Lab headless with cameras enabled.
- [x] Enable `isaacsim.replicator.agent.core` and `omni.anim.people`.
- [x] Spawn one local People character under `/World/Characters/Character`.
- [ ] Use `SimulationManager.setup_all_characters()` to apply the official animation graph and behavior script.
- [ ] Set `omni.anim.people` command file, disable NavMesh for this first smoke, and use direct `GoTo` waypoints.
- [x] Follow the character from behind at `1.6-2.4m` camera-target distance.
- [x] Write RGB, frame labels, camera params, metadata, YOLO labels, and `preview/overlay.mp4`.

**Status 2026-05-08:** The official `omni.anim.people`/AnimGraph route is blocked in this container launch path. `SimulationManager.setup_all_characters()` hits schema/API command errors, manual binding still cannot obtain an `ag.get_character(...)` handle, and even NVIDIA's `blend.usda` sample reports no active AnimGraph character under the current headless IsaacLab run. Keep this route as a later environment-fix task, not the critical path for dataset generation.

## Task 8.6.5: Short-Term Animated Human Proxy In MVP Generator

**Files:**
- Modify: `tracking_sdg/assets.py`
- Modify: `scripts/run_episode_generator.py`
- Modify: `configs/dataset_people_mvp.yaml`
- Modify: `tests/test_assets.py`
- Modify: `tests/test_generator.py`

- [x] Scan local People character USD skeletons.
- [x] Confirm RL-character assets use `RL_BoneRoot`/101 joints and do not directly match `stand_walk_loop_in_place.skelanim.usd`.
- [x] Confirm `Biped_Setup.usd` is the current runtime-bindable `Root`/81-joint People proxy asset.
- [x] Add `ANIMATABLE_PEOPLE_USDS` and route `usd_skel_animation_source` mode to that asset set.
- [x] Configure `dataset_people_mvp.yaml` to use `animation.mode=usd_skel_animation_source`, `animation.asset_set=animatable`, `visual_yaw_offset_deg=0.0`, and `visual_roll_offset_deg=90.0`.
- [x] Add the 90 degree roll because `Biped_Setup.usd` is Y-up while the generator/world camera assumes Z-up.
- [x] Generate `ep_people_biped_setup_roll90_20260508`; all four people logged `bound walk skelanim`.
- [x] Generate MP4 at `datasets/SimRelock-Identity-MVP/episodes/ep_people_biped_setup_roll90_20260508/preview/overlay.mp4`.

## Task 8.6.6: Diagnose Static Biped Animation

**Status 2026-05-11:** Root cause found and fixed. The issue was not headless rendering and not missing animation data. `stand_walk_loop_in_place.skelanim.usd` has changing rotation samples and the Biped skeleton/animation both use 81 joints starting with `Root`. The failing interface detail was the binding target: applying `UsdSkel.BindingAPI(...).CreateAnimationSourceRel()` to the `SkelRoot` produced `AnimQuery=False` and `matrix_delta_0_24=0.0`; applying it to the child `Skeleton` produced `AnimQuery=True` and `matrix_delta_0_24=13.542074`.

**Files:**
- Modify: `tracking_sdg/assets.py`
- Modify: `scripts/run_episode_generator.py`
- Modify: `tests/test_assets.py`

- [x] Add `PEOPLE_SKEL_ANIMATION_BINDING_PRIM_TYPE = "Skeleton"`.
- [x] Change the episode generator to bind `stand_walk_loop_in_place.skelanim.usd` to `Skeleton` prims instead of `SkelRoot` prims.
- [x] Generate `ep_people_skeleton_binding_anim_20260511`.
- [x] Visual check frames `000020.png` and `000040.png`; arms/legs differ, confirming headless rendering sees the skeletal animation.
- [x] Generate MP4 at `datasets/SimRelock-Identity-MVP/episodes/ep_people_skeleton_binding_anim_20260511/preview/overlay.mp4`.

## Task 8.6.7: Back-Facing Tracking Orientation And Character Realism Check

**Status 2026-05-11:** Back-facing target orientation is now configured. A yaw sweep over `0/90/-90/180` degrees showed `visual_yaw_offset_deg=90.0` gives the desired back-facing view for the current Biped proxy. `visual_yaw_offset_deg=0.0` and `180.0` are side views; `-90.0` is front-facing.

**Character realism check:** Direct skelanim binding is still limited to the Biped-style `Root/81 joints` assets. All local realistic People character USDs scanned so far use `RL_BoneRoot/101 joints`; their joint-name overlap with Isaac People `Root/81 joints` animations is `0`, and direct binding gives `delta_0_24=0.0`. The local `People/Animations` directory also contains only `Root/81 joints` skelanim files. Therefore realistic People characters need a later retargeting path or a fixed official People/AnimGraph runtime; they cannot be made to walk by directly binding the current skelanim clips.

**Files:**
- Modify: `configs/dataset_people_mvp.yaml`
- Modify: `tests/test_generator.py`

- [x] Set `visual_yaw_offset_deg=90.0`.
- [x] Generate yaw comparison episodes `ep_yaw_0_20260511`, `ep_yaw_90_20260511`, `ep_yaw_neg90_20260511`, and `ep_yaw_180_20260511`.
- [x] Generate `ep_people_back_view_anim_20260511`.
- [x] Visual check frame `000020.png`; target is back-facing.
- [x] Generate MP4 at `datasets/SimRelock-Identity-MVP/episodes/ep_people_back_view_anim_20260511/preview/overlay.mp4`.

## Task 8.6.4: Verification

**Commands:**

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python -m pytest tests -q
python -m py_compile scripts/*.py tracking_sdg/*.py
/data/IsaacLab/isaaclab.sh -p scripts/run_official_people_route_smoke.py --headless --enable_cameras --episode-id ep_people_official_route_smoke --frames 90
python scripts/qa_episode.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_people_official_route_smoke
```

**Pass criteria:**
- Unit tests pass.
- Smoke script exits `0`.
- MP4 exists at `datasets/SimRelock-Identity-MVP/episodes/ep_people_official_route_smoke/preview/overlay.mp4`.
- Metadata records `official_people.enabled=true`, command file path, and follow distance.
- Visual review should show walking animation, not rigid sliding.
