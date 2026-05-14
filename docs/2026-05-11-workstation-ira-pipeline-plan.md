# Workstation IRA Tracking Pipeline Status and Plan

## Current Status

The project has moved from the pip/conda Isaac Sim route to the Workstation Isaac Sim 4.5.0 route for IRA/People/NavMesh data generation.

The stable execution path now uses the project wrapper so the Workstation
SimulationApp render size is explicit:

```bash
cd /data/cgz/isaacsim
export OMNI_KIT_ACCEPT_EULA=YES
./python.sh /data/cgz/tracking_sdg/scripts/sdg_scheduler_profiled.py \
  -c /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/config.yaml \
  --width 1280 \
  --height 720
```

The working scene is the original local Isaac Sim asset:

```text
/data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Simple_Warehouse/full_warehouse.usd
```

The verified raw IRA output is:

```text
/data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output/
  _World_Cameras_Camera/
    rgb/rgb_00000.png
    camera_params/camera_params_00000.json
    object_detection/object_detection_00000.json
```

The `object_detection` JSON contains the useful 2D boxes under:

```text
agents.<prim>.annotators.bounding_box_2d_tight_fast
```

The previous pip/conda route is no longer the main path because IRA/People/NavMesh failed there with NavMesh and extension-version issues.

## Architecture Decision

The new main architecture is:

```text
Scenario spec
  -> IRA config + command files
  -> Workstation sdg_scheduler.py
  -> IRA raw output
  -> tracking_sdg post-processing
  -> YOLO labels, frame_labels.jsonl, metadata, preview MP4
```

Isaac Sim Workstation owns natural people motion, NavMesh, scene loading, RGB rendering, and raw object detection annotations.

`tracking_sdg` owns repeatable scenario generation, conversion into training-friendly layouts, QA, preview rendering, and future camera-following policy experiments.

## Current Implementation

The first five implementation steps are complete:

```text
Task A: Parse IRA Workstation output and convert it into the existing Tracking SDG episode layout.
Task B: Generate Workstation IRA config and command files.
Task C: Orchestrate config generation, optional scheduler execution, conversion, and preview generation.
Task D: Add IRA-specific QA checks for structure, bbox bounds, YOLO labels, and file counts.
Task E: Add a scripted low-mounted follow camera for the first robot-dog-like viewpoint milestone.
```

The current output layout is:

```text
episode/
  rgb/000000.png
  labels/000000.txt
  annotations/frame_labels.jsonl
  camera_params/000000.json
  metadata.json
  preview/overlay.mp4
```

The current QA report validates metadata frame count, RGB/label/camera-params file counts, empty-frame ratio, per-frame bbox bounds, and YOLO label value sanity.

The default requested camera profile is RealSense D435i-like RGB:

```text
1280x720 at 30 FPS
```

The wrapper controls both the Isaac Sim Workstation app render size and the IRA render products. Isaac Sim 4.5.0's `isaacsim.replicator.agent.core` hardcodes render products to `1920x1080`, so `scripts/sdg_scheduler_profiled.py` patches `DataGeneration.create_render_product_list()` at runtime instead of modifying the Isaac Sim installation.

The verified D435i smoke output is:

```text
/data/cgz/tracking_sdg/datasets/ira_d435i_smoke_002
  frame_count: 10
  boxes: 10
  empty_frames: 0
  raw renderProductResolution: [1280, 720]
  converted RGB size: 1280x720
```

Conversion still records the actual raw `camera_params` resolution in `metadata.json`, so old 1920x1080 probe data can still be converted without lying about its size.

## Scripted Follow Camera Status

The first "方案 A" follow-camera milestone uses a runtime patch in
`scripts/sdg_scheduler_profiled.py`, not a static IRA camera placement file.
The official `-f camera_placement.json` route is static, so it cannot express a
per-frame chase camera. The wrapper patches `DataGeneration.run_async()` and
places the first IRA camera before each orchestrator step.

The camera follows the actual animated character prim when it is available:

```text
CharacterUtil.get_characters_root_in_stage(count=1)
CharacterUtil.get_character_pos(character)
```

The fallback path still interpolates the first `GoTo` command, but the verified
path chases the spawned animated person, which avoids the earlier failure where
the camera followed a guessed route while IRA spawned the person elsewhere.

The current CLI controls are:

```text
--follow-camera
--follow-distance 1.6
--camera-height 0.45
--look-at-height 1.2
```

The default height is intentionally close to the real robot-dog camera height.
The default follow distance is currently conservative for visibility; it can be
tuned toward the desired 1.0-1.5 m range after visual review.

The verified follow-camera smoke command was:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python scripts/run_workstation_ira_episode.py \
  --episode-id ira_follow_smoke_003 \
  --work-dir /data/cgz/tracking_sdg/tmp/ira_follow_smoke_003 \
  --episode-dir /data/cgz/tracking_sdg/datasets/ira_follow_smoke_003 \
  --waypoint 0,0,0 \
  --waypoint 3,0,0 \
  --simulation-length 10 \
  --follow-camera \
  --follow-distance 1.6 \
  --camera-height 0.45 \
  --no-preview \
  --run
```

The converted smoke output is:

```text
/data/cgz/tracking_sdg/datasets/ira_follow_smoke_003
  frame_count: 10
  boxes: 10
  empty_frames: 0
  width: 1280
  height: 720
  fps: 30
```

The QA result was:

```text
target_visible_ratio: 1.0
bbox_valid_ratio: 1.0
yolo_valid_ratio: 1.0
empty_frame_ratio: 0.0
file_counts: rgb=10, labels=10, camera_params=10
```

The preview MP4 was generated at:

```text
/data/cgz/tracking_sdg/tmp/previews/ira_follow_smoke_003_overlay.mp4
```

It was written under `tmp/previews` because the generated episode directory is
currently owned by `root`, so the normal in-episode `preview/overlay.mp4` path
cannot be created by the SSH user without changing ownership.

Visual spot check: the first frame contains the person and the bbox is valid,
but the low, close camera mainly sees the lower body and the bbox touches the
top of the image. This is expected from a 0.45 m camera height with a
D435i-like vertical field of view at close range. If full-body labels are
preferred, the next tuning pass should increase `--follow-distance` and/or
`--look-at-height`; if robot-dog perspective realism is preferred, partial
close-range human views are acceptable but should be intentionally represented
in the dataset rather than accidental.

## Next Tasks

1. Review `ira_follow_smoke_003_overlay.mp4` visually and tune follow distance, camera height, and look-at height.
2. Fix output ownership so preview generation and metadata updates work without root-owned episode directories.
3. Add scenario-level batch generation so multiple waypoint scripts can produce multiple episodes.
4. Add dataset-level summary reports across many IRA episodes.
5. Later, replace or augment the scripted camera with collision-aware pathing only if the data quality requires it.

## Constraints

The main data target remains RGB plus 2D bbox. Depth and pose are not required for the current dataset.

The first reliable milestone is not a perfect robot-dog camera. It is a reproducible pipeline from natural moving people in IRA to clean YOLO labels and preview videos.

The scripted follow camera is a data-generation shortcut. It does not yet model
a physical robot body, collision avoidance, autonomous navigation, or realistic
robot-dog gait. Those should be added only after the generated RGB and 2D bbox
data is useful enough to justify the extra complexity.

## Target-Root-Frame Follow Camera

The next follow-camera version has been implemented as "方案 B". It keeps the
camera prim under `/World/Cameras` for IRA writer compatibility, but drives the
camera from the animated character root frame instead of estimating direction
from previous-frame displacement.

The runtime behavior is:

```text
character world transform
  -> target root translation
  -> target root local +X forward direction in world XY
  -> camera = target - forward * follow_distance + left * side_offset
  -> look_at = target + Z * look_at_height
  -> camera rotation from lookat_to_quatf()
```

This makes the camera policy more scene-independent: when the person turns, the
camera follows the person's own facing direction instead of a fixed world yaw or
a noisy velocity estimate. It also removes the previous hand-rolled yaw/pitch
camera rotation path for the target-root-frame case.

The new tuning controls are:

```text
--follow-distance
--camera-height
--look-at-height
--side-offset
```

Current implementation files:

```text
tracking_sdg/workstation_camera.py
scripts/sdg_scheduler_profiled.py
tracking_sdg/workstation_ira.py
tracking_sdg/workstation_pipeline.py
tests/test_workstation_camera.py
```

Verification completed:

```text
python -m py_compile scripts/sdg_scheduler_profiled.py tracking_sdg/workstation_camera.py tracking_sdg/workstation_ira.py tracking_sdg/workstation_pipeline.py
python -m pytest tests -q
result: 75 passed, 1 pytest-cache permission warning
```

Visual smoke status:

```text
ira_follow_rootframe_smoke_001: timed out while RTX/PSO shader compilation was still running.
ira_follow_rootframe_smoke_002: retried with CUDA_VISIBLE_DEVICES=0 and 5 frames; also timed out in RTX/PSO shader compilation.
ira_follow_rootframe_smoke_003: retried after cache warmup; app reached ready quickly but still stalled in multi-GPU RTX/PSO compilation.
```

Neither smoke reached frame output or raised a root-frame camera traceback. The
blocking issue is currently Isaac Sim shader/cache startup, not an observed
camera transform error. Re-run visual smoke after the workstation cache/GPU
state is stable, preferably with no orphan Isaac processes and after checking
`ps -ef | grep sdg_scheduler_profiled`.

Follow-up mitigation: `scripts/sdg_scheduler_profiled.py` now forces the
Workstation `SimulationApp` launch config to a single GPU:

```text
multi_gpu: false
active_gpu: 0
physics_gpu: 0
max_gpu_count: 1
```

The previous default enabled multi-GPU rendering across all eight RTX 4090s,
which caused long RTX/PSO shader compilation before any frame output. Single
GPU is the safer default for small tracking SDG smoke runs and avoids compiling
the same renderer state across every GPU.

## 2026-05-12 Root-Frame Axis Validation

The target-root-frame camera now exposes the character visual forward axis as:

```text
--target-forward-axis {+X,-X,+Y,-Y}
```

This is necessary because IRA People character root axes do not directly match
the visual forward direction for all assets. The camera remains under
`/World/Cameras`, but each frame computes:

```text
camera = character_position - character_forward_axis_world * follow_distance
```

Smoke validation on `full_warehouse.usd`:

```text
ira_follow_rootframe_smoke_004:
  axis +X
  result: QA passed, but visual frame is side-facing.

ira_follow_rootframe_plusy_smoke_001:
  axis +Y
  result: QA passed, but visual frame is front-facing.

ira_follow_rootframe_minusy_smoke_001:
  axis -Y
  result: QA passed and visual frame is back-facing.
  preview: /data/cgz/tracking_sdg/datasets/ira_follow_rootframe_minusy_smoke_001/preview/overlay.mp4
```

The current default for this police/safety worker People asset is therefore
`--target-forward-axis=-Y` when the dataset requires back-facing tracking.
Use the equals form for negative axes, because plain `--target-forward-axis -Y`
can be parsed as an option by argparse.

Verified command:

```text
python scripts/run_workstation_ira_episode.py \
  --episode-id ira_follow_rootframe_minusy_smoke_001 \
  --work-dir /data/cgz/tracking_sdg/tmp/ira_follow_rootframe_minusy_smoke_001 \
  --episode-dir /data/cgz/tracking_sdg/datasets/ira_follow_rootframe_minusy_smoke_001 \
  --waypoint 0,0,0 \
  --waypoint 2,0,0 \
  --simulation-length 5 \
  --follow-camera \
  --follow-distance 2.0 \
  --camera-height 0.45 \
  --look-at-height 1.3 \
  --target-forward-axis=-Y \
  --no-preview \
  --run
```

QA result for the accepted smoke:

```text
frame_count: 5
target_visible_ratio: 1.0
bbox_valid_ratio: 1.0
empty_frame_ratio: 0.0
yolo_valid_ratio: 1.0
file_counts: rgb=5, labels=5, camera_params=5
failures: []
```
