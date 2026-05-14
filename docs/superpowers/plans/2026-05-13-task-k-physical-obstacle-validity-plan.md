# Task K Physical Obstacle Validity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a physically credible static obstacle foundation so static occlusion probes cannot pass while characters walk through the occluder.

**Architecture:** Add a small obstacle geometry module for conservative 2D footprint validation and trace analysis. Extend scenario occluder metadata, apply USD collision during Isaac injection, preserve obstacle audit artifacts, and add v2 QA checks for static occlusion semantics.

**Tech Stack:** Python 3.10, pytest, Isaac Sim 4.5 Workstation wrapper, USD `UsdGeom` and `UsdPhysics`, Workstation IRA JSONL annotations.

---

## File Structure

Create:

- `tracking_sdg/obstacle_geometry.py`: pure-Python footprint, route, and trace-clearance helpers.
- `scripts/analyze_obstacle_trace.py`: CLI to validate generated `character_trace.jsonl` against metadata occluder footprints.
- `tests/test_obstacle_geometry.py`: unit tests for footprint and route validation.
- `tests/test_obstacle_trace.py`: unit tests for trace analyzer behavior.
- `configs/task_k_static_obstacle_probe_001.yaml`: short static obstacle probe config.

Modify:

- `tracking_sdg/scenario_spec.py`: extend `OccluderSpec` and reject routes that intersect blocking occluders.
- `tracking_sdg/scenario_runner.py`: preserve physical occluder fields in metadata and request payload.
- `tracking_sdg/workstation_ira.py`: pass obstacle report path to the scheduler command.
- `scripts/sdg_scheduler_profiled.py`: parse physical occluder fields, apply USD collision, write obstacle report.
- `tracking_sdg/qa.py`: add v2 static occlusion semantic checks.
- `tests/test_scenario_spec.py`: schema and route validator tests.
- `tests/test_scenario_runner.py`: metadata propagation tests.
- `tests/test_workstation_ira.py`: command-line obstacle report test.
- `tests/test_sdg_scheduler_profiled.py`: scheduler occluder parsing/report tests.
- `tests/test_qa.py`: v2 static occlusion QA tests.
- `2026-05-12-memory.md`: record Task K result after execution.

---

### Task 1: Pure Obstacle Geometry Helpers

**Files:**
- Create: `tracking_sdg/obstacle_geometry.py`
- Create: `tests/test_obstacle_geometry.py`

- [ ] **Step 1: Write failing route-footprint tests**

Create `tests/test_obstacle_geometry.py`:

```python
from tracking_sdg.obstacle_geometry import (
    ObstacleFootprint,
    RouteViolation,
    route_violations,
)


def test_route_violations_flags_segment_through_expanded_obstacle():
    obstacle = ObstacleFootprint(
        name="column_001",
        position=(1.0, 0.0, 0.8),
        scale=(0.2, 0.2, 0.8),
        margin=0.35,
    )

    violations = route_violations(
        character_name="Character",
        waypoints=((0.0, 0.0, 0.0), (2.0, 0.0, 0.0)),
        obstacles=[obstacle],
    )

    assert violations == [
        RouteViolation(
            character_name="Character",
            obstacle_name="column_001",
            segment_index=0,
        )
    ]


def test_route_violations_allows_clear_segment_next_to_obstacle():
    obstacle = ObstacleFootprint(
        name="column_001",
        position=(1.0, 0.0, 0.8),
        scale=(0.2, 0.2, 0.8),
        margin=0.35,
    )

    violations = route_violations(
        character_name="Character",
        waypoints=((0.0, 1.0, 0.0), (2.0, 1.0, 0.0)),
        obstacles=[obstacle],
    )

    assert violations == []
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```bash
python -m pytest tests/test_obstacle_geometry.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
ModuleNotFoundError: No module named 'tracking_sdg.obstacle_geometry'
```

- [ ] **Step 3: Implement minimal geometry helpers**

Create `tracking_sdg/obstacle_geometry.py`:

```python
"""Conservative 2D obstacle-footprint helpers for static occlusion probes."""

from __future__ import annotations

from dataclasses import dataclass


Waypoint3D = tuple[float, float, float]


@dataclass(frozen=True)
class ObstacleFootprint:
    name: str
    position: Waypoint3D
    scale: Waypoint3D
    margin: float = 0.35

    @property
    def min_x(self) -> float:
        return float(self.position[0]) - float(self.scale[0]) - float(self.margin)

    @property
    def max_x(self) -> float:
        return float(self.position[0]) + float(self.scale[0]) + float(self.margin)

    @property
    def min_y(self) -> float:
        return float(self.position[1]) - float(self.scale[1]) - float(self.margin)

    @property
    def max_y(self) -> float:
        return float(self.position[1]) + float(self.scale[1]) + float(self.margin)

    def contains_xy(self, x: float, y: float) -> bool:
        return self.min_x <= x <= self.max_x and self.min_y <= y <= self.max_y

    def clearance_xy(self, x: float, y: float) -> float:
        if self.contains_xy(x, y):
            return 0.0
        dx = max(self.min_x - x, 0.0, x - self.max_x)
        dy = max(self.min_y - y, 0.0, y - self.max_y)
        return (dx * dx + dy * dy) ** 0.5


@dataclass(frozen=True)
class RouteViolation:
    character_name: str
    obstacle_name: str
    segment_index: int


def route_violations(
    character_name: str,
    waypoints: tuple[Waypoint3D, ...],
    obstacles: list[ObstacleFootprint],
) -> list[RouteViolation]:
    violations: list[RouteViolation] = []
    for segment_index, (start, end) in enumerate(zip(waypoints, waypoints[1:])):
        for obstacle in obstacles:
            if _segment_intersects_aabb(start, end, obstacle):
                violations.append(
                    RouteViolation(
                        character_name=character_name,
                        obstacle_name=obstacle.name,
                        segment_index=segment_index,
                    )
                )
    return violations


def _segment_intersects_aabb(start: Waypoint3D, end: Waypoint3D, obstacle: ObstacleFootprint) -> bool:
    x0, y0 = float(start[0]), float(start[1])
    x1, y1 = float(end[0]), float(end[1])
    dx = x1 - x0
    dy = y1 - y0
    t_min = 0.0
    t_max = 1.0
    for origin, direction, lower, upper in [
        (x0, dx, obstacle.min_x, obstacle.max_x),
        (y0, dy, obstacle.min_y, obstacle.max_y),
    ]:
        if abs(direction) < 1e-12:
            if origin < lower or origin > upper:
                return False
            continue
        t1 = (lower - origin) / direction
        t2 = (upper - origin) / direction
        t_enter = min(t1, t2)
        t_exit = max(t1, t2)
        t_min = max(t_min, t_enter)
        t_max = min(t_max, t_exit)
        if t_min > t_max:
            return False
    return True
```

- [ ] **Step 4: Run tests to verify GREEN**

Run:

```bash
python -m pytest tests/test_obstacle_geometry.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
2 passed
```

- [ ] **Step 5: Commit scoped changes**

Run:

```bash
git add tracking_sdg/obstacle_geometry.py tests/test_obstacle_geometry.py
git commit -m "feat: add obstacle footprint validation"
```

---

### Task 2: Extend Scenario Occluder Schema And Reject Impossible Routes

**Files:**
- Modify: `tracking_sdg/scenario_spec.py`
- Modify: `tests/test_scenario_spec.py`

- [ ] **Step 1: Write failing schema and validation tests**

Append to `tests/test_scenario_spec.py`:

```python
def test_parse_episode_occluders_accepts_physical_fields(tmp_path: Path):
    config = tmp_path / "physical_occluder.yaml"
    config.write_text(
        """
scenario_set_id: physical_occluder_parse_test
output_root: /tmp/physical_occluder_parse_test
work_root: /tmp/physical_occluder_parse_test_work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 120
follow_camera:
  enabled: true
episodes:
  - episode_id: static_obstacle_probe_001
    scenario_type: static_obstacle_probe
    route_template: straight
    target_character_name: Character
    target_waypoints:
      - [0.0, 1.0, 0.0]
      - [3.0, 1.0, 0.0]
    occluders:
      - name: column_001
        position: [1.5, 0.0, 0.8]
        scale: [0.18, 0.18, 0.8]
        color: [0.08, 0.08, 0.08]
        semantic_role: static_occluder
        collision: true
        blocks_navigation: true
        footprint_margin: 0.35
""",
        encoding="utf-8",
    )

    scenario_set = load_scenario_set(config)
    occluder = scenario_set.episodes[0].occluders[0]

    assert occluder.semantic_role == "static_occluder"
    assert occluder.collision is True
    assert occluder.blocks_navigation is True
    assert occluder.footprint_margin == 0.35


def test_load_scenario_set_rejects_route_through_blocking_occluder(tmp_path: Path):
    config = tmp_path / "bad_static_obstacle.yaml"
    config.write_text(
        """
scenario_set_id: bad_static_obstacle
output_root: /tmp/bad_static_obstacle
work_root: /tmp/bad_static_obstacle_work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 120
follow_camera:
  enabled: true
episodes:
  - episode_id: bad_static_obstacle_001
    scenario_type: static_obstacle_probe
    route_template: straight
    target_character_name: Character
    target_waypoints:
      - [0.0, 0.0, 0.0]
      - [3.0, 0.0, 0.0]
    occluders:
      - name: column_001
        position: [1.5, 0.0, 0.8]
        scale: [0.18, 0.18, 0.8]
        blocks_navigation: true
        footprint_margin: 0.35
""",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="route segment intersects blocking occluder"):
        load_scenario_set(config)
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```bash
python -m pytest tests/test_scenario_spec.py::test_parse_episode_occluders_accepts_physical_fields tests/test_scenario_spec.py::test_load_scenario_set_rejects_route_through_blocking_occluder -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
AttributeError: 'OccluderSpec' object has no attribute 'semantic_role'
```

- [ ] **Step 3: Update `OccluderSpec` and parser**

Modify `tracking_sdg/scenario_spec.py`:

```python
from tracking_sdg.obstacle_geometry import ObstacleFootprint, route_violations
```

Change `OccluderSpec`:

```python
@dataclass(frozen=True)
class OccluderSpec:
    name: str
    position: Waypoint3D
    scale: Waypoint3D
    color: tuple[float, float, float] = (0.1, 0.1, 0.1)
    semantic_role: str = "static_occluder"
    collision: bool = True
    blocks_navigation: bool = True
    footprint_margin: float = 0.35
```

Change `_parse_occluder` return:

```python
return OccluderSpec(
    name=_required_str(payload, "name"),
    position=_parse_single_vec3(_required_list(payload, "position"), "occluder.position"),
    scale=_parse_single_vec3(_required_list(payload, "scale"), "occluder.scale"),
    color=_parse_single_vec3(color, "occluder.color"),
    semantic_role=str(payload.get("semantic_role", "static_occluder")),
    collision=bool(payload.get("collision", True)),
    blocks_navigation=bool(payload.get("blocks_navigation", True)),
    footprint_margin=float(payload.get("footprint_margin", 0.35)),
)
```

Call route validation inside `_parse_episode` after `_validate_distractors(episode)`:

```python
_validate_occluder_route_clearance(episode)
```

Add helper:

```python
def _validate_occluder_route_clearance(episode: EpisodeSpec) -> None:
    obstacles = [
        ObstacleFootprint(
            name=occluder.name,
            position=occluder.position,
            scale=occluder.scale,
            margin=occluder.footprint_margin,
        )
        for occluder in episode.occluders
        if occluder.blocks_navigation
    ]
    if not obstacles:
        return

    violations = route_violations(
        character_name=episode.target_character_name,
        waypoints=episode.target_waypoints,
        obstacles=obstacles,
    )
    for distractor in episode.distractors:
        violations.extend(
            route_violations(
                character_name=distractor.character_name,
                waypoints=distractor.waypoints,
                obstacles=obstacles,
            )
        )
    if violations:
        first = violations[0]
        raise ValueError(
            f"episode {episode.episode_id} route segment intersects blocking occluder "
            f"{first.obstacle_name} for {first.character_name} segment {first.segment_index}"
        )
```

- [ ] **Step 4: Run tests to verify GREEN**

Run:

```bash
python -m pytest tests/test_scenario_spec.py tests/test_obstacle_geometry.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
passed
```

- [ ] **Step 5: Commit scoped changes**

Run:

```bash
git add tracking_sdg/scenario_spec.py tests/test_scenario_spec.py
git commit -m "feat: validate obstacle route clearance"
```

---

### Task 3: Preserve Physical Occluder Metadata And Scheduler Report Path

**Files:**
- Modify: `tracking_sdg/scenario_runner.py`
- Modify: `tracking_sdg/workstation_ira.py`
- Modify: `tests/test_scenario_runner.py`
- Modify: `tests/test_workstation_ira.py`

- [ ] **Step 1: Write failing metadata propagation tests**

In `tests/test_scenario_runner.py`, extend the existing occluder request test to assert:

```python
assert request.occluders[0]["semantic_role"] == "static_occluder"
assert request.occluders[0]["collision"] is True
assert request.occluders[0]["blocks_navigation"] is True
assert request.occluders[0]["footprint_margin"] == 0.35
```

In `tests/test_workstation_ira.py`, add:

```python
def test_build_workstation_ira_command_writes_obstacle_report_path(tmp_path: Path):
    config_path = tmp_path / "config.yaml"

    command = build_workstation_ira_command(
        config_path,
        occluder_specs=[
            {
                "name": "column_001",
                "position": [1.5, 0.0, 0.8],
                "scale": [0.18, 0.18, 0.8],
                "color": [0.08, 0.08, 0.08],
                "semantic_role": "static_occluder",
                "collision": True,
                "blocks_navigation": True,
                "footprint_margin": 0.35,
            }
        ],
    )

    assert "--obstacle-report-path" in command
    assert command[command.index("--obstacle-report-path") + 1] == str(tmp_path / "obstacle_report.json")
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```bash
python -m pytest tests/test_scenario_runner.py::test_build_episode_request_carries_occluders tests/test_workstation_ira.py::test_build_workstation_ira_command_writes_obstacle_report_path -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
AssertionError: '--obstacle-report-path' not in command
```

- [ ] **Step 3: Update metadata propagation**

In `tracking_sdg/scenario_runner.py`, update `occluder_metadata`:

```python
def occluder_metadata(episode: EpisodeSpec) -> list[dict[str, Any]]:
    return [
        {
            "name": item.name,
            "position": list(item.position),
            "scale": list(item.scale),
            "color": list(item.color),
            "semantic_role": item.semantic_role,
            "collision": item.collision,
            "blocks_navigation": item.blocks_navigation,
            "footprint_margin": item.footprint_margin,
        }
        for item in episode.occluders
    ]
```

In `tracking_sdg/workstation_ira.py`, after adding `--occluder-spec` args, add:

```python
    if occluder_specs:
        report_path = Path(config_path).parent / "obstacle_report.json"
        command.extend(["--obstacle-report-path", str(report_path)])
```

- [ ] **Step 4: Run tests to verify GREEN**

Run:

```bash
python -m pytest tests/test_scenario_runner.py::test_build_episode_request_carries_occluders tests/test_workstation_ira.py::test_build_workstation_ira_command_accepts_occluder_specs tests/test_workstation_ira.py::test_build_workstation_ira_command_writes_obstacle_report_path -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
passed
```

- [ ] **Step 5: Commit scoped changes**

Run:

```bash
git add tracking_sdg/scenario_runner.py tracking_sdg/workstation_ira.py tests/test_scenario_runner.py tests/test_workstation_ira.py
git commit -m "feat: preserve physical occluder metadata"
```

---

### Task 4: Apply USD Collision And Write Obstacle Report

**Files:**
- Modify: `scripts/sdg_scheduler_profiled.py`
- Modify: `tests/test_sdg_scheduler_profiled.py`

- [ ] **Step 1: Write failing scheduler parsing/report tests**

Add to `tests/test_sdg_scheduler_profiled.py`:

```python
def test_parse_wrapper_args_accepts_obstacle_report_path():
    module = load_profiled_scheduler_module()

    args, remaining = module.parse_wrapper_args(
        [
            "--obstacle-report-path",
            "/tmp/episode/obstacle_report.json",
            "-c",
            "/tmp/config.yaml",
        ]
    )

    assert args.obstacle_report_path == Path("/tmp/episode/obstacle_report.json")
    assert remaining == ["-c", "/tmp/config.yaml"]


def test_normalize_occluder_spec_defaults_physical_fields():
    module = load_profiled_scheduler_module()

    spec = module._normalize_occluder_spec(
        {
            "name": "column_001",
            "position": [1.5, 0.0, 0.8],
            "scale": [0.18, 0.18, 0.8],
            "color": [0.08, 0.08, 0.08],
        }
    )

    assert spec["semantic_role"] == "static_occluder"
    assert spec["collision"] is True
    assert spec["blocks_navigation"] is True
    assert spec["footprint_margin"] == 0.35
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```bash
python -m pytest tests/test_sdg_scheduler_profiled.py::test_parse_wrapper_args_accepts_obstacle_report_path tests/test_sdg_scheduler_profiled.py::test_normalize_occluder_spec_defaults_physical_fields -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
AttributeError: module has no attribute '_normalize_occluder_spec'
```

- [ ] **Step 3: Normalize specs, parse report path, apply collision**

In `scripts/sdg_scheduler_profiled.py`, add:

```python
def _normalize_occluder_spec(spec: dict[str, object]) -> dict[str, object]:
    for key in ["name", "position", "scale", "color"]:
        if key not in spec:
            raise ValueError(f"occluder spec missing {key}")
    return {
        "name": str(spec["name"]),
        "position": [float(value) for value in spec["position"]],
        "scale": [float(value) for value in spec["scale"]],
        "color": [float(value) for value in spec["color"]],
        "semantic_role": str(spec.get("semantic_role", "static_occluder")),
        "collision": bool(spec.get("collision", True)),
        "blocks_navigation": bool(spec.get("blocks_navigation", True)),
        "footprint_margin": float(spec.get("footprint_margin", 0.35)),
    }
```

Change `_parse_occluder_specs` to append `_normalize_occluder_spec(spec)`.

Add parser arg:

```python
parser.add_argument("--obstacle-report-path", type=Path, default=None)
```

Change `_patch_occluder_injection` signature:

```python
def _patch_occluder_injection(
    scheduler,
    occluder_specs: list[dict[str, object]],
    obstacle_report_path: Path | None = None,
) -> None:
```

Pass the report path into `_create_occluder_prims`.

In `_create_occluder_prims`, import `UsdPhysics`:

```python
from pxr import Gf, UsdGeom, UsdPhysics
```

After cube creation:

```python
collision_applied = False
if bool(spec.get("collision", True)):
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    collision_applied = True
```

Build report entries and write:

```python
if obstacle_report_path is not None:
    obstacle_report_path.parent.mkdir(parents=True, exist_ok=True)
    obstacle_report_path.write_text(json.dumps({"occluders": report_entries}, indent=2), encoding="utf-8")
```

Call patcher in `main()`:

```python
_patch_occluder_injection(scheduler, occluder_specs, args.obstacle_report_path)
```

- [ ] **Step 4: Run tests to verify GREEN**

Run:

```bash
python -m pytest tests/test_sdg_scheduler_profiled.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
passed
```

- [ ] **Step 5: Commit scoped changes**

Run:

```bash
git add scripts/sdg_scheduler_profiled.py tests/test_sdg_scheduler_profiled.py
git commit -m "feat: apply static occluder collision"
```

---

### Task 5: Static Occlusion V2 QA Checks

**Files:**
- Modify: `tracking_sdg/qa.py`
- Modify: `tests/test_qa.py`

- [ ] **Step 1: Write failing v2 static occlusion QA tests**

Append to `tests/test_qa.py`:

```python
def test_v2_qa_fails_static_occlusion_without_static_occluder_metadata(tmp_path: Path):
    frames = _v2_static_occlusion_frames()
    metadata = _v2_static_occlusion_metadata(len(frames))
    metadata["occluders"] = []
    episode_dir = _write_episode(tmp_path, frames, metadata=metadata)
    _write_ira_files(
        episode_dir,
        len(frames),
        label_lines=[
            "0 0.500000 0.500000 0.200000 0.400000",
            "",
            "0 0.500000 0.500000 0.200000 0.400000",
        ],
    )

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "v2 static_occlusion requires a static_occluder metadata entry" in report.failures


def test_v2_qa_fails_static_occlusion_invisible_frame_marked_out_of_view(tmp_path: Path):
    frames = _v2_static_occlusion_frames()
    frames[1]["target_event_state"] = "out_of_view"
    episode_dir = _write_episode(tmp_path, frames, metadata=_v2_static_occlusion_metadata(len(frames)))
    _write_ira_files(
        episode_dir,
        len(frames),
        label_lines=[
            "0 0.500000 0.500000 0.200000 0.400000",
            "",
            "0 0.500000 0.500000 0.200000 0.400000",
        ],
    )

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "v2 frame 1 active static_occlusion invisible target must use target_event_state fully_occluded" in report.failures


def _v2_static_occlusion_metadata(frame_count: int) -> dict:
    return {
        "episode_id": "ep_fixture",
        "source": "workstation_ira",
        "annotation_schema_version": "tracking_sdg.v2",
        "frame_count": frame_count,
        "empty_frames": 1,
        "width": 100,
        "height": 100,
        "occluders": [
            {
                "name": "column_001",
                "semantic_role": "static_occluder",
                "collision": True,
                "blocks_navigation": True,
                "footprint_margin": 0.35,
            }
        ],
        "intended_events": [{"type": "static_occlusion", "approx_frame_range": [1, 1]}],
    }


def _v2_static_occlusion_frames() -> list[dict]:
    return [
        {
            "episode_id": "ep_fixture",
            "frame_id": 0,
            "timestamp": 0.0,
            "event_type": "ira_workstation",
            "target_visible": True,
            "target_event_state": "visible",
            "target_bbox_policy": "required",
            "active_intended_events": [],
            "event_evidence": {
                "active_events": [],
                "target_bbox_area": 1000.0,
                "visible_non_target_overlap": False,
                "max_non_target_overlap_ratio": 0.0,
                "dynamic_occluder_ids": [],
            },
            "persons": [_person("target_000", "target", [10.0, 10.0, 30.0, 60.0], is_target=True, in_view=True)],
        },
        {
            "episode_id": "ep_fixture",
            "frame_id": 1,
            "timestamp": 1.0 / 30.0,
            "event_type": "ira_workstation",
            "target_visible": False,
            "target_event_state": "fully_occluded",
            "target_bbox_policy": "absent_expected",
            "active_intended_events": ["static_occlusion"],
            "event_evidence": {
                "active_events": ["static_occlusion"],
                "target_bbox_area": None,
                "visible_non_target_overlap": False,
                "max_non_target_overlap_ratio": 0.0,
                "dynamic_occluder_ids": [],
            },
            "persons": [],
        },
        {
            "episode_id": "ep_fixture",
            "frame_id": 2,
            "timestamp": 2.0 / 30.0,
            "event_type": "ira_workstation",
            "target_visible": True,
            "target_event_state": "reappearing",
            "target_bbox_policy": "required",
            "active_intended_events": [],
            "event_evidence": {
                "active_events": [],
                "target_bbox_area": 1000.0,
                "visible_non_target_overlap": False,
                "max_non_target_overlap_ratio": 0.0,
                "dynamic_occluder_ids": [],
            },
            "persons": [_person("target_000", "target", [10.0, 10.0, 30.0, 60.0], is_target=True, in_view=True)],
        },
    ]
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```bash
python -m pytest tests/test_qa.py::test_v2_qa_fails_static_occlusion_without_static_occluder_metadata tests/test_qa.py::test_v2_qa_fails_static_occlusion_invisible_frame_marked_out_of_view -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
AssertionError: assert not report.event_success_flag
```

- [ ] **Step 3: Implement static occlusion QA**

In `tracking_sdg/qa.py`, add helper:

```python
def _metadata_has_static_occluder(metadata: dict[str, Any]) -> bool:
    occluders = metadata.get("occluders") or []
    if not isinstance(occluders, list):
        return False
    return any(
        isinstance(item, dict) and item.get("semantic_role") == "static_occluder"
        for item in occluders
    )
```

Inside `_check_intended_lost_events`, after the invisible-window check:

```python
        if _is_v2_episode(metadata) and event_type == "static_occlusion":
            if not _metadata_has_static_occluder(metadata):
                failures.append("v2 static_occlusion requires a static_occluder metadata entry")
                success = False
            for frame in window:
                if bool(frame.get("target_visible")):
                    continue
                frame_id = _frame_id(frame, 0)
                if frame.get("target_event_state") != "fully_occluded":
                    failures.append(
                        f"v2 frame {frame_id} active static_occlusion invisible target must use "
                        "target_event_state fully_occluded"
                    )
                    success = False
                if frame.get("target_bbox_policy") != "absent_expected":
                    failures.append(
                        f"v2 frame {frame_id} active static_occlusion invisible target must use "
                        "target_bbox_policy absent_expected"
                    )
                    success = False
```

- [ ] **Step 4: Run tests to verify GREEN**

Run:

```bash
python -m pytest tests/test_qa.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
passed
```

- [ ] **Step 5: Commit scoped changes**

Run:

```bash
git add tracking_sdg/qa.py tests/test_qa.py
git commit -m "feat: enforce v2 static occlusion metadata"
```

---

### Task 6: Character Trace Analyzer

**Files:**
- Create: `scripts/analyze_obstacle_trace.py`
- Create: `tests/test_obstacle_trace.py`

- [ ] **Step 1: Write failing trace analyzer tests**

Create `tests/test_obstacle_trace.py`:

```python
import json
from pathlib import Path

from scripts.analyze_obstacle_trace import analyze_obstacle_trace


def test_analyze_obstacle_trace_flags_character_inside_footprint(tmp_path: Path):
    trace_path = tmp_path / "character_trace.jsonl"
    metadata_path = tmp_path / "metadata.json"
    trace_path.write_text(
        json.dumps(
            {
                "frame": 10,
                "characters": [
                    {"name": "Character", "root_position": [1.0, 0.0, 0.0]},
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(
            {
                "occluders": [
                    {
                        "name": "column_001",
                        "position": [1.0, 0.0, 0.8],
                        "scale": [0.2, 0.2, 0.8],
                        "blocks_navigation": True,
                        "footprint_margin": 0.35,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    report = analyze_obstacle_trace(trace_path, metadata_path)

    assert report["pass"] is False
    assert report["violations"] == [
        {
            "frame": 10,
            "character_name": "Character",
            "obstacle_name": "column_001",
            "root_position": [1.0, 0.0, 0.0],
        }
    ]


def test_analyze_obstacle_trace_passes_clear_route(tmp_path: Path):
    trace_path = tmp_path / "character_trace.jsonl"
    metadata_path = tmp_path / "metadata.json"
    trace_path.write_text(
        json.dumps(
            {
                "frame": 10,
                "characters": [
                    {"name": "Character", "root_position": [1.0, 1.0, 0.0]},
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(
            {
                "occluders": [
                    {
                        "name": "column_001",
                        "position": [1.0, 0.0, 0.8],
                        "scale": [0.2, 0.2, 0.8],
                        "blocks_navigation": True,
                        "footprint_margin": 0.35,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    report = analyze_obstacle_trace(trace_path, metadata_path)

    assert report["pass"] is True
    assert report["violations"] == []
    assert report["min_clearance_by_character"]["Character"] > 0.0
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```bash
python -m pytest tests/test_obstacle_trace.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
ModuleNotFoundError: No module named 'scripts.analyze_obstacle_trace'
```

- [ ] **Step 3: Implement trace analyzer**

Create `scripts/analyze_obstacle_trace.py`:

```python
#!/usr/bin/env python3
"""Analyze whether generated characters entered static obstacle footprints."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tracking_sdg.obstacle_geometry import ObstacleFootprint


def analyze_obstacle_trace(trace_path: Path, metadata_path: Path) -> dict[str, Any]:
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    obstacles = [
        ObstacleFootprint(
            name=str(item["name"]),
            position=tuple(float(value) for value in item["position"]),
            scale=tuple(float(value) for value in item["scale"]),
            margin=float(item.get("footprint_margin", 0.35)),
        )
        for item in metadata.get("occluders", [])
        if isinstance(item, dict) and bool(item.get("blocks_navigation", True))
    ]
    violations: list[dict[str, Any]] = []
    min_clearance_by_character: dict[str, float] = {}
    for line in trace_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        frame = int(payload["frame"])
        for character in payload.get("characters", []):
            name = str(character.get("name", "unknown"))
            position = [float(value) for value in character["root_position"]]
            for obstacle in obstacles:
                clearance = obstacle.clearance_xy(position[0], position[1])
                min_clearance_by_character[name] = min(
                    min_clearance_by_character.get(name, clearance),
                    clearance,
                )
                if obstacle.contains_xy(position[0], position[1]):
                    violations.append(
                        {
                            "frame": frame,
                            "character_name": name,
                            "obstacle_name": obstacle.name,
                            "root_position": position,
                        }
                    )
    return {
        "pass": not violations,
        "violations": violations,
        "min_clearance_by_character": min_clearance_by_character,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = analyze_obstacle_trace(args.trace, args.metadata)
    payload = json.dumps(report, indent=2)
    if args.output is not None:
        args.output.write_text(payload + "\n", encoding="utf-8")
    else:
        print(payload)
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run tests to verify GREEN**

Run:

```bash
python -m pytest tests/test_obstacle_trace.py tests/test_obstacle_geometry.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
passed
```

- [ ] **Step 5: Commit scoped changes**

Run:

```bash
git add scripts/analyze_obstacle_trace.py tests/test_obstacle_trace.py
git commit -m "feat: analyze obstacle trace penetration"
```

---

### Task 7: Static Obstacle Probe Config And Dry Run

**Files:**
- Create: `configs/task_k_static_obstacle_probe_001.yaml`
- Modify: `tests/test_scenario_spec.py`

- [ ] **Step 1: Write failing config test**

Append to `tests/test_scenario_spec.py`:

```python
def test_load_task_k_static_obstacle_probe_config():
    scenario_set = load_scenario_set(Path("configs/task_k_static_obstacle_probe_001.yaml"))

    assert scenario_set.scenario_set_id == "task_k_static_obstacle_probe_001"
    assert len(scenario_set.episodes) == 1
    episode = scenario_set.episodes[0]
    assert episode.scenario_type == "static_obstacle_probe"
    assert episode.intended_events[0].type == "static_occlusion"
    assert episode.occluders[0].semantic_role == "static_occluder"
    assert episode.occluders[0].collision is True
    assert episode.occluders[0].blocks_navigation is True
```

- [ ] **Step 2: Run test to verify RED**

Run:

```bash
python -m pytest tests/test_scenario_spec.py::test_load_task_k_static_obstacle_probe_config -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
FileNotFoundError
```

- [ ] **Step 3: Add short probe config**

Create `configs/task_k_static_obstacle_probe_001.yaml`:

```yaml
scenario_set_id: task_k_static_obstacle_probe_001
output_root: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_001
work_root: /data/cgz/tracking_sdg/tmp/task_k_static_obstacle_probe_001

render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 220
  seed: 123456

follow_camera:
  enabled: true
  mode: target-joint
  target_joint: Pelvis
  follow_distance: 1.6
  camera_height: 0.45
  look_at_height: 1.2
  follow_frame_lag: 0
  follow_lag_ramp_frames: 0
  stationary_lock_frames: 45
  stationary_movement_epsilon: 0.01
  max_forward_turn_degrees_per_frame: 1.5

episodes:
  - episode_id: static_obstacle_probe_001
    scenario_type: static_obstacle_probe
    route_template: straight_static_obstacle
    target_character_name: Character
    target_waypoints:
      - [0.0, 0.65, 0.0]
      - [3.6, 0.65, 0.0]
    occluders:
      - name: column_001
        position: [1.8, 0.0, 0.8]
        scale: [0.20, 0.20, 0.8]
        color: [0.08, 0.08, 0.08]
        semantic_role: static_occluder
        collision: true
        blocks_navigation: true
        footprint_margin: 0.35
    intended_events:
      - type: static_occlusion
        approx_frame_range: [90, 150]
```

The target path is offset in Y so it does not intersect the expanded obstacle footprint. The column is still close enough to test whether a static object can occlude the low follow camera line of sight.

- [ ] **Step 4: Run config test and dry run**

Run:

```bash
python -m pytest tests/test_scenario_spec.py::test_load_task_k_static_obstacle_probe_config -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
python scripts/run_scenario_set.py --config configs/task_k_static_obstacle_probe_001.yaml --dry-run
```

Expected:

```text
test passes
dry-run prints one episode request
```

- [ ] **Step 5: Commit scoped changes**

Run:

```bash
git add configs/task_k_static_obstacle_probe_001.yaml tests/test_scenario_spec.py
git commit -m "feat: add static obstacle probe config"
```

---

### Task 8: Run Probe, Analyze Trace, Calibrate Window

**Files:**
- Existing config: `configs/task_k_static_obstacle_probe_001.yaml`
- Generated dataset: `datasets/task_k_static_obstacle_probe_001`
- Generated work dir: `tmp/task_k_static_obstacle_probe_001/static_obstacle_probe_001`
- Modify docs after run: `2026-05-12-memory.md`

- [ ] **Step 1: Run full unit tests before Isaac**

Run:

```bash
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
all tests pass
```

- [ ] **Step 2: Run the short Isaac probe**

Before launch, check no existing Isaac run is active:

```bash
ps -eo pid,etime,cmd | grep -E "scripts/run_workstation_ira_episode.py|scripts/sdg_scheduler_profiled.py|isaacsim/kit/python/bin/python3" | grep -v grep || true
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader
```

Run:

```bash
python scripts/run_scenario_set.py --config configs/task_k_static_obstacle_probe_001.yaml --run --stop-on-failure
```

Expected:

```text
episode generated
obstacle_report.json exists
preview/overlay.mp4 exists
```

- [ ] **Step 3: Run trace analyzer**

Run:

```bash
python scripts/analyze_obstacle_trace.py \
  --trace tmp/task_k_static_obstacle_probe_001/static_obstacle_probe_001/character_trace.jsonl \
  --metadata datasets/task_k_static_obstacle_probe_001/episodes/static_obstacle_probe_001/metadata.json \
  --output datasets/task_k_static_obstacle_probe_001/episodes/static_obstacle_probe_001/obstacle_trace_report.json
```

Expected:

```text
exit code 0
"pass": true
"violations": []
```

- [ ] **Step 4: Inspect target visibility and calibrate event window only if needed**

Run:

```bash
python - <<'PY'
import json
from pathlib import Path
ep = Path("datasets/task_k_static_obstacle_probe_001/episodes/static_obstacle_probe_001")
frames = [json.loads(line) for line in (ep / "annotations/frame_labels.jsonl").read_text().splitlines()]
lost = [frame["frame_id"] for frame in frames if not frame.get("target_visible")]
print("lost_count", len(lost))
if lost:
    ranges = []
    start = prev = lost[0]
    for frame_id in lost[1:]:
        if frame_id == prev + 1:
            prev = frame_id
        else:
            ranges.append((start, prev))
            start = prev = frame_id
    ranges.append((start, prev))
    print("lost_ranges", ranges)
PY
```

Expected:

```text
If lost_count is zero, mark the probe as a physical obstacle pass but not a static occlusion pass.
If lost_count is positive, use measured ranges to calibrate approx_frame_range and reconvert existing output.
```

- [ ] **Step 5: Reconvert existing output after measured calibration**

Only run this if Step 4 found a real lost range and the config was updated:

```bash
python scripts/run_scenario_set.py --config configs/task_k_static_obstacle_probe_001.yaml --convert-existing --stop-on-failure
```

Expected:

```text
qa_pass: true
```

- [ ] **Step 6: Record result**

Update `2026-05-12-memory.md` with:

```text
Task K status
config path
dataset path
preview path
obstacle_report path
obstacle_trace_report path
trace pass/fail
QA pass/fail
observed lost ranges
manual video review notes
```

- [ ] **Step 7: Commit scoped changes**

Run:

```bash
git add configs/task_k_static_obstacle_probe_001.yaml 2026-05-12-memory.md
git commit -m "docs: record task k static obstacle probe"
```

---

## Final Verification

Run:

```bash
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
python scripts/qa_episode.py --episode-dir datasets/task_k_static_obstacle_probe_001/episodes/static_obstacle_probe_001 --json
python scripts/analyze_obstacle_trace.py \
  --trace tmp/task_k_static_obstacle_probe_001/static_obstacle_probe_001/character_trace.jsonl \
  --metadata datasets/task_k_static_obstacle_probe_001/episodes/static_obstacle_probe_001/metadata.json
```

Task K can be considered probe-complete only if:

```text
all tests pass
episode QA passes
trace analyzer passes
obstacle_report.json says collision_applied=true
manual review confirms no person-through-obstacle motion
```

If obstacle trace passes but no target bbox disappears, keep the result as "physical obstacle validity pass, static occlusion not yet achieved" and create a follow-up placement tuning task.

---

## Execution Result

Status:

```text
Tasks 1-7 implemented.
Task 8 probe executed.
Physical obstacle validity passed.
Static occlusion event not yet achieved.
```

Implemented files:

```text
tracking_sdg/obstacle_geometry.py
tracking_sdg/scenario_spec.py
tracking_sdg/scenario_runner.py
tracking_sdg/workstation_ira.py
scripts/sdg_scheduler_profiled.py
scripts/analyze_obstacle_trace.py
tests/test_obstacle_geometry.py
tests/test_obstacle_trace.py
tests/test_scenario_spec.py
tests/test_scenario_runner.py
tests/test_workstation_ira.py
tests/test_sdg_scheduler_profiled.py
tests/test_qa.py
configs/task_k_static_obstacle_probe_001.yaml
```

Planned-default correction made during execution:

```text
Legacy occluders without physical fields default to:
  semantic_role=visual_occluder
  collision=false
  blocks_navigation=false
  footprint_margin=0.0

Explicit semantic_role=static_occluder defaults to:
  collision=true
  blocks_navigation=true
  footprint_margin=0.35
```

Reason: older Task H visual panel configs would fail route validation if all occluders defaulted to blocking navigation. Task K physical obstacles must opt in explicitly.

Additional correction:

```text
scripts/analyze_obstacle_trace.py now checks joint_position first and falls back to root_position.
```

Reason: Agent SDG root transforms can stay near spawn while the animated character actually moves through runtime joints.

Probe 001 artifacts:

```text
config: /data/cgz/tracking_sdg/configs/task_k_static_obstacle_probe_001.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_001
episode: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_001/episodes/static_obstacle_probe_001
preview: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_001/episodes/static_obstacle_probe_001/preview/overlay.mp4
obstacle_report: /data/cgz/tracking_sdg/tmp/task_k_static_obstacle_probe_001/static_obstacle_probe_001/obstacle_report.json
trace_report: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_001/episodes/static_obstacle_probe_001/obstacle_trace_report.json
```

Probe 001 result:

```text
collision_requested: true
collision_applied: true
blocks_navigation: true
trace pass: true
trace violations: []
min_clearance_by_character.Character: 0.08255057516925737
frame_count: 220
target_visible_ratio: 1.0
target_lost_frame_count: 0
qa_pass: false
failure: intended lost event static_occlusion has no target-invisible frame in [90, 150]
```

Final verification:

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
101 passed in 0.65s
```

Next recommended slice:

```text
Task K2: tune static obstacle placement using the existing physical validator and joint-based trace analyzer.
```

Do not expand to long static_occlusion episodes until a short placement produces actual target bbox disappearance and later reappearance.

---

## Task K2 Execution Result

Status:

```text
Probe 002 generated.
Static obstacle target disappearance achieved.
Event window calibrated from observed frame evidence.
Physical trace validation passed.
Episode QA passed.
```

Probe 002 artifacts:

```text
config: /data/cgz/tracking_sdg/configs/task_k_static_obstacle_probe_002.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_002
episode: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_002/episodes/static_obstacle_probe_002
preview: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_002/episodes/static_obstacle_probe_002/preview/overlay.mp4
obstacle_report: /data/cgz/tracking_sdg/tmp/task_k_static_obstacle_probe_002/static_obstacle_probe_002/obstacle_report.json
trace_report: /data/cgz/tracking_sdg/datasets/task_k_static_obstacle_probe_002/episodes/static_obstacle_probe_002/obstacle_trace_report.json
```

Probe 002 geometry:

```text
target route: [0.0, 0.85, 0.0] -> [4.0, 0.85, 0.0]
occluder position: [2.1, 0.15, 0.85]
occluder scale: [0.35, 0.35, 1.2]
footprint_margin: 0.25
footprint: x=[1.5, 2.7], y=[-0.45, 0.75]
```

Physical validation:

```text
collision_requested: true
collision_applied: true
blocks_navigation: true
trace pass: true
trace violations: []
min_clearance_by_character.Character: 0.08018070459365845
```

Event evidence:

```text
frame_count: 240
target_visible_ratio: 0.8458333333333333
empty_frame_ratio: 0.15416666666666667
bbox_valid_ratio: 1.0
observed lost ranges: [(68, 104)]
target_lost_frame_count: 37
target_reappeared_after_loss: true
calibrated static_occlusion approx_frame_range: [68, 104]
```

Frame-label evidence after `--convert-existing`:

```text
frame 68: target_visible=false, target_event_state=fully_occluded, target_bbox_policy=absent_expected, active_intended_events=["static_occlusion"], persons=0
frame 80: target_visible=false, target_event_state=fully_occluded, target_bbox_policy=absent_expected, active_intended_events=["static_occlusion"], persons=0
frame 104: target_visible=false, target_event_state=fully_occluded, target_bbox_policy=absent_expected, active_intended_events=["static_occlusion"], persons=0
frame 105: target_visible=true, target_event_state=reappearing, target_bbox_policy=required, persons=1
```

Verification:

```text
python scripts/run_scenario_set.py --config configs/task_k_static_obstacle_probe_002.yaml --convert-existing --stop-on-failure
qa_pass: true

python scripts/qa_episode.py --episode-dir datasets/task_k_static_obstacle_probe_002/episodes/static_obstacle_probe_002 --json
event_success_flag=true
target_lost_frame_count=37
intended_lost_event_success=true

python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
102 passed in 0.70s
```

Next recommended slice:

```text
User visual review of probe_002, then expand to a longer static_occlusion sequence only if the video confirms no person-through-obstacle artifact and the disappearance/reappearance feels physically plausible.
```
