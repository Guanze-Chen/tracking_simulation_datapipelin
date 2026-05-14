# Isaac People Close-Follow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the MVP block-only visual smoke path with Isaac Sim People visuals and constrain robot camera-to-target following distance to 1.0-1.5 m while preserving deterministic labels and QA stability.

**Architecture:** Keep the existing deterministic trajectory, bbox projection, identity metadata, writer, QA, and preview path. Add a visual layer that references local Isaac People USD characters for rendered appearance only; labels still come from `PersonState` proxy geometry so generation remains stable. Treat follow distance as camera-to-target distance and convert it to the existing follower chase distance by adding the quadruped camera forward offset.

**Tech Stack:** Isaac Sim 4.5 / Isaac Lab, local assets at `/data/cgz/isaacsim_assets/Assets/Isaac/4.5`, Python, pytest, USD references, ffmpeg preview.

---

## Scope

This is a visual realism and camera-distance upgrade, not a full human animation or Replicator GT migration.

In scope:

```text
Isaac People USD rendered characters
optional local warehouse/grid scene reference
camera-to-target distance range 1.0-1.5 m
one close-follow MP4 smoke episode
small 3-event people visual batch
QA report proving labels still pass
```

Out of scope:

```text
Replicator BasicWriter / semantic GT
animated human skeleton control
NavMesh path planning
physics collision solving
YOLO / ByteTrack / ReID integration
```

---

## File Structure Target

Create or modify these files:

```text
configs/
  dataset_people_mvp.yaml          # people visual smoke config, keeps block baseline intact

tracking_sdg/
  assets.py                        # add named local people USD constants
  follow_distance.py               # parse camera-target distance config and compute chase distance
  people_visuals.py                # deterministic person_id -> USD assignment

scripts/
  run_episode_generator.py         # scene mode + visual mode + close-follow metadata

tests/
  test_assets.py                   # assert selected people USD files exist
  test_follow_distance.py          # config parsing and chase-distance conversion
  test_people_visuals.py           # deterministic visual assignment
  test_generator.py                # config loader covers people config
```

Dataset smoke outputs:

```text
datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke/
datasets/SimRelock-Identity-MVP/episodes/ep_001100/
datasets/SimRelock-Identity-MVP/episodes/ep_001101/
datasets/SimRelock-Identity-MVP/episodes/ep_001102/
```

---

### Task 8.5.1: Add Camera-Target Distance Config

**Files:**

```text
Create: tracking_sdg/follow_distance.py
Create: tests/test_follow_distance.py
Modify: configs/dataset_people_mvp.yaml
Modify: scripts/run_episode_generator.py
```

- [ ] **Step 1: Write failing tests for close-follow config**

Create `tests/test_follow_distance.py`:

```python
import pytest

from tracking_sdg.follow_distance import (
    CameraTargetDistanceConfig,
    chase_distance_from_camera_target_distance,
    resolve_camera_target_distance_m,
)


def test_resolve_fixed_camera_target_distance():
    cfg = CameraTargetDistanceConfig.from_mapping({"mode": "fixed", "default_m": 1.2, "min_m": 1.0, "max_m": 1.5})

    assert resolve_camera_target_distance_m(cfg, episode_id="ep_test", seed=42) == pytest.approx(1.2)


def test_resolve_random_camera_target_distance_is_deterministic_and_bounded():
    cfg = CameraTargetDistanceConfig.from_mapping(
        {"mode": "random_per_episode", "default_m": 1.2, "min_m": 1.0, "max_m": 1.5}
    )

    first = resolve_camera_target_distance_m(cfg, episode_id="ep_001100", seed=42)
    second = resolve_camera_target_distance_m(cfg, episode_id="ep_001100", seed=42)

    assert 1.0 <= first <= 1.5
    assert first == pytest.approx(second)


def test_chase_distance_accounts_for_front_camera_offset():
    assert chase_distance_from_camera_target_distance(1.2, camera_forward_offset_m=0.35) == pytest.approx(1.55)


def test_invalid_target_distance_range_is_rejected():
    with pytest.raises(ValueError, match="min_m must be <= max_m"):
        CameraTargetDistanceConfig.from_mapping({"mode": "fixed", "default_m": 1.2, "min_m": 1.5, "max_m": 1.0})
```

- [ ] **Step 2: Run test and verify it fails**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python -m pytest tests/test_follow_distance.py -q
```

Expected:

```text
ModuleNotFoundError: No module named 'tracking_sdg.follow_distance'
```

- [ ] **Step 3: Implement `tracking_sdg/follow_distance.py`**

Create:

```python
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CameraTargetDistanceConfig:
    mode: str
    min_m: float
    max_m: float
    default_m: float

    @classmethod
    def from_mapping(cls, value: dict[str, Any] | None) -> "CameraTargetDistanceConfig":
        data = value or {}
        cfg = cls(
            mode=str(data.get("mode", "fixed")),
            min_m=float(data.get("min_m", data.get("default_m", 1.2))),
            max_m=float(data.get("max_m", data.get("default_m", 1.2))),
            default_m=float(data.get("default_m", 1.2)),
        )
        if cfg.min_m > cfg.max_m:
            raise ValueError("min_m must be <= max_m")
        if cfg.mode not in {"fixed", "random_per_episode"}:
            raise ValueError(f"unknown target distance mode: {cfg.mode}")
        if not (cfg.min_m <= cfg.default_m <= cfg.max_m):
            raise ValueError("default_m must be inside [min_m, max_m]")
        return cfg


def _episode_seed(seed: int, episode_id: str) -> int:
    digest = hashlib.sha256(f"{seed}:{episode_id}".encode("utf-8")).hexdigest()
    return int(digest[:16], 16)


def resolve_camera_target_distance_m(cfg: CameraTargetDistanceConfig, episode_id: str, seed: int) -> float:
    if cfg.mode == "fixed":
        return cfg.default_m
    rng = random.Random(_episode_seed(seed, episode_id))
    return rng.uniform(cfg.min_m, cfg.max_m)


def chase_distance_from_camera_target_distance(camera_target_distance_m: float, camera_forward_offset_m: float) -> float:
    return camera_target_distance_m + camera_forward_offset_m
```

- [ ] **Step 4: Add people config distance block**

Create `configs/dataset_people_mvp.yaml` by copying `configs/dataset_mvp.yaml` and changing only these fields:

```yaml
scene:
  mode: usd_reference
  usd_path: /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Grid/default_environment.usd
  fallback_mode: simple_plane

characters:
  num_distractors: 2
  num_hard_negatives: 1
  visual_mode: isaac_people

camera:
  mode: scripted_first_person
  profile: realsense_d435i_rgb
  height_m: 0.65
  target_distance:
    mode: random_per_episode
    min_m: 1.0
    max_m: 1.5
    default_m: 1.2
  mount:
    platform: quadruped
    body_length_m: 0.70
    body_width_m: 0.31
    body_height_m: 0.40
    camera_height_m: 0.65
    camera_forward_offset_m: 0.35
```

- [ ] **Step 5: Wire distance into generator**

Modify `scripts/run_episode_generator.py`:

```python
from tracking_sdg.follow_distance import (
    CameraTargetDistanceConfig,
    chase_distance_from_camera_target_distance,
    resolve_camera_target_distance_m,
)
```

Inside `run_episode()`, after `seed` is resolved:

```python
target_distance_cfg = CameraTargetDistanceConfig.from_mapping(camera_cfg.get("target_distance"))
camera_forward_offset_m = float(camera_cfg.get("mount", {}).get("camera_forward_offset_m", 0.35))
camera_target_distance_m = resolve_camera_target_distance_m(
    target_distance_cfg,
    episode_id=args_cli.episode_id,
    seed=seed,
)
chase_distance_m = chase_distance_from_camera_target_distance(
    camera_target_distance_m,
    camera_forward_offset_m=camera_forward_offset_m,
)
```

Replace both existing `follow_distance=float(camera_cfg.get("follow_distance_m", 2.5))` usages with:

```python
follow_distance=chase_distance_m
```

Replace the hard-coded camera forward offset call with:

```python
camera_eye = camera_pose_from_follower(
    follower,
    height=float(camera_cfg.get("height_m", 0.65)),
    forward_offset=camera_forward_offset_m,
)
```

Add metadata:

```python
"target_distance": {
    "camera_target_distance_m": camera_target_distance_m,
    "chase_distance_m": chase_distance_m,
    "camera_forward_offset_m": camera_forward_offset_m,
},
```

- [ ] **Step 6: Run close-follow tests**

Run:

```bash
python -m pytest tests/test_follow_distance.py tests/test_generator.py -q
```

Expected:

```text
all selected tests pass
```

---

### Task 8.5.2: Add Isaac People Visual Catalog

**Files:**

```text
Modify: tracking_sdg/assets.py
Create: tracking_sdg/people_visuals.py
Modify: tests/test_assets.py
Create: tests/test_people_visuals.py
```

- [ ] **Step 1: Add asset tests for selected people USDs**

Modify `tests/test_assets.py` imports:

```python
from tracking_sdg.assets import DEFAULT_PEOPLE_USDS
```

Add:

```python
def test_default_people_usds_exist():
    assert len(DEFAULT_PEOPLE_USDS) >= 4
    for path in DEFAULT_PEOPLE_USDS:
        assert Path(path).exists(), path
        assert path.suffix == ".usd"
```

- [ ] **Step 2: Run asset test and verify it fails**

Run:

```bash
python -m pytest tests/test_assets.py::test_default_people_usds_exist -q
```

Expected:

```text
ImportError: cannot import name 'DEFAULT_PEOPLE_USDS'
```

- [ ] **Step 3: Add default people USD constants**

Modify `tracking_sdg/assets.py`:

```python
DEFAULT_PEOPLE_USDS = [
    PEOPLE_CHARACTERS_DIR / "F_Business_02" / "F_Business_02.usd",
    PEOPLE_CHARACTERS_DIR / "F_Medical_01" / "F_Medical_01.usd",
    PEOPLE_CHARACTERS_DIR / "M_Medical_01" / "M_Medical_01.usd",
    PEOPLE_CHARACTERS_DIR / "male_adult_construction_01_new" / "male_adult_construction_01_new.usd",
    PEOPLE_CHARACTERS_DIR / "female_adult_police_02" / "female_adult_police_02.usd",
]
```

Append these paths to `required_asset_paths()` only if the people visual config should hard-fail when they are missing:

```python
return [
    ISAAC_ASSET_ROOT,
    ISAAC_DIR,
    NVIDIA_DIR,
    PEOPLE_CHARACTERS_DIR,
    BIPED_SETUP_USD,
    WAREHOUSE_USD,
    GRID_USD,
    *DEFAULT_PEOPLE_USDS,
]
```

- [ ] **Step 4: Write visual assignment tests**

Create `tests/test_people_visuals.py`:

```python
from pathlib import Path

from tracking_sdg.assets import DEFAULT_PEOPLE_USDS
from tracking_sdg.characters import create_episode_people
from tracking_sdg.people_visuals import assign_people_visuals


def test_assign_people_visuals_is_deterministic():
    people = create_episode_people(seed=42, num_distractors=2, num_hard_negatives=1)

    first = assign_people_visuals(people, DEFAULT_PEOPLE_USDS, seed=42)
    second = assign_people_visuals(people, DEFAULT_PEOPLE_USDS, seed=42)

    assert first == second


def test_assign_people_visuals_returns_existing_usd_paths():
    people = create_episode_people(seed=42, num_distractors=2, num_hard_negatives=1)
    assignments = assign_people_visuals(people, DEFAULT_PEOPLE_USDS, seed=42)

    assert set(assignments) == {person.person_id for person in people}
    for path in assignments.values():
        assert Path(path).exists()
```

- [ ] **Step 5: Implement `tracking_sdg/people_visuals.py`**

Create:

```python
from __future__ import annotations

import random
from pathlib import Path
from typing import Sequence

from tracking_sdg.characters import PersonSpec


def assign_people_visuals(people: Sequence[PersonSpec], usd_paths: Sequence[Path], seed: int) -> dict[str, Path]:
    if not usd_paths:
        raise ValueError("at least one people USD path is required")
    ordered_paths = list(usd_paths)
    rng = random.Random(seed)
    rng.shuffle(ordered_paths)
    return {
        person.person_id: ordered_paths[index % len(ordered_paths)]
        for index, person in enumerate(sorted(people, key=lambda item: item.person_id))
    }
```

- [ ] **Step 6: Run people visual unit tests**

Run:

```bash
python -m pytest tests/test_assets.py tests/test_people_visuals.py -q
```

Expected:

```text
all selected tests pass
```

---

### Task 8.5.3: Reference Isaac People And Scene USDs In The Generator

**Files:**

```text
Modify: scripts/run_episode_generator.py
Modify: tests/test_generator.py
```

- [ ] **Step 1: Add config loader test for people config**

Add to `tests/test_generator.py`:

```python
def test_load_people_mvp_config_uses_isaac_people_and_close_follow():
    config = load_dataset_config(Path("configs/dataset_people_mvp.yaml"))

    assert config["characters"]["visual_mode"] == "isaac_people"
    assert config["camera"]["target_distance"]["min_m"] == 1.0
    assert config["camera"]["target_distance"]["max_m"] == 1.5
    assert config["scene"]["mode"] == "usd_reference"
```

- [ ] **Step 2: Run config test and verify it fails before config exists**

Run:

```bash
python -m pytest tests/test_generator.py::test_load_people_mvp_config_uses_isaac_people_and_close_follow -q
```

Expected:

```text
FileNotFoundError: configs/dataset_people_mvp.yaml
```

- [ ] **Step 3: Add USD reference helper imports**

Modify `scripts/run_episode_generator.py`:

```python
from pxr import UsdGeom  # noqa: E402

from tracking_sdg.assets import DEFAULT_PEOPLE_USDS, GRID_USD, WAREHOUSE_USD
from tracking_sdg.people_visuals import assign_people_visuals
```

- [ ] **Step 4: Add helper for USD references**

Add to `scripts/run_episode_generator.py` after imports:

```python
def _add_usd_reference(prim_path: str, usd_path: Path) -> str:
    stage = simulation_app.context.get_stage()
    UsdGeom.Xform.Define(stage, prim_path)
    prim = stage.GetPrimAtPath(prim_path)
    prim.GetReferences().AddReference(str(usd_path))
    return prim_path
```

- [ ] **Step 5: Replace scene spawn with optional USD scene**

Change `_spawn_scene()` signature:

```python
def _spawn_scene(scene_cfg: dict) -> None:
```

Implement:

```python
mode = str(scene_cfg.get("mode", "simple_plane"))
if mode == "usd_reference":
    usd_path = Path(scene_cfg.get("usd_path") or scene_cfg.get("optional_usd_path") or GRID_USD)
    if usd_path.exists():
        _add_usd_reference("/World/Scene", usd_path)
    else:
        ground_cfg = sim_utils.GroundPlaneCfg(size=(18.0, 18.0))
        ground_cfg.func("/World/GroundPlane", ground_cfg)
elif mode == "simple_plane":
    ground_cfg = sim_utils.GroundPlaneCfg(size=(18.0, 18.0))
    ground_cfg.func("/World/GroundPlane", ground_cfg)
else:
    raise ValueError(f"unknown scene.mode: {mode}")
```

Keep the existing dome/key lights after the mode branch.

- [ ] **Step 6: Add people visual spawning**

Replace `_spawn_person_cuboid(person)` with:

```python
def _spawn_person_visual(person: PersonSpec, visual_mode: str, usd_path: Path | None = None) -> str:
    prim_path = f"/World/People/{person.person_id}"
    if visual_mode == "isaac_people":
        if usd_path is None:
            raise ValueError("usd_path is required when visual_mode=isaac_people")
        return _add_usd_reference(prim_path, usd_path)
    if visual_mode == "cuboid":
        return _spawn_person_cuboid(person)
    raise ValueError(f"unknown characters.visual_mode: {visual_mode}")
```

In `run_episode()` before prim spawning:

```python
visual_mode = str(character_cfg.get("visual_mode", "cuboid"))
visual_assignments = assign_people_visuals(people, DEFAULT_PEOPLE_USDS, seed=seed) if visual_mode == "isaac_people" else {}
```

Replace:

```python
_spawn_scene()
prim_views = {person.person_id: XFormPrim(_spawn_person_cuboid(person)) for person in people}
```

with:

```python
_spawn_scene(config.get("scene", {}))
prim_views = {
    person.person_id: XFormPrim(
        _spawn_person_visual(person, visual_mode=visual_mode, usd_path=visual_assignments.get(person.person_id))
    )
    for person in people
}
```

Add metadata:

```python
"visual_mode": visual_mode,
"people_usd": {person_id: str(path) for person_id, path in visual_assignments.items()},
```

- [ ] **Step 7: Run non-Isaac unit tests**

Run:

```bash
python -m pytest tests/test_assets.py tests/test_people_visuals.py tests/test_follow_distance.py tests/test_generator.py -q
```

Expected:

```text
all selected tests pass
```

---

### Task 8.5.4: Generate A Close-Follow People MP4 Smoke Episode

**Files:**

```text
Output: datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke
Output: datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke/preview/overlay_ffmpeg.mp4
```

- [ ] **Step 1: Run Isaac people smoke**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
/data/IsaacLab/isaaclab.sh -p scripts/run_episode_generator.py \
  --headless \
  --enable_cameras \
  --config configs/dataset_people_mvp.yaml \
  --episode-id ep_people_close_follow_smoke \
  --event crossing \
  --frames 90
```

Expected:

```text
EPISODE_OK /data/cgz/tracking_sdg/datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke
```

- [ ] **Step 2: Run QA**

Run:

```bash
python scripts/qa_episode.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke
```

Expected:

```text
PASS event_success_flag=true
```

- [ ] **Step 3: Generate MP4 preview**

Run:

```bash
python scripts/make_preview.py \
  --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke \
  --fps 30
```

Expected:

```text
preview mp4 written under preview/
```

- [ ] **Step 4: Inspect metadata distance**

Run:

```bash
python - <<'PY'
import json
from pathlib import Path

path = Path("datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke/annotations/camera_params.jsonl")
first = json.loads(path.open().readline())
target_distance = first["metadata"]["target_distance"]["camera_target_distance_m"]
print(f"camera_target_distance_m={target_distance:.3f}")
assert 1.0 <= target_distance <= 1.5
PY
```

Expected:

```text
camera_target_distance_m=...
```

The assertion must pass.

---

### Task 8.5.5: Run Three-Event People Visual Mini Batch

**Files:**

```text
Output: datasets/SimRelock-Identity-MVP/episodes/ep_001100
Output: datasets/SimRelock-Identity-MVP/episodes/ep_001101
Output: datasets/SimRelock-Identity-MVP/episodes/ep_001102
Output: datasets/SimRelock-Identity-MVP/reports/qa_report_people_mvp.csv
```

- [ ] **Step 1: Run 3-event people batch**

Run:

```bash
python scripts/run_batch_mvp.py \
  --config configs/dataset_people_mvp.yaml \
  --events clean_follow,crossing,exit_reenter \
  --num-episodes 3 \
  --start-index 1100 \
  --frames 90 \
  --make-preview
```

Expected:

```text
BATCH_QA pass=3/3 ratio=1.000
```

- [ ] **Step 2: Write people QA report**

Run:

```bash
python scripts/qa_episode.py \
  --dataset-dir datasets/SimRelock-Identity-MVP/episodes \
  --write-report datasets/SimRelock-Identity-MVP/reports/qa_report_people_mvp.csv
```

Expected:

```text
all ep_001100, ep_001101, ep_001102 lines are PASS
```

- [ ] **Step 3: Verify previews exist**

Run:

```bash
find datasets/SimRelock-Identity-MVP/episodes/ep_00110*/preview -name '*.mp4' | sort
```

Expected:

```text
datasets/SimRelock-Identity-MVP/episodes/ep_001100/preview/overlay_ffmpeg.mp4
datasets/SimRelock-Identity-MVP/episodes/ep_001101/preview/overlay_ffmpeg.mp4
datasets/SimRelock-Identity-MVP/episodes/ep_001102/preview/overlay_ffmpeg.mp4
```

---

## Gate 8.5

Do not start Task 9 until all conditions pass:

```text
ep_people_close_follow_smoke writes RGB, labels, camera_params, metadata
ep_people_close_follow_smoke QA PASS
ep_people_close_follow_smoke preview MP4 is visually checked by the user
camera_target_distance_m is in [1.0, 1.5]
ep_001100, ep_001101, ep_001102 all QA PASS
People USDs are visible in MP4 instead of cuboid-only blocks
```

If Isaac People USD references render incorrectly or are too slow:

```text
keep configs/dataset_mvp.yaml block baseline unchanged
debug only configs/dataset_people_mvp.yaml
fallback to one person USD first, then expand to multiple USDs
```

---

## Execution Result

Completed implementation notes:

```text
configs/dataset_people_mvp.yaml created for Isaac People visual smoke and mini batch.
camera_target_distance_m is resolved per episode in [1.0, 1.5].
chase_distance_m keeps the camera-forward offset separate from the requested camera-target distance.
Isaac People USDs render through visual_mode=isaac_people.
Cuboid baseline remains available through configs/dataset_mvp.yaml.
QA now treats exit_reenter as event-aware: a short no-visible-person gap is allowed.
```

Smoke and mini-batch outputs:

```text
datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke_zfix
datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke_zfix/preview/overlay.mp4
datasets/SimRelock-Identity-MVP/episodes/ep_001100/preview/overlay.mp4
datasets/SimRelock-Identity-MVP/episodes/ep_001101/preview/overlay.mp4
datasets/SimRelock-Identity-MVP/episodes/ep_001102/preview/overlay.mp4
datasets/SimRelock-Identity-MVP/reports/qa_report_people_mvp.csv
```

Verification result:

```text
ep_people_close_follow_smoke_zfix QA PASS
ep_001100 clean_follow QA PASS
ep_001101 crossing QA PASS
ep_001102 exit_reenter QA PASS
BATCH_QA pass=3/3 ratio=1.000
python -m pytest tests -q: 49 passed
python -m py_compile scripts/*.py tracking_sdg/*.py: exit code 0
```

Known visual note:

```text
At 1.0-1.5 m camera-target distance, the rendered view is a close chest/torso first-person view.
Full-body visibility is not expected at every frame with the D435i-style FOV.
```

---

## Final Verification

Run after implementation:

```bash
python -m pytest tests -q
python -m py_compile scripts/*.py tracking_sdg/*.py
python scripts/qa_episode.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_people_close_follow_smoke
python scripts/qa_episode.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_001100
python scripts/qa_episode.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_001101
python scripts/qa_episode.py --episode-dir datasets/SimRelock-Identity-MVP/episodes/ep_001102
```

Expected:

```text
pytest: all tests pass
py_compile: exit code 0
all four QA commands PASS
```
