# Task H Event Quality Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate more natural long `out_of_view` episodes and validate deterministic obstacle-driven `partial_occlusion` probes.

**Architecture:** Keep Task G event semantics and visible-object-only YOLO labels. Add scenario-level occluder configuration only after first validating a long out-of-view scenario. Thread occluders through existing Workstation IRA wrapper so the Isaac Sim installation remains untouched.

**Tech Stack:** Python 3, pytest, PyYAML scenario specs, Isaac Sim 4.5 Workstation IRA, USD stage prim creation in `scripts/sdg_scheduler_profiled.py`.

---

## File Map

- Modify: `tracking_sdg/scenario_spec.py`
  - Parse optional `occluders` per episode.
- Modify: `tracking_sdg/workstation_pipeline.py`
  - Carry occluder specs on `WorkstationIraEpisodeRequest`.
- Modify: `tracking_sdg/scenario_runner.py`
  - Pass episode occluders into the request and metadata.
- Modify: `tracking_sdg/workstation_ira.py`
  - Add `--occluder-spec` command arguments.
- Modify: `scripts/sdg_scheduler_profiled.py`
  - Parse occluder JSON and inject deterministic cube/panel prims after Agent SDG scene setup.
- Modify: `tracking_sdg/qa.py`
  - Add probe-level partial occlusion bbox-area metrics.
- Create: `configs/task_h_out_of_view_long_001.yaml`
  - Long route first; no new occluder code required.
- Create: `configs/task_h_partial_occlusion_short_001.yaml`
  - Short occluder probe after occluder support exists.
- Modify tests:
  - `tests/test_scenario_spec.py`
  - `tests/test_scenario_runner.py`
  - `tests/test_workstation_ira.py`
  - `tests/test_sdg_scheduler_profiled.py`
  - `tests/test_qa.py`

## Task 1: Long Out-Of-View Scenario Config

**Files:**

- Create: `configs/task_h_out_of_view_long_001.yaml`
- Test: `tests/test_scenario_spec.py`

- [ ] **Step 1: Write the failing config-load test**

Add this test to `tests/test_scenario_spec.py`:

```python
def test_load_task_h_out_of_view_long_config():
    scenario_set = load_scenario_set(Path("configs/task_h_out_of_view_long_001.yaml"))

    assert scenario_set.scenario_set_id == "task_h_out_of_view_long_001"
    assert scenario_set.render.simulation_length >= 600
    assert scenario_set.follow_camera.follow_frame_lag >= 120
    assert len(scenario_set.episodes) == 1
    episode = scenario_set.episodes[0]
    assert episode.scenario_type == "out_of_view_long"
    assert episode.route_template == "occlusion_turn_probe"
    assert len(episode.target_waypoints) >= 6
    assert episode.intended_events[0].type == "out_of_view"
```

- [ ] **Step 2: Run the test and verify it fails**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python -m pytest tests/test_scenario_spec.py::test_load_task_h_out_of_view_long_config -q
```

Expected:

```text
FAILED ... FileNotFoundError
```

- [ ] **Step 3: Create the long out-of-view config**

Create `configs/task_h_out_of_view_long_001.yaml`:

```yaml
scenario_set_id: task_h_out_of_view_long_001
output_root: /data/cgz/tracking_sdg/datasets/task_h_out_of_view_long_001
work_root: /data/cgz/tracking_sdg/tmp/task_h_out_of_view_long_001

render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 720
  seed: 123456

follow_camera:
  enabled: true
  mode: target-joint
  target_joint: Pelvis
  follow_distance: 1.6
    camera_height: 0.45
  look_at_height: 1.2
  follow_frame_lag: 150

episodes:
  - episode_id: out_of_view_long_001
    scenario_type: out_of_view_long
    route_template: occlusion_turn_probe
    target_character_name: Character_01
    target_waypoints:
      - [0.0, 0.0, 0.0]
      - [1.5, 0.0, 0.0]
      - [3.0, 0.3, 0.0]
      - [3.8, 1.2, 0.0]
      - [3.6, 2.4, 0.0]
      - [2.4, 3.1, 0.0]
      - [1.0, 2.8, 0.0]
      - [0.2, 1.7, 0.0]
    intended_events:
      - type: out_of_view
        approx_frame_range: [220, 520]
```

- [ ] **Step 4: Run the test and dry-run**

Run:

```bash
python -m pytest tests/test_scenario_spec.py::test_load_task_h_out_of_view_long_config -q
python scripts/run_scenario_set.py --config configs/task_h_out_of_view_long_001.yaml --dry-run
```

Expected:

```text
1 passed
dry-run prints out_of_view_long_001
```

## Task 2: Run And Calibrate Long Out-Of-View

**Files:**

- Modify if needed: `configs/task_h_out_of_view_long_001.yaml`
- Output: `datasets/task_h_out_of_view_long_001/dataset_summary.json`

- [ ] **Step 1: Check no Isaac job is already active**

Run:

```bash
ps -eo pid,etime,cmd | grep -E "run_scenario_set|sdg_scheduler_profiled|isaacsim/kit/python" | grep -v grep || true
```

Expected:

```text
no active Isaac job for this project
```

- [ ] **Step 2: Run the long scenario**

Run:

```bash
python scripts/run_scenario_set.py --config configs/task_h_out_of_view_long_001.yaml --run --stop-on-failure
```

Expected:

```text
out_of_view_long_001 generated with frame_count 720
```

- [ ] **Step 3: Inspect QA**

Run:

```bash
python scripts/qa_episode.py --episode-dir datasets/task_h_out_of_view_long_001/episodes/out_of_view_long_001 --json
```

Expected pass shape:

```text
event_success_flag: true
target_lost_frame_count: >0
target_reappeared_after_loss: true
intended_lost_event_success: true
```

- [ ] **Step 4: If the event window is wrong, re-convert instead of relaunching**

Find actual lost ranges:

```bash
python3 - <<'PY'
import json
from pathlib import Path
p = Path("datasets/task_h_out_of_view_long_001/episodes/out_of_view_long_001/annotations/frame_labels.jsonl")
frames = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
lost = [int(frame["frame_id"]) for frame in frames if not frame.get("target_visible")]
ranges = []
if lost:
    start = prev = lost[0]
    for frame_id in lost[1:]:
        if frame_id != prev + 1:
            ranges.append((start, prev))
            start = frame_id
        prev = frame_id
    ranges.append((start, prev))
print(ranges)
PY
```

Then update only `approx_frame_range` in the config and run:

```bash
python scripts/run_scenario_set.py --config configs/task_h_out_of_view_long_001.yaml --convert-existing --stop-on-failure
```

- [ ] **Step 5: Record preview and summary in memory**

Append a short result section to `2026-05-12-memory.md` with:

```text
Task H out_of_view_long_001:
dataset path:
frame_count:
target_lost_frame_count:
observed lost ranges:
preview path:
QA command/result:
```

### Task 1-2 Execution Result

Implemented and verified:

```text
configs/task_h_out_of_view_long_001.yaml
tests/test_scenario_spec.py::test_load_task_h_out_of_view_long_config
```

Generated dataset:

```text
/data/cgz/tracking_sdg/datasets/task_h_out_of_view_long_001
```

Final calibrated event window:

```text
out_of_view approx_frame_range: [181, 377]
```

Result:

```text
episode: out_of_view_long_001
frame_count: 720
qa_pass: true
target_visible_ratio: 0.8375
empty_frame_ratio: 0.1638888888888889
bbox_valid_ratio: 0.9983416252072969
target_lost_frame_count: 117
target_reappeared_after_loss: true
intended_lost_event_success: true
observed lost ranges: [(181, 187), (190, 193), (204, 222), (277, 360), (375, 377)]
preview: /data/cgz/tracking_sdg/datasets/task_h_out_of_view_long_001/episodes/out_of_view_long_001/preview/overlay.mp4
```

Verification:

```text
python scripts/run_scenario_set.py --config configs/task_h_out_of_view_long_001.yaml --run --stop-on-failure
python scripts/run_scenario_set.py --config configs/task_h_out_of_view_long_001.yaml --convert-existing --stop-on-failure
python scripts/qa_episode.py --episode-dir datasets/task_h_out_of_view_long_001/episodes/out_of_view_long_001 --json
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
58 passed in 0.49s
```

### Camera Quality Follow-Up Result

Problem observed in `task_h_out_of_view_long_001`:

```text
1. The camera barely moved at the beginning because follow_frame_lag=150 reused the first history frame for roughly five seconds.
2. Turns looked deliberate and camera-driven because route heading deltas were large and camera forward came directly from raw Pelvis frame deltas.
3. After the target stopped around 17s, Pelvis idle motion caused camera transform jitter.
```

Implemented:

```text
tracking_sdg/workstation_camera.py:
  effective_frame_lag()
  StationaryCameraLockState
  apply_stationary_camera_lock()

Scenario/config/command plumbing:
  follow_lag_ramp_frames
  stationary_lock_frames
  stationary_movement_epsilon
```

Generated comparison config and dataset:

```text
configs/task_h_out_of_view_quality_001.yaml
/data/cgz/tracking_sdg/datasets/task_h_out_of_view_quality_001
```

Final calibrated event window:

```text
out_of_view approx_frame_range: [262, 341]
```

Result:

```text
episode: out_of_view_quality_001
frame_count: 720
qa_pass: true
target_visible_ratio: 0.8888888888888888
empty_frame_ratio: 0.1111111111111111
bbox_valid_ratio: 1.0
target_lost_frame_count: 80
target_reappeared_after_loss: true
intended_lost_event_success: true
observed lost ranges: [(262, 341)]
preview: /data/cgz/tracking_sdg/datasets/task_h_out_of_view_quality_001/episodes/out_of_view_quality_001/preview/overlay.mp4
```

Measured improvement:

```text
old start cameraViewTransform max diff: 2.6822
new start cameraViewTransform max diff: 0.4388

old after-17s cameraViewTransform mean diff: 1.0852
new after-17s cameraViewTransform mean diff: 0.0
```

Verification:

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
64 passed in 0.49s

python scripts/qa_episode.py --episode-dir datasets/task_h_out_of_view_quality_001/episodes/out_of_view_quality_001 --json
event_success_flag=true
```

## Task 3: Add Occluder Scenario Spec

**Files:**

- Modify: `tracking_sdg/scenario_spec.py`
- Modify: `tests/test_scenario_spec.py`

- [ ] **Step 1: Write the failing parser test**

Add this test:

```python
def test_parse_episode_occluders(tmp_path: Path):
    config = tmp_path / "occluder.yaml"
    config.write_text(
        """
scenario_set_id: occluder_parse_test
output_root: /tmp/occluder_parse_test
work_root: /tmp/occluder_parse_test_work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 120
follow_camera:
  enabled: true
episodes:
  - episode_id: occlusion_short_001
    scenario_type: partial_occlusion_short
    route_template: straight
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [3, 0, 0]
    occluders:
      - name: panel_001
        position: [1.5, -0.35, 0.9]
        scale: [0.08, 1.0, 1.8]
        color: [0.08, 0.08, 0.08]
    intended_events:
      - type: partial_occlusion
        approx_frame_range: [50, 90]
""",
        encoding="utf-8",
    )

    scenario_set = load_scenario_set(config)
    occluder = scenario_set.episodes[0].occluders[0]

    assert occluder.name == "panel_001"
    assert occluder.position == (1.5, -0.35, 0.9)
    assert occluder.scale == (0.08, 1.0, 1.8)
    assert occluder.color == (0.08, 0.08, 0.08)
```

- [ ] **Step 2: Run the test and verify it fails**

Run:

```bash
python -m pytest tests/test_scenario_spec.py::test_parse_episode_occluders -q
```

Expected:

```text
FAILED ... AttributeError: 'EpisodeSpec' object has no attribute 'occluders'
```

- [ ] **Step 3: Implement the dataclass and parser**

In `tracking_sdg/scenario_spec.py`, add:

```python
@dataclass(frozen=True)
class OccluderSpec:
    name: str
    position: Waypoint3D
    scale: Waypoint3D
    color: tuple[float, float, float] = (0.1, 0.1, 0.1)
```

Add `occluders` to `EpisodeSpec`:

```python
occluders: tuple[OccluderSpec, ...] = field(default_factory=tuple)
```

In `_parse_episode`, add:

```python
occluders=tuple(_parse_occluder(item) for item in payload.get("occluders", []) or []),
```

Add:

```python
def _parse_occluder(payload: Any) -> OccluderSpec:
    if not isinstance(payload, dict):
        raise ValueError("each occluder must be a mapping")
    color = payload.get("color", [0.1, 0.1, 0.1])
    return OccluderSpec(
        name=_required_str(payload, "name"),
        position=_parse_single_vec3(_required_list(payload, "position"), "occluder.position"),
        scale=_parse_single_vec3(_required_list(payload, "scale"), "occluder.scale"),
        color=_parse_single_vec3(color, "occluder.color"),
    )


def _parse_single_vec3(value: list[Any], field_name: str) -> Waypoint3D:
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{field_name} must be [x, y, z]")
    return (float(value[0]), float(value[1]), float(value[2]))
```

- [ ] **Step 4: Run the parser test**

Run:

```bash
python -m pytest tests/test_scenario_spec.py::test_parse_episode_occluders -q
```

Expected:

```text
1 passed
```

## Task 4: Thread Occluders To Workstation Command

**Files:**

- Modify: `tracking_sdg/workstation_pipeline.py`
- Modify: `tracking_sdg/scenario_runner.py`
- Modify: `tracking_sdg/workstation_ira.py`
- Modify: `tests/test_scenario_runner.py`
- Modify: `tests/test_workstation_ira.py`

- [ ] **Step 1: Write request/command tests**

In `tests/test_workstation_ira.py`, add:

```python
def test_build_workstation_ira_command_accepts_occluder_specs(tmp_path: Path):
    command = build_workstation_ira_command(
        tmp_path / "config.yaml",
        occluder_specs=[
            {
                "name": "panel_001",
                "position": [1.5, -0.35, 0.9],
                "scale": [0.08, 1.0, 1.8],
                "color": [0.08, 0.08, 0.08],
            }
        ],
    )

    assert "--occluder-spec" in command
    payload = command[command.index("--occluder-spec") + 1]
    assert '"panel_001"' in payload
    assert '"position": [1.5, -0.35, 0.9]' in payload
```

In `tests/test_scenario_runner.py`, add:

```python
def test_build_episode_request_carries_occluders(tmp_path: Path):
    scenario_set = load_scenario_set(Path("configs/task_h_partial_occlusion_short_001.yaml"))
    request = build_episode_request(scenario_set, scenario_set.episodes[0])

    assert request.occluders[0]["name"] == "panel_001"
    assert request.occluders[0]["position"] == [1.5, -0.35, 0.9]
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest \
  tests/test_workstation_ira.py::test_build_workstation_ira_command_accepts_occluder_specs \
  tests/test_scenario_runner.py::test_build_episode_request_carries_occluders \
  -q
```

Expected:

```text
FAILED ... unexpected keyword argument 'occluder_specs'
FAILED ... FileNotFoundError or missing occluders
```

- [ ] **Step 3: Add `occluders` to request and command builder**

In `tracking_sdg/workstation_pipeline.py`, add to `WorkstationIraEpisodeRequest`:

```python
occluders: Sequence[dict[str, Any]] = ()
```

Pass it into `build_workstation_ira_command`:

```python
occluder_specs=request.occluders,
```

In `tracking_sdg/workstation_ira.py`, import `json` and add parameter:

```python
occluder_specs: Sequence[dict[str, object]] = (),
```

Append command args:

```python
for spec in occluder_specs:
    command.extend(["--occluder-spec", json.dumps(spec)])
```

In `tracking_sdg/scenario_runner.py`, add helper:

```python
def occluder_metadata(episode: EpisodeSpec) -> list[dict[str, Any]]:
    return [
        {
            "name": item.name,
            "position": list(item.position),
            "scale": list(item.scale),
            "color": list(item.color),
        }
        for item in episode.occluders
    ]
```

Set request field:

```python
occluders=tuple(occluder_metadata(episode)),
```

Add `"occluders": occluder_metadata(episode)` to `scenario_metadata`.

- [ ] **Step 4: Create short occlusion config**

Create `configs/task_h_partial_occlusion_short_001.yaml`:

```yaml
scenario_set_id: task_h_partial_occlusion_short_001
output_root: /data/cgz/tracking_sdg/datasets/task_h_partial_occlusion_short_001
work_root: /data/cgz/tracking_sdg/tmp/task_h_partial_occlusion_short_001

render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 240
  seed: 123456

follow_camera:
  enabled: true
  mode: target-joint
  target_joint: Pelvis
  follow_distance: 1.6
  camera_height: 0.45
  look_at_height: 1.2
  follow_frame_lag: 0

episodes:
  - episode_id: partial_occlusion_short_001
    scenario_type: partial_occlusion_short
    route_template: straight
    target_character_name: Character_01
    target_waypoints:
      - [0.0, 0.0, 0.0]
      - [3.0, 0.0, 0.0]
    occluders:
      - name: panel_001
        position: [1.5, -0.35, 0.9]
        scale: [0.08, 1.0, 1.8]
        color: [0.08, 0.08, 0.08]
    intended_events:
      - type: partial_occlusion
        approx_frame_range: [70, 150]
```

- [ ] **Step 5: Run tests**

Run:

```bash
python -m pytest \
  tests/test_scenario_spec.py::test_parse_episode_occluders \
  tests/test_workstation_ira.py::test_build_workstation_ira_command_accepts_occluder_specs \
  tests/test_scenario_runner.py::test_build_episode_request_carries_occluders \
  -q
```

Expected:

```text
3 passed
```

## Task 5: Inject Occluder Geometry In The Wrapper

**Files:**

- Modify: `scripts/sdg_scheduler_profiled.py`
- Modify: `tests/test_sdg_scheduler_profiled.py`

- [ ] **Step 1: Write parser test**

Add:

```python
def test_parse_wrapper_args_accepts_occluder_specs():
    module = load_profiled_scheduler_module()

    args, remaining = module.parse_wrapper_args(
        [
            "--occluder-spec",
            '{"name":"panel_001","position":[1.5,-0.35,0.9],"scale":[0.08,1.0,1.8],"color":[0.08,0.08,0.08]}',
            "-c",
            "/tmp/config.yaml",
        ]
    )

    assert args.occluder_specs == [
        '{"name":"panel_001","position":[1.5,-0.35,0.9],"scale":[0.08,1.0,1.8],"color":[0.08,0.08,0.08]}'
    ]
    assert remaining == ["-c", "/tmp/config.yaml"]
```

- [ ] **Step 2: Run and verify failure**

Run:

```bash
python -m pytest tests/test_sdg_scheduler_profiled.py::test_parse_wrapper_args_accepts_occluder_specs -q
```

Expected:

```text
FAILED ... unrecognized or missing occluder_specs
```

- [ ] **Step 3: Add CLI parser field**

In `parse_wrapper_args`, add:

```python
parser.add_argument("--occluder-spec", dest="occluder_specs", action="append", default=[])
```

- [ ] **Step 4: Add occluder parsing helper**

In `scripts/sdg_scheduler_profiled.py`, import `json` and add:

```python
def _parse_occluder_specs(values: list[str]) -> list[dict[str, object]]:
    specs = []
    for value in values:
        spec = json.loads(value)
        for key in ["name", "position", "scale", "color"]:
            if key not in spec:
                raise ValueError(f"occluder spec missing {key}")
        specs.append(spec)
    return specs
```

- [ ] **Step 5: Patch scene setup to create prims**

Add:

```python
def _patch_occluder_injection(scheduler, occluder_specs: list[dict[str, object]]) -> None:
    if not occluder_specs:
        return

    original_setup_sim = scheduler.AgentSDG._setup_sim

    async def setup_sim_with_occluders(self):
        await original_setup_sim(self)
        _create_occluder_prims(occluder_specs)

    scheduler.AgentSDG._setup_sim = setup_sim_with_occluders
```

Add:

```python
def _create_occluder_prims(occluder_specs: list[dict[str, object]]) -> None:
    import omni.usd
    from pxr import Gf, UsdGeom

    stage = omni.usd.get_context().get_stage()
    for spec in occluder_specs:
        name = str(spec["name"])
        path = f"/World/TrackingSDG/Occluders/{name}"
        cube = UsdGeom.Cube.Define(stage, path)
        position = [float(value) for value in spec["position"]]
        scale = [float(value) for value in spec["scale"]]
        cube.AddTranslateOp().Set(Gf.Vec3d(*position))
        cube.AddScaleOp().Set(Gf.Vec3f(*scale))
```

In `main`, after scheduler load:

```python
occluder_specs = _parse_occluder_specs(args.occluder_specs)
_patch_occluder_injection(scheduler, occluder_specs)
```

- [ ] **Step 6: Run parser tests**

Run:

```bash
python -m pytest tests/test_sdg_scheduler_profiled.py -q
```

Expected:

```text
all tests pass
```

## Task 6: Add Partial Occlusion QA Probe Metrics

**Files:**

- Modify: `tracking_sdg/qa.py`
- Modify: `tests/test_qa.py`

- [ ] **Step 1: Write failing QA test**

Add a synthetic episode where target bbox area drops inside `partial_occlusion` window:

```python
def test_partial_occlusion_event_passes_when_target_bbox_area_drops(tmp_path: Path):
    episode_dir = tmp_path / "partial_occ"
    annotations = episode_dir / "annotations"
    annotations.mkdir(parents=True)
    labels = episode_dir / "labels"
    rgb = episode_dir / "rgb"
    camera_params = episode_dir / "camera_params"
    labels.mkdir()
    rgb.mkdir()
    camera_params.mkdir()
    frames = []
    for frame_id in range(10):
        if 4 <= frame_id <= 6:
            bbox = [20.0, 10.0, 35.0, 60.0]
        else:
            bbox = [20.0, 10.0, 70.0, 80.0]
        frames.append(
            {
                "episode_id": "partial_occ",
                "frame_id": frame_id,
                "target_visible": True,
                "target_event_state": "visible",
                "active_intended_events": ["partial_occlusion"] if 4 <= frame_id <= 6 else [],
                "persons": [
                    {
                        "person_id": "target_000",
                        "role": "target",
                        "bbox_2d": bbox,
                        "in_view": True,
                        "is_target": True,
                    }
                ],
            }
        )
        (labels / f"{frame_id:06d}.txt").write_text("0 0.5 0.5 0.1 0.1\n", encoding="utf-8")
        (rgb / f"{frame_id:06d}.png").write_text("", encoding="utf-8")
        (camera_params / f"{frame_id:06d}.json").write_text("{}", encoding="utf-8")
    (annotations / "frame_labels.jsonl").write_text(
        "".join(json.dumps(frame) + "\n" for frame in frames),
        encoding="utf-8",
    )
    (episode_dir / "metadata.json").write_text(
        json.dumps(
            {
                "source": "workstation_ira",
                "frame_count": 10,
                "width": 100,
                "height": 100,
                "empty_frames": 0,
                "intended_events": [{"type": "partial_occlusion", "approx_frame_range": [4, 6]}],
            }
        ),
        encoding="utf-8",
    )

    report = evaluate_episode(episode_dir)

    assert report.event_success_flag is True
```

- [ ] **Step 2: Run and verify failure**

Run:

```bash
python -m pytest tests/test_qa.py::test_partial_occlusion_event_passes_when_target_bbox_area_drops -q
```

Expected failure until `partial_occlusion` is recognized and checked.

- [ ] **Step 3: Implement conservative partial check**

In `tracking_sdg/qa.py`, include `partial_occlusion` outside `LOST_EVENT_TYPES`. Add a helper that:

- collects visible target bbox areas inside the event window,
- collects visible target bbox areas outside the event window,
- computes `inside_median / outside_median`,
- fails if the ratio is greater than `0.75`.

Failure message:

```text
intended partial_occlusion has no material target bbox area drop
```

- [ ] **Step 4: Run QA tests**

Run:

```bash
python -m pytest tests/test_qa.py -q
```

Expected:

```text
all test_qa tests pass
```

## Task 7: Run Short Partial Occlusion Probe

**Files:**

- Output: `datasets/task_h_partial_occlusion_short_001`
- Modify if needed: `configs/task_h_partial_occlusion_short_001.yaml`
- Modify: `2026-05-12-memory.md`

- [ ] **Step 1: Dry-run**

Run:

```bash
python scripts/run_scenario_set.py --config configs/task_h_partial_occlusion_short_001.yaml --dry-run
```

Expected:

```text
partial_occlusion_short_001 appears with Character target
```

- [ ] **Step 2: Run short probe**

Run:

```bash
python scripts/run_scenario_set.py --config configs/task_h_partial_occlusion_short_001.yaml --run --stop-on-failure
```

Expected:

```text
episode generated
preview/overlay.mp4 written
```

- [ ] **Step 3: QA and inspect result**

Run:

```bash
python scripts/qa_episode.py --episode-dir datasets/task_h_partial_occlusion_short_001/episodes/partial_occlusion_short_001 --json
```

Expected:

```text
Either event_success_flag=true with material bbox-area drop, or a clear failure showing the writer did not express partial occlusion through 2D boxes.
```

- [ ] **Step 4: Document the probe result**

Append to `2026-05-12-memory.md`:

```text
Task H partial_occlusion_short_001:
dataset path:
preview path:
target bbox area ratio:
QA result:
decision: extend to long sequence or investigate writer visibility limitations
```

## Task 8: Full Verification

**Files:**

- All modified files.

- [ ] **Step 1: Run full tests**

Run:

```bash
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
all tests pass
```

- [ ] **Step 2: Verify scenario summaries**

Run:

```bash
cat datasets/task_h_out_of_view_long_001/dataset_summary.json
test -f datasets/task_h_partial_occlusion_short_001/dataset_summary.json && cat datasets/task_h_partial_occlusion_short_001/dataset_summary.json || true
```

Expected:

```text
out_of_view summary exists and passes
partial_occlusion summary exists if the short probe has run
```

- [ ] **Step 3: Update TaskH plan with execution results**

Append:

```text
Execution result:
- test command and result
- generated dataset paths
- QA summaries
- whether partial_occlusion should be extended to long sequence
```

### Task 3-8 Partial Occlusion Execution Result

Implemented:

```text
tracking_sdg/scenario_spec.py
tracking_sdg/scenario_runner.py
tracking_sdg/workstation_pipeline.py
tracking_sdg/workstation_ira.py
scripts/sdg_scheduler_profiled.py
tracking_sdg/qa.py
tests/test_scenario_spec.py
tests/test_scenario_runner.py
tests/test_workstation_ira.py
tests/test_sdg_scheduler_profiled.py
tests/test_qa.py
configs/task_h_partial_occlusion_short_001.yaml
configs/task_h_partial_occlusion_short_002.yaml
configs/task_h_partial_occlusion_short_003.yaml
configs/task_h_partial_occlusion_short_004.yaml
```

QA design:

```text
partial_occlusion is not a LOST_EVENT_TYPE.
The target must remain visible in the event window.
The target bbox median area inside the event window must be <= 0.75 of the outside median area.
This keeps labels tied to real writer output rather than faked event metadata.
```

Calibration results:

```text
001:
  Full-height panel caused actual partial frames near 107-109, then full lost frames 110-153.
  QA failed as intended.

002:
  Lower panel produced stronger partial evidence but still full lost frames 131-153.
  QA failed as intended.

003:
  Knee-height panel produced valid partial occlusion in [108,145].
  QA only failed due tail lost frames 150-153.

004:
  Same knee-height panel, simulation_length=150, event window [108,149].
  Re-converted existing raw output after widening event window to match observed partial frames.
  QA passed.
```

Final generated dataset:

```text
dataset: /data/cgz/tracking_sdg/datasets/task_h_partial_occlusion_short_004
episode: /data/cgz/tracking_sdg/datasets/task_h_partial_occlusion_short_004/episodes/partial_occlusion_short_004
preview: /data/cgz/tracking_sdg/datasets/task_h_partial_occlusion_short_004/episodes/partial_occlusion_short_004/preview/overlay.mp4
summary json: /data/cgz/tracking_sdg/datasets/task_h_partial_occlusion_short_004/dataset_summary.json
summary md: /data/cgz/tracking_sdg/datasets/task_h_partial_occlusion_short_004/dataset_summary.md
```

Final QA summary:

```text
qa_pass: true
frame_count: 150
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
failures: []
```

BBox-area evidence:

```text
event window: [108,149]
target_visible_count: 150 / 150
invisible_frames: []
inside bbox area min/median/max: 114.0 / 13093.5 / 20252.0
outside bbox area min/median/max: 20003.0 / 21840.0 / 24300.0
inside/outside median area ratio: 0.5995
```

Verification:

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
71 passed in 0.51s

python scripts/run_scenario_set.py --config configs/task_h_partial_occlusion_short_004.yaml --run --stop-on-failure
qa_pass: true

python scripts/run_scenario_set.py --config configs/task_h_partial_occlusion_short_004.yaml --convert-existing --stop-on-failure
qa_pass: true
```

Next decision:

```text
The short partial_occlusion mechanism is valid enough to extend.
For the next long partial sequence, prefer the knee-height deterministic panel style and avoid long tail frames that drift into full target loss unless those frames are marked as a separate lost/occlusion event.
```
