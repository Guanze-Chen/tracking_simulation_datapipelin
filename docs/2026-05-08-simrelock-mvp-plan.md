# SimRelock MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the next minimal synthetic dataset pipeline for robot first-person person re-locking: local Isaac assets, multi-person RGB + 2D bbox + identity/event metadata, QA, and preview.

**Architecture:** Keep the current direct Isaac Lab `Camera` path because it already avoids the Replicator `BasicWriter` hang. Use local Isaac Sim 4.5 assets for scene/people visuals, but keep bbox/identity labels generated from deterministic simulation state and per-person proxy geometry first. Add Replicator Agent only after the GT episode pipeline is stable.

**Tech Stack:** Isaac Sim 4.5, Isaac Lab `isaaclab` conda env, local assets under `/data/cgz/isaacsim_assets/Assets/Isaac/4.5`, Python, pytest, PIL/OpenCV, JSONL annotations.

---

## Current Baseline

Working project:

```text
/data/cgz/tracking_sdg
```

Verified baseline:

```text
scripts/collect_tracking_dataset_camera.py
tracking_sdg/control.py
tracking_sdg/projection.py
tracking_sdg/yolo.py
tests/test_*.py
```

Current capability:

```text
single person cuboid
rule-based follower camera
RGB PNG
YOLO bbox label
metadata.json
```

Configured local assets:

```text
asset root: /data/cgz/isaacsim_assets/Assets/Isaac/4.5
people:     /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/People/Characters
warehouse: /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Simple_Warehouse/full_warehouse.usd
grid:      /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Grid/default_environment.usd
```

Out of scope for this MVP:

```text
depth
ROS2
full Go2 dynamics
training detector/tracker/ReID
12-event full taxonomy
large batch generation before QA is stable
```

---

## Phase Gates

Do not move to the next phase until the gate passes.

```text
Gate A: Isaac starts and resolves all required assets locally.
Gate B: One episode with 1 target + 2 distractors writes RGB and frame_labels.jsonl.
Gate C: Crossing event is visible in preview and QA marks it successful.
Gate D: 20 generated episodes pass automated QA at >=80%.
Gate D2: Isaac People visual smoke passes close-follow QA and user MP4 inspection.
Gate E: Only after D and D2, connect YOLO/ByteTrack/ReID or fake-pipeline features.
```

---

## File Structure Target

Create or modify these files:

```text
configs/
  dataset_mvp.yaml
  events/
    clean_follow.yaml
    crossing.yaml
    exit_reenter.yaml

tracking_sdg/
  assets.py          # local asset path constants and validation
  schema.py          # dataclasses for episode/frame/person/event records
  characters.py      # target/distractor/hard-negative state generation
  events.py          # clean/crossing/exit-reenter event trajectories
  episode_writer.py  # rgb, yolo labels, jsonl annotations, metadata
  qa.py              # episode QA checks and metrics
  preview.py         # overlay video/image generation

scripts/
  check_isaac_assets_config.py   # already exists
  smoke_load_local_assets.py     # local scene/people asset load smoke test
  run_episode_generator.py       # main MVP generator
  qa_episode.py                  # single episode QA CLI
  make_preview.py                # single episode preview CLI

tests/
  test_schema.py
  test_characters.py
  test_events.py
  test_episode_writer.py
  test_qa.py
```

Dataset output structure:

```text
datasets/SimRelock-Identity-MVP/
  episodes/
    ep_000001/
      config.yaml
      rgb/
        000000.png
      labels_yolo/
        000000.txt
      annotations/
        frame_labels.jsonl
        event_state.jsonl
        camera_params.jsonl
      preview/
        overlay.mp4
      metadata.json
  splits/
  reports/
```

---

### Task 1: Lock Asset Configuration And Smoke Test

**Files:**

```text
Modify: scripts/check_isaac_assets_config.py
Create: scripts/smoke_load_local_assets.py
Create: tracking_sdg/assets.py
Test: tests/test_assets.py
```

- [x] **Step 1: Write asset path tests**

Create `tests/test_assets.py`:

```python
from pathlib import Path

from tracking_sdg.assets import ISAAC_ASSET_ROOT, PEOPLE_CHARACTERS_DIR, BIPED_SETUP_USD, WAREHOUSE_USD, GRID_USD


def test_local_asset_paths_are_absolute():
    for path in [ISAAC_ASSET_ROOT, PEOPLE_CHARACTERS_DIR, BIPED_SETUP_USD, WAREHOUSE_USD, GRID_USD]:
        assert Path(path).is_absolute()


def test_required_local_assets_exist():
    for path in [ISAAC_ASSET_ROOT, PEOPLE_CHARACTERS_DIR, BIPED_SETUP_USD, WAREHOUSE_USD, GRID_USD]:
        assert Path(path).exists(), path
```

- [x] **Step 2: Run test and verify it fails**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python -m pytest tests/test_assets.py -q
```

Expected before implementation:

```text
ModuleNotFoundError: No module named 'tracking_sdg.assets'
```

- [x] **Step 3: Implement `tracking_sdg/assets.py`**

Create:

```python
from __future__ import annotations

from pathlib import Path


ISAAC_ASSET_ROOT = Path("/data/cgz/isaacsim_assets/Assets/Isaac/4.5")
ISAAC_DIR = ISAAC_ASSET_ROOT / "Isaac"
NVIDIA_DIR = ISAAC_ASSET_ROOT / "NVIDIA"
PEOPLE_CHARACTERS_DIR = ISAAC_DIR / "People" / "Characters"
BIPED_SETUP_USD = PEOPLE_CHARACTERS_DIR / "Biped_Setup.usd"
WAREHOUSE_USD = ISAAC_DIR / "Environments" / "Simple_Warehouse" / "full_warehouse.usd"
GRID_USD = ISAAC_DIR / "Environments" / "Grid" / "default_environment.usd"


def required_asset_paths() -> list[Path]:
    return [ISAAC_ASSET_ROOT, ISAAC_DIR, NVIDIA_DIR, PEOPLE_CHARACTERS_DIR, BIPED_SETUP_USD, WAREHOUSE_USD, GRID_USD]


def missing_asset_paths() -> list[Path]:
    return [path for path in required_asset_paths() if not path.exists()]
```

- [x] **Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_assets.py -q
```

Expected:

```text
3 passed
```

- [x] **Step 5: Create Isaac smoke script**

Create `scripts/smoke_load_local_assets.py` that:

```text
starts Isaac headless
loads WAREHOUSE_USD under /World/Warehouse if requested, otherwise uses a local plane
spawns one block proxy under /World/BlockPerson
creates one RGB camera
moves the camera for 3 frames to validate the scripted camera-rig path
writes one RGB smoke image
prints local asset path status and smoke status
os._exit(0)
```

- [x] **Step 6: Run Isaac smoke**

Run:

```bash
timeout --kill-after=10s 180s /data/IsaacLab/isaaclab.sh -p scripts/smoke_load_local_assets.py --headless --enable_cameras
```

Expected:

```text
ASSET_ROOT_OK
PEOPLE_PATH_OK
BLOCK_PROXY_OK
CAMERA_OK
RGB_OK
```

---

### Task 2: Define Episode Annotation Schema

**Files:**

```text
Create: tracking_sdg/schema.py
Test: tests/test_schema.py
```

- [x] **Step 1: Write schema tests**

Create `tests/test_schema.py`:

```python
import json

from tracking_sdg.schema import BBox2D, FrameLabel, PersonLabel


def test_frame_label_serializes_to_json_line():
    label = FrameLabel(
        episode_id="ep_000001",
        frame_id=3,
        timestamp=0.2,
        event_type="crossing",
        target_visible=True,
        persons=[
            PersonLabel(
                person_id="person_000",
                role="target",
                bbox_2d=BBox2D(10.0, 20.0, 30.0, 80.0),
                in_view=True,
                is_target=True,
            )
        ],
    )
    payload = json.loads(label.to_json_line())
    assert payload["episode_id"] == "ep_000001"
    assert payload["persons"][0]["bbox_2d"] == [10.0, 20.0, 30.0, 80.0]
```

- [x] **Step 2: Run test and verify it fails**

Run:

```bash
python -m pytest tests/test_schema.py -q
```

Expected:

```text
ModuleNotFoundError: No module named 'tracking_sdg.schema'
```

- [x] **Step 3: Implement schema dataclasses**

Create `tracking_sdg/schema.py` with:

```text
BBox2D
PersonLabel
FrameLabel
EventState
CameraParams
to_dict()
to_json_line()
```

Required fields:

```text
episode_id
frame_id
timestamp
event_type
target_visible
persons[]
person_id
role: target | distractor | hard_negative
bbox_2d
in_view
is_target
```

- [x] **Step 4: Run schema tests**

Run:

```bash
python -m pytest tests/test_schema.py -q
```

Expected:

```text
3 passed
```

---

### Task 3: Multi-Person Kinematic Event Core

**Files:**

```text
Create: tracking_sdg/characters.py
Create: tracking_sdg/events.py
Test: tests/test_characters.py
Test: tests/test_events.py
```

- [x] **Step 1: Write character state tests**

Test behavior:

```text
create target + 2 distractors
roles are stable
person ids are deterministic
all people have positive cuboid sizes
```

- [x] **Step 2: Write crossing event tests**

Test behavior:

```text
target and hard_negative approach each other
minimum distance during middle frames is less than start distance
target remains marked as target
hard_negative remains marked as hard_negative
```

- [x] **Step 3: Implement minimal generators**

Implement:

```text
PersonSpec
PersonState
create_episode_people(seed, num_distractors, num_hard_negatives)
clean_follow_states(frame, people)
crossing_states(frame, people)
exit_reenter_states(frame, people)
```

Do not load Isaac assets yet. This task is pure Python.

- [x] **Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_characters.py tests/test_events.py -q
```

Expected:

```text
5 passed
```

---

### Task 4: Episode Writer

**Files:**

```text
Create: tracking_sdg/episode_writer.py
Test: tests/test_episode_writer.py
```

- [x] **Step 1: Write writer tests**

Test behavior:

```text
creates rgb/, labels_yolo/, annotations/
writes frame_labels.jsonl
writes event_state.jsonl
writes metadata.json
writes one YOLO txt file with all visible persons
```

- [x] **Step 2: Implement writer**

Implement:

```text
EpisodeWriter(output_root, episode_id, width, height, classes)
write_rgb(frame_id, rgb_array)
write_frame_labels(frame_label)
write_event_state(event_state)
write_yolo_labels(frame_id, persons)
write_metadata()
```

YOLO class mapping:

```text
0 person
```

All target/distractor/hard_negative are class `person`; identity is only in JSONL.

- [x] **Step 3: Run tests**

Run:

```bash
python -m pytest tests/test_episode_writer.py -q
```

Expected:

```text
2 passed
```

---

### Task 5: MVP Episode Generator Script

**Files:**

```text
Create: configs/dataset_mvp.yaml
Create: scripts/run_episode_generator.py
Modify: tracking_sdg/projection.py if multi-person helper is needed
```

- [x] **Step 1: Add dataset config**

Create `configs/dataset_mvp.yaml`:

```yaml
dataset:
  name: SimRelock-Identity-MVP
  output_dir: /data/cgz/tracking_sdg/datasets/SimRelock-Identity-MVP
  fps: 15
  width: 640
  height: 480
  frames: 150
  seed: 42

scene:
  mode: simple_plane
  optional_usd_path: /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Simple_Warehouse/full_warehouse.usd

characters:
  num_distractors: 2
  num_hard_negatives: 1
  visual_mode: cuboid

camera:
  mode: scripted_first_person
  height_m: 0.65
  follow_distance_m: 2.5

event:
  type: crossing
```

- [x] **Step 2: Implement CLI skeleton**

`scripts/run_episode_generator.py` arguments:

```text
--config configs/dataset_mvp.yaml
--episode-id ep_000001
--event clean_follow|crossing|exit_reenter
--frames 150
--width 640
--height 480
--headless --enable_cameras
```

- [x] **Step 3: Implement first version with cuboid people**

Use:

```text
Isaac Lab Camera for RGB
person cuboids for visuals
per-person cuboid projection for bbox
EpisodeWriter for outputs
os._exit(code) to avoid Kit shutdown hang
```

Do not use Replicator writer in this task.

- [x] **Step 4: Run one episode**

Run:

```bash
timeout --kill-after=10s 240s /data/IsaacLab/isaaclab.sh -p scripts/run_episode_generator.py \
  --headless --enable_cameras \
  --config configs/dataset_mvp.yaml \
  --episode-id ep_000001 \
  --event crossing \
  --frames 60 \
  --width 320 \
  --height 240
```

Expected output:

```text
datasets/SimRelock-Identity-MVP/episodes/ep_000001/rgb/000000.png
datasets/SimRelock-Identity-MVP/episodes/ep_000001/labels_yolo/000000.txt
datasets/SimRelock-Identity-MVP/episodes/ep_000001/annotations/frame_labels.jsonl
datasets/SimRelock-Identity-MVP/episodes/ep_000001/annotations/event_state.jsonl
datasets/SimRelock-Identity-MVP/episodes/ep_000001/metadata.json
```

---

### Preview Utility Checkpoint

**Files:**

```text
Create: tracking_sdg/preview.py
Create: scripts/make_preview.py
Test: tests/test_preview.py
```

- [x] **Step 1: Write preview tests**

Test behavior:

```text
draw bbox/id/role overlay on one RGB frame
write preview/overlay.mp4 for a small fixture episode
```

- [x] **Step 2: Implement preview writer and CLI**

Run:

```bash
python scripts/make_preview.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_000001 --fps 15
```

Expected output:

```text
datasets/SimRelock-Identity-MVP/episodes/ep_000001/preview/overlay.mp4
```

- [x] **Step 3: Verify generated preview**

Expected:

```text
60 frames, 320x240
```

---

### Task 6: RealSense D435i And Quadruped Motion Realism

**Files:**

```text
Create: tracking_sdg/camera_profiles.py
Create: tracking_sdg/motion_noise.py
Modify: configs/dataset_mvp.yaml
Modify: scripts/run_episode_generator.py
Test: tests/test_camera_profiles.py
Test: tests/test_motion_noise.py
```

Additional robot-realism constraints:

```text
quadruped body size: length 0.70 m, width 0.31 m, height 0.40 m
camera should be mapped as a body-mounted camera, not a massless point
motion noise should have mostly stable intervals plus stochastic shake bursts
future event generation must avoid unrealistic deep overlap/collision between people and robot body
```

- [x] **Step 1: Write RealSense camera profile tests**

Create `tests/test_camera_profiles.py`:

```python
import math

from tracking_sdg.camera_profiles import REALSENSE_D435I_RGB, pinhole_intrinsics_from_fov


def test_realsense_d435i_rgb_profile_matches_robot_camera_resolution():
    profile = REALSENSE_D435I_RGB
    assert profile.width == 1280
    assert profile.height == 720
    assert profile.fps == 30
    assert math.isclose(profile.hfov_deg, 69.4)
    assert math.isclose(profile.vfov_deg, 42.5)


def test_pinhole_intrinsics_from_fov_are_centered():
    intrinsics = pinhole_intrinsics_from_fov(width=1280, height=720, hfov_deg=69.4, vfov_deg=42.5)
    assert abs(intrinsics.fx - 924.3) < 1.0
    assert abs(intrinsics.fy - 925.7) < 1.0
    assert intrinsics.cx == 640.0
    assert intrinsics.cy == 360.0
```

- [x] **Step 2: Run RealSense tests and verify they fail**

Run:

```bash
python -m pytest tests/test_camera_profiles.py -q
```

Expected:

```text
ModuleNotFoundError: No module named 'tracking_sdg.camera_profiles'
```

- [x] **Step 3: Implement camera profile module**

Create `tracking_sdg/camera_profiles.py`:

```python
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PinholeIntrinsics:
    width: int
    height: int
    fx: float
    fy: float
    cx: float
    cy: float

    def matrix(self) -> list[list[float]]:
        return [[self.fx, 0.0, self.cx], [0.0, self.fy, self.cy], [0.0, 0.0, 1.0]]


@dataclass(frozen=True)
class CameraProfile:
    name: str
    width: int
    height: int
    fps: int
    hfov_deg: float
    vfov_deg: float

    @property
    def intrinsics(self) -> PinholeIntrinsics:
        return pinhole_intrinsics_from_fov(self.width, self.height, self.hfov_deg, self.vfov_deg)


def pinhole_intrinsics_from_fov(width: int, height: int, hfov_deg: float, vfov_deg: float) -> PinholeIntrinsics:
    fx = width / (2.0 * math.tan(math.radians(hfov_deg) * 0.5))
    fy = height / (2.0 * math.tan(math.radians(vfov_deg) * 0.5))
    return PinholeIntrinsics(width=width, height=height, fx=fx, fy=fy, cx=width / 2.0, cy=height / 2.0)


REALSENSE_D435I_RGB = CameraProfile(
    name="realsense_d435i_rgb",
    width=1280,
    height=720,
    fps=30,
    hfov_deg=69.4,
    vfov_deg=42.5,
)
```

- [x] **Step 4: Write quadruped motion noise tests**

Create `tests/test_motion_noise.py`:

```python
from tracking_sdg.motion_noise import QuadrupedMotionNoise, apply_camera_motion_noise


def test_quadruped_motion_noise_is_deterministic_for_same_seed():
    model = QuadrupedMotionNoise(seed=123, bob_amplitude_m=0.03, sway_amplitude_m=0.02, yaw_amplitude_deg=2.0)
    first = model.sample(frame=10, fps=30)
    second = model.sample(frame=10, fps=30)
    assert first == second


def test_apply_camera_motion_noise_changes_pose():
    model = QuadrupedMotionNoise(seed=123, bob_amplitude_m=0.03, sway_amplitude_m=0.02, yaw_amplitude_deg=2.0)
    noisy_eye, noisy_look_at = apply_camera_motion_noise((0.0, 0.0, 0.65), (1.0, 0.0, 1.0), frame=10, fps=30, model=model)
    assert noisy_eye != (0.0, 0.0, 0.65)
    assert noisy_look_at != (1.0, 0.0, 1.0)
```

- [x] **Step 5: Run motion tests and verify they fail**

Run:

```bash
python -m pytest tests/test_motion_noise.py -q
```

Expected:

```text
ModuleNotFoundError: No module named 'tracking_sdg.motion_noise'
```

- [x] **Step 6: Implement quadruped motion noise module**

Create `tracking_sdg/motion_noise.py`:

```python
from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class CameraMotionDelta:
    dx: float
    dy: float
    dz: float
    yaw_rad: float
    pitch_rad: float


@dataclass(frozen=True)
class QuadrupedMotionNoise:
    seed: int = 42
    bob_amplitude_m: float = 0.035
    sway_amplitude_m: float = 0.025
    yaw_amplitude_deg: float = 2.5
    pitch_amplitude_deg: float = 1.5
    step_frequency_hz: float = 2.0

    def sample(self, frame: int, fps: float) -> CameraMotionDelta:
        t = frame / fps
        rng = random.Random(self.seed + frame * 7919)
        phase = 2.0 * math.pi * self.step_frequency_hz * t
        dx = 0.006 * math.sin(phase * 0.5)
        dy = self.sway_amplitude_m * math.sin(phase)
        dz = self.bob_amplitude_m * math.sin(phase * 2.0)
        yaw = math.radians(self.yaw_amplitude_deg) * math.sin(phase * 0.7) + math.radians(0.25) * rng.uniform(-1.0, 1.0)
        pitch = math.radians(self.pitch_amplitude_deg) * math.sin(phase * 1.3) + math.radians(0.20) * rng.uniform(-1.0, 1.0)
        return CameraMotionDelta(dx=dx, dy=dy, dz=dz, yaw_rad=yaw, pitch_rad=pitch)


def apply_camera_motion_noise(
    eye: tuple[float, float, float],
    look_at: tuple[float, float, float],
    frame: int,
    fps: float,
    model: QuadrupedMotionNoise,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    delta = model.sample(frame=frame, fps=fps)
    noisy_eye = (eye[0] + delta.dx, eye[1] + delta.dy, eye[2] + delta.dz)
    vx = look_at[0] - eye[0]
    vy = look_at[1] - eye[1]
    vz = look_at[2] - eye[2]
    cos_yaw = math.cos(delta.yaw_rad)
    sin_yaw = math.sin(delta.yaw_rad)
    rotated_x = vx * cos_yaw - vy * sin_yaw
    rotated_y = vx * sin_yaw + vy * cos_yaw
    rotated_z = vz + math.tan(delta.pitch_rad) * max(0.1, math.hypot(vx, vy))
    noisy_look_at = (noisy_eye[0] + rotated_x, noisy_eye[1] + rotated_y, noisy_eye[2] + rotated_z)
    return noisy_eye, noisy_look_at
```

- [x] **Step 7: Update config for robot-realistic camera defaults**

Modify `configs/dataset_mvp.yaml`:

```yaml
dataset:
  name: SimRelock-Identity-MVP
  output_dir: /data/cgz/tracking_sdg/datasets/SimRelock-Identity-MVP
  fps: 30
  width: 1280
  height: 720
  frames: 150
  seed: 42

camera:
  mode: scripted_first_person
  profile: realsense_d435i_rgb
  height_m: 0.65
  follow_distance_m: 2.5
  motion_noise:
    enabled: true
    bob_amplitude_m: 0.035
    sway_amplitude_m: 0.025
    yaw_amplitude_deg: 2.5
    pitch_amplitude_deg: 1.5
    step_frequency_hz: 2.0
    burst_probability: 0.20
    stable_scale: 0.08
```

- [x] **Step 8: Wire camera profile and motion noise into generator**

Modify `scripts/run_episode_generator.py`:

```text
use config camera.profile == realsense_d435i_rgb to set default width=1280 height=720 fps=30
derive Isaac PinholeCameraCfg focal_length from hfov_deg and horizontal_aperture
apply QuadrupedMotionNoise before camera.set_world_poses_from_view
write motion-noise settings into camera_params metadata
```

- [x] **Step 9: Run one robot-realistic smoke episode**

Run:

```bash
timeout --kill-after=10s 300s /data/IsaacLab/isaaclab.sh -p scripts/run_episode_generator.py \
  --headless --enable_cameras \
  --config configs/dataset_mvp.yaml \
  --episode-id ep_realsense_smoke \
  --event crossing \
  --frames 60
python scripts/make_preview.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_realsense_smoke --fps 30
```

Expected:

```text
datasets/SimRelock-Identity-MVP/episodes/ep_realsense_smoke/rgb/000000.png
datasets/SimRelock-Identity-MVP/episodes/ep_realsense_smoke/preview/overlay.mp4
metadata.json frame_count=60 width=1280 height=720
```

- [x] **Step 10: Manual checkpoint**

Open or inspect preview frames manually. Confirm:

```text
camera has mild quadruped-like bob/sway/yaw/pitch motion
target remains trackable despite perturbation
crossing/hard-negative is still visible
1280x720 preview plays at 30fps
```

---

### Task 7: QA Checks

**Files:**

```text
Create: tracking_sdg/qa.py
Create: scripts/qa_episode.py
Test: tests/test_qa.py
```

- [x] **Step 1: Write QA tests**

Test behavior:

```text
episode fails if no target visible in first 10 frames
episode fails if no hard_negative ever visible for crossing event
episode fails if any frame has no person bbox
episode passes valid crossing fixture
```

- [x] **Step 2: Implement QA metrics**

Metrics:

```text
frame_count
target_visible_ratio
target_initial_visible
num_distractors_visible
num_hard_negatives_visible
bbox_valid_ratio
min_target_hard_negative_distance_px
event_success_flag
```

- [x] **Step 3: Implement CLI**

Run:

```bash
python scripts/qa_episode.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_000001
```

Expected:

```text
PASS event_success_flag=true
```

---

### Task 8: Batch MVP Generation

**Files:**

```text
Create: scripts/run_batch_mvp.py
Create: datasets/SimRelock-Identity-MVP/reports/qa_report.csv
```

- [x] **Step 1: Generate 20 episodes**

Run:

```bash
python scripts/run_batch_mvp.py \
  --config configs/dataset_mvp.yaml \
  --events clean_follow,crossing,exit_reenter \
  --num-episodes 20 \
  --start-index 1000
```

- [x] **Step 2: Run QA over all episodes**

Run:

```bash
python scripts/qa_episode.py --dataset-dir datasets/SimRelock-Identity-MVP/episodes --write-report datasets/SimRelock-Identity-MVP/reports/qa_report.csv
```

Gate:

```text
>= 80% episodes PASS
all event types have at least 3 PASS episodes
```

Result:

```text
BATCH_QA pass=20/20 ratio=1.000
qa_report.csv: 26/26 PASS, ratio=1.000
EVENT_PASS clean_follow 8
EVENT_PASS crossing 11
EVENT_PASS exit_reenter 7
```

---

### Task 8.5: Isaac People Visual + Close Follow Distance

**Plan:**

```text
docs/2026-05-08-isaac-people-close-follow-plan.md
```

**Goal:**

```text
Replace block-only rendered visuals with local Isaac People USD references while keeping deterministic proxy labels, and constrain camera-target distance to 1.0-1.5 m.
```

**Key decisions:**

```text
Keep configs/dataset_mvp.yaml as the stable block baseline.
Create configs/dataset_people_mvp.yaml for Isaac People visual smoke and mini batch.
Treat 1.0-1.5 m as camera-to-target distance, not follower body-center chase distance.
Convert camera-target distance to chase distance by adding camera_forward_offset_m=0.35.
Keep bbox/identity labels generated from PersonState proxy geometry first.
Use Isaac People USDs only for rendered appearance in this task.
```

**Gate:**

```text
ep_people_close_follow_smoke QA PASS
ep_people_close_follow_smoke preview MP4 visually checked by user
camera_target_distance_m in [1.0, 1.5]
ep_001100, ep_001101, ep_001102 people visual mini batch QA PASS
People USDs visible in MP4 instead of cuboid-only blocks
```

**Result:**

```text
Implementation plan: docs/2026-05-08-isaac-people-close-follow-plan.md
Smoke episode used for visual check: ep_people_close_follow_smoke_zfix
Smoke preview: datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke_zfix/preview/overlay.mp4
Mini batch: ep_001100 clean_follow PASS, ep_001101 crossing PASS, ep_001102 exit_reenter PASS
BATCH_QA pass=3/3 ratio=1.000
qa_report_people_mvp.csv written
Final verification: 49 passed, py_compile exit code 0
```

---

### Task 9: Pipeline Integration Decision

Do not start this task until Task 8 and Task 8.5 pass.

Decision options:

```text
Option A: fake pipeline features from GT + noise
Option B: YOLO + ByteTrack only
Option C: YOLO + ByteTrack + ReID
```

Recommendation:

```text
Start with Option A for selector label plumbing.
Then implement Option B.
Add ReID only when tracklet alignment is stable.
```

Required outputs:

```text
pipeline_outputs/detections.jsonl
pipeline_outputs/tracks.jsonl
memory_samples/candidate_samples.jsonl
```

---

## Verification Commands

Run after each implementation checkpoint:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python -m pytest tests -q
python -m py_compile scripts/*.py tracking_sdg/*.py
```

Run Isaac smoke after generator changes:

```bash
timeout --kill-after=10s 240s /data/IsaacLab/isaaclab.sh -p scripts/run_episode_generator.py \
  --headless --enable_cameras \
  --config configs/dataset_mvp.yaml \
  --episode-id ep_smoke \
  --event crossing \
  --frames 30 \
  --width 320 \
  --height 240
```

Check no stuck Isaac process:

```bash
pgrep -af "run_episode_generator.py|collect_tracking_dataset_camera.py|isaaclab.sh -p scripts/run_episode" || true
```

---

## First Execution Recommendation

Start with Task 1 and Task 2 only.

Reason:

```text
Task 1 locks the asset environment and prevents network/asset surprises.
Task 2 locks the data contract before simulation code grows.
```

After Task 2, review the JSONL schema before writing the multi-person generator.
