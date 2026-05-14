# Task N Baseline Registry, Replay Export, And README Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a curated accepted-baseline registry, a replay/QA summary exporter, and a Chinese README split into formal startup and replay-analysis/recording workflows.

**Architecture:** Keep the registry as a YAML source of truth and add a small Python module that validates entries, resolves paths relative to the project root, runs existing episode QA, and exports a summary. Do not weaken QA; older accepted episodes that predate current metadata fields must be refreshed with `--convert-existing` before being registered as accepted.

**Tech Stack:** Python 3.10, PyYAML 6.0.3, existing `tracking_sdg.qa.evaluate_episode`, pytest, Isaac Sim Workstation episode outputs.

---

## Files

Create:

- `configs_l2c/accepted_baselines.yaml`: curated accepted baseline registry.
- `tracking_sdg/baseline_registry.py`: registry loading, validation, QA summarization, JSON writing.
- `scripts/export_baseline_summary.py`: CLI wrapper around the registry module.
- `tests/test_baseline_registry.py`: focused tests for registry validation and export behavior.
- `reports/accepted_baselines_summary.json`: generated summary output.
- `docs/superpowers/plans/2026-05-14-task-n-baseline-registry-replay-export-plan.md`: this plan.

Modify:

- `README.md`: rewrite in Chinese with two main sections.
- `2026-05-12-memory.md`: record Task N result after implementation.

Read-only inputs:

- `docs/superpowers/specs/2026-05-14-task-n-baseline-registry-replay-export-design.md`
- Existing accepted episode directories under `datasets/`.
- Existing configs under `configs/` and `configs_l2c/`.

Important repository state:

- The repository has been `git init`'d but has no initial commit; `git status --short` currently reports the whole project as untracked. Do not rely on commit boundaries during this task unless the user explicitly requests a commit.

## Accepted Baselines To Register

Register these entries after the metadata refresh step passes QA:

```text
task_h_out_of_view_quality_001:
  scenario_type: out_of_view_quality
  episode_dir: datasets/task_h_out_of_view_quality_001/episodes/out_of_view_quality_001
  preview_path: datasets/task_h_out_of_view_quality_001/episodes/out_of_view_quality_001/preview/overlay.mp4
  config_path: configs/task_h_out_of_view_quality_001.yaml
  events: out_of_view [262,341]

task_k_static_obstacle_long_003:
  scenario_type: static_obstacle_long
  episode_dir: datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003
  preview_path: datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003/preview/overlay.mp4
  config_path: configs/task_k_static_obstacle_long_003.yaml
  events: static_occlusion [109,168]

task_l1_dynamic_cross_002:
  scenario_type: dynamic_cross_occlusion
  episode_dir: datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002
  preview_path: datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002/preview/overlay.mp4
  config_path: configs/task_l1_dynamic_cross_002.yaml
  events: person_partial_occlusion [150,163]

task_l2_parallel_occlusion_005:
  scenario_type: parallel_dynamic_occlusion
  episode_dir: datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005
  preview_path: datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005/preview/overlay.mp4
  config_path: configs/task_l2_parallel_occlusion_005.yaml
  events: person_partial_occlusion [185,191]

task_l2_identity_interference_003:
  scenario_type: identity_interference
  episode_dir: datasets/task_l2_identity_interference_003/episodes/identity_interference_003
  preview_path: datasets/task_l2_identity_interference_003/episodes/identity_interference_003/preview/overlay.mp4
  config_path: configs_l2c/task_l2_identity_interference_003.yaml
  events: identity_interference [137,220]

task_m_relock_risk_003:
  scenario_type: relock_risk
  episode_dir: datasets/task_m_relock_risk_003/episodes/relock_risk_003
  preview_path: datasets/task_m_relock_risk_003/episodes/relock_risk_003/preview/overlay.mp4
  config_path: configs_l2c/task_m_relock_risk_003.yaml
  events: identity_interference [40,160], out_of_view [207,295]
  first_reappearing_frame: 296
```

## Task 1: Refresh Legacy Accepted Episode Metadata

**Files:**

- Read: `configs/task_k_static_obstacle_long_003.yaml`
- Read: `configs/task_l1_dynamic_cross_002.yaml`
- Read: `configs/task_l2_parallel_occlusion_005.yaml`
- Modify generated metadata under accepted episode directories.

Rationale:

```text
Task K long_003, Task L1 dynamic_cross_002, and Task L2-B parallel_occlusion_005 were accepted before identity_role and identity evidence became mandatory v2 fields. Current QA correctly fails them until metadata is regenerated with the current converter.
```

- [ ] **Step 1: Convert existing K/L1/L2-B episodes with current metadata code**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py --config configs/task_k_static_obstacle_long_003.yaml --convert-existing --stop-on-failure
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py --config configs/task_l1_dynamic_cross_002.yaml --convert-existing --stop-on-failure
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py --config configs/task_l2_parallel_occlusion_005.yaml --convert-existing --stop-on-failure
```

Expected:

```text
Each command exits 0.
Each command reports qa_pass: true for its single episode.
```

- [ ] **Step 2: Verify all six accepted episodes with independent QA**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
for ep in \
  datasets/task_h_out_of_view_quality_001/episodes/out_of_view_quality_001 \
  datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003 \
  datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002 \
  datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005 \
  datasets/task_l2_identity_interference_003/episodes/identity_interference_003 \
  datasets/task_m_relock_risk_003/episodes/relock_risk_003
do
  PYTHONPATH=/data/cgz/tracking_sdg python scripts/qa_episode.py --episode-dir "$ep" --json
done
```

Expected:

```text
Every report has:
  event_success_flag: true
  failures: []
```

If any accepted baseline still fails QA, stop and fix that metadata/config issue before writing the registry. Do not register QA-failing accepted entries.

## Task 2: Add Registry Module Tests

**Files:**

- Create: `tests/test_baseline_registry.py`

- [ ] **Step 1: Create failing tests for schema validation and summary export**

Create `tests/test_baseline_registry.py`:

```python
import json
from pathlib import Path

import pytest
import yaml

from tracking_sdg.baseline_registry import (
    BaselineRegistryError,
    load_registry,
    summarize_registry,
    write_summary_json,
)


def _write_episode(root: Path, episode_id: str = "ep_fixture") -> Path:
    episode_dir = root / "episodes" / episode_id
    annotations_dir = episode_dir / "annotations"
    preview_dir = episode_dir / "preview"
    annotations_dir.mkdir(parents=True)
    preview_dir.mkdir(parents=True)
    frames = []
    for frame_id in range(3):
        frames.append(
            {
                "episode_id": episode_id,
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "unit_baseline",
                "target_visible": True,
                "persons": [
                    {
                        "person_id": "target_000",
                        "role": "target",
                        "bbox_2d": [10.0, 10.0, 30.0, 60.0],
                        "in_view": True,
                        "is_target": True,
                    }
                ],
            }
        )
    (episode_dir / "metadata.json").write_text(
        json.dumps({"episode_id": episode_id, "frame_count": len(frames), "width": 100, "height": 100}),
        encoding="utf-8",
    )
    (annotations_dir / "frame_labels.jsonl").write_text(
        "".join(json.dumps(frame) + "\n" for frame in frames),
        encoding="utf-8",
    )
    (preview_dir / "overlay.mp4").write_bytes(b"fake-mp4")
    return episode_dir


def _write_registry(path: Path, episode_dir: Path) -> None:
    data = {
        "baselines": [
            {
                "id": "unit_baseline_001",
                "task": "unit",
                "status": "accepted",
                "manual_review": "accepted",
                "scenario_type": "unit_test",
                "episode_dir": str(episode_dir.relative_to(path.parent)),
                "preview_path": str((episode_dir / "preview" / "overlay.mp4").relative_to(path.parent)),
                "events": [{"type": "visible", "frame_range": [0, 2]}],
                "expected_qa": {"event_success_flag": True, "frame_count": 3},
            }
        ]
    }
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def test_load_registry_rejects_missing_required_field(tmp_path: Path):
    registry_path = tmp_path / "accepted_baselines.yaml"
    registry_path.write_text(
        yaml.safe_dump({"baselines": [{"id": "missing_episode_dir"}]}, sort_keys=False),
        encoding="utf-8",
    )

    with pytest.raises(BaselineRegistryError, match="missing required fields"):
        load_registry(registry_path, project_root=tmp_path)


def test_summarize_registry_checks_paths_and_qa(tmp_path: Path):
    episode_dir = _write_episode(tmp_path)
    registry_path = tmp_path / "accepted_baselines.yaml"
    _write_registry(registry_path, episode_dir)

    summaries = summarize_registry(registry_path, project_root=tmp_path)

    assert len(summaries) == 1
    summary = summaries[0]
    assert summary["id"] == "unit_baseline_001"
    assert summary["qa"]["event_success_flag"] is True
    assert summary["qa"]["frame_count"] == 3
    assert summary["paths"]["episode_exists"] is True
    assert summary["paths"]["preview_exists"] is True


def test_summarize_registry_fails_when_preview_missing(tmp_path: Path):
    episode_dir = _write_episode(tmp_path)
    (episode_dir / "preview" / "overlay.mp4").unlink()
    registry_path = tmp_path / "accepted_baselines.yaml"
    _write_registry(registry_path, episode_dir)

    with pytest.raises(BaselineRegistryError, match="preview_path does not exist"):
        summarize_registry(registry_path, project_root=tmp_path)


def test_write_summary_json(tmp_path: Path):
    episode_dir = _write_episode(tmp_path)
    registry_path = tmp_path / "accepted_baselines.yaml"
    output_path = tmp_path / "reports" / "summary.json"
    _write_registry(registry_path, episode_dir)

    summaries = summarize_registry(registry_path, project_root=tmp_path)
    write_summary_json(output_path, summaries)

    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["baseline_count"] == 1
    assert payload["baselines"][0]["id"] == "unit_baseline_001"
```

- [ ] **Step 2: Run the new tests and verify they fail**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests/test_baseline_registry.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
ModuleNotFoundError: No module named 'tracking_sdg.baseline_registry'
```

## Task 3: Implement Registry Module

**Files:**

- Create: `tracking_sdg/baseline_registry.py`

- [ ] **Step 1: Add registry loader, validator, summarizer, and JSON writer**

Create `tracking_sdg/baseline_registry.py`:

```python
"""Accepted baseline registry utilities."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from tracking_sdg.qa import evaluate_episode


REQUIRED_FIELDS = {
    "id",
    "status",
    "manual_review",
    "scenario_type",
    "episode_dir",
    "preview_path",
    "events",
}


class BaselineRegistryError(ValueError):
    """Raised when the accepted baseline registry is invalid."""


def _resolve_path(project_root: Path, value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return project_root / path


def _validate_frame_range(entry_id: str, event: dict[str, Any]) -> None:
    frame_range = event.get("frame_range")
    if not isinstance(frame_range, list) or len(frame_range) != 2:
        raise BaselineRegistryError(f"{entry_id} event {event.get('type')} has invalid frame_range")
    start, end = frame_range
    if not isinstance(start, int) or not isinstance(end, int) or start > end:
        raise BaselineRegistryError(f"{entry_id} event {event.get('type')} has invalid frame_range {frame_range}")


def load_registry(registry_path: Path | str, *, project_root: Path | str | None = None) -> list[dict[str, Any]]:
    path = Path(registry_path)
    root = Path(project_root) if project_root is not None else path.resolve().parents[1]
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise BaselineRegistryError("registry root must be a mapping")
    baselines = payload.get("baselines")
    if not isinstance(baselines, list):
        raise BaselineRegistryError("registry must contain a baselines list")

    validated: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, entry in enumerate(baselines):
        if not isinstance(entry, dict):
            raise BaselineRegistryError(f"baseline entry {index} must be a mapping")
        entry_id = str(entry.get("id", f"entry_{index}"))
        missing = sorted(REQUIRED_FIELDS - set(entry))
        if missing:
            raise BaselineRegistryError(f"{entry_id} missing required fields: {missing}")
        if entry_id in seen_ids:
            raise BaselineRegistryError(f"duplicate baseline id: {entry_id}")
        seen_ids.add(entry_id)
        events = entry.get("events")
        if not isinstance(events, list) or not events:
            raise BaselineRegistryError(f"{entry_id} events must be a non-empty list")
        for event in events:
            if not isinstance(event, dict) or not event.get("type"):
                raise BaselineRegistryError(f"{entry_id} has invalid event entry")
            _validate_frame_range(entry_id, event)
        entry = dict(entry)
        entry["_registry_path"] = str(path)
        entry["_project_root"] = str(root)
        validated.append(entry)
    return validated


def _assert_expected_qa(entry_id: str, expected: dict[str, Any], actual: dict[str, Any]) -> None:
    for key, expected_value in expected.items():
        actual_value = actual.get(key)
        if isinstance(expected_value, float):
            if actual_value is None or abs(float(actual_value) - expected_value) > 1e-9:
                raise BaselineRegistryError(f"{entry_id} expected QA {key}={expected_value}, got {actual_value}")
        elif actual_value != expected_value:
            raise BaselineRegistryError(f"{entry_id} expected QA {key}={expected_value}, got {actual_value}")


def summarize_registry(registry_path: Path | str, *, project_root: Path | str | None = None) -> list[dict[str, Any]]:
    path = Path(registry_path)
    root = Path(project_root) if project_root is not None else path.resolve().parents[1]
    summaries: list[dict[str, Any]] = []
    for entry in load_registry(path, project_root=root):
        entry_id = str(entry["id"])
        episode_path = _resolve_path(root, str(entry["episode_dir"]))
        preview_path = _resolve_path(root, str(entry["preview_path"]))
        if not episode_path.exists():
            raise BaselineRegistryError(f"{entry_id} episode_dir does not exist: {episode_path}")
        if not preview_path.exists():
            raise BaselineRegistryError(f"{entry_id} preview_path does not exist: {preview_path}")

        report = evaluate_episode(episode_path)
        qa = report.to_dict()
        if entry.get("status") == "accepted" and not report.event_success_flag:
            raise BaselineRegistryError(f"{entry_id} accepted baseline failed QA: {report.failures}")
        expected_qa = entry.get("expected_qa")
        if isinstance(expected_qa, dict):
            _assert_expected_qa(entry_id, expected_qa, qa)

        summaries.append(
            {
                "id": entry_id,
                "task": entry.get("task"),
                "status": entry["status"],
                "manual_review": entry["manual_review"],
                "scenario_type": entry["scenario_type"],
                "events": entry["events"],
                "first_reappearing_frame": entry.get("first_reappearing_frame"),
                "notes": entry.get("notes"),
                "paths": {
                    "episode_dir": str(entry["episode_dir"]),
                    "preview_path": str(entry["preview_path"]),
                    "config_path": entry.get("config_path"),
                    "episode_exists": True,
                    "preview_exists": True,
                },
                "qa": qa,
            }
        )
    return summaries


def write_summary_json(output_path: Path | str, summaries: list[dict[str, Any]]) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "baseline_count": len(summaries),
        "baselines": summaries,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
```

- [ ] **Step 2: Run registry tests**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests/test_baseline_registry.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
4 passed
```

## Task 4: Add Export CLI

**Files:**

- Create: `scripts/export_baseline_summary.py`
- Modify: `tests/test_baseline_registry.py`

- [ ] **Step 1: Add CLI coverage to the tests**

Append to `tests/test_baseline_registry.py`:

```python
import subprocess
import sys


def test_export_baseline_summary_cli_writes_json(tmp_path: Path):
    episode_dir = _write_episode(tmp_path)
    registry_path = tmp_path / "accepted_baselines.yaml"
    output_path = tmp_path / "reports" / "summary.json"
    _write_registry(registry_path, episode_dir)

    result = subprocess.run(
        [
            sys.executable,
            "scripts/export_baseline_summary.py",
            "--registry",
            str(registry_path),
            "--project-root",
            str(tmp_path),
            "--output-json",
            str(output_path),
        ],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0
    assert "unit_baseline_001" in result.stdout
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["baseline_count"] == 1
```

- [ ] **Step 2: Run the CLI test and verify it fails**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests/test_baseline_registry.py::test_export_baseline_summary_cli_writes_json -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
FAIL because scripts/export_baseline_summary.py does not exist
```

- [ ] **Step 3: Create the export CLI**

Create `scripts/export_baseline_summary.py`:

```python
#!/usr/bin/env python3
"""Export accepted baseline QA summaries."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tracking_sdg.baseline_registry import BaselineRegistryError, summarize_registry, write_summary_json


def _event_text(events: list[dict]) -> str:
    chunks = []
    for event in events:
        start, end = event["frame_range"]
        chunks.append(f"{event['type']}[{start},{end}]")
    return ";".join(chunks)


def _print_table(summaries: list[dict]) -> None:
    print("id\tscenario_type\tqa\tframes\ttarget_visible_ratio\tevents\tpreview")
    for item in summaries:
        qa = item["qa"]
        status = "PASS" if qa["event_success_flag"] else "FAIL"
        print(
            "\t".join(
                [
                    str(item["id"]),
                    str(item["scenario_type"]),
                    status,
                    str(qa["frame_count"]),
                    f"{float(qa['target_visible_ratio']):.6f}",
                    _event_text(item["events"]),
                    str(item["paths"]["preview_path"]),
                ]
            )
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=PROJECT_ROOT / "configs_l2c" / "accepted_baselines.yaml")
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    try:
        summaries = summarize_registry(args.registry, project_root=args.project_root)
    except BaselineRegistryError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    _print_table(summaries)
    if args.output_json is not None:
        write_summary_json(args.output_json, summaries)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run registry tests**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests/test_baseline_registry.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
5 passed
```

## Task 5: Add Accepted Baseline Registry

**Files:**

- Create: `configs_l2c/accepted_baselines.yaml`

- [ ] **Step 1: Create the registry**

Create `configs_l2c/accepted_baselines.yaml`:

```yaml
baselines:
  - id: task_h_out_of_view_quality_001
    task: H
    status: accepted
    manual_review: accepted
    scenario_type: out_of_view_quality
    episode_dir: datasets/task_h_out_of_view_quality_001/episodes/out_of_view_quality_001
    preview_path: datasets/task_h_out_of_view_quality_001/episodes/out_of_view_quality_001/preview/overlay.mp4
    config_path: configs/task_h_out_of_view_quality_001.yaml
    events:
      - type: out_of_view
        frame_range: [262, 341]
    expected_qa:
      event_success_flag: true
      frame_count: 720
      target_lost_frame_count: 80
      target_reappeared_after_loss: true
      intended_lost_event_success: true
    notes: accepted long out-of-view quality baseline with stabilized follow camera

  - id: task_k_static_obstacle_long_003
    task: K
    status: accepted
    manual_review: accepted
    scenario_type: static_obstacle_long
    episode_dir: datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003
    preview_path: datasets/task_k_static_obstacle_long_003/episodes/static_obstacle_long_003/preview/overlay.mp4
    config_path: configs/task_k_static_obstacle_long_003.yaml
    events:
      - type: static_occlusion
        frame_range: [109, 168]
    expected_qa:
      event_success_flag: true
      frame_count: 420
      target_lost_frame_count: 60
      target_reappeared_after_loss: true
      intended_lost_event_success: true
    notes: accepted physical static-obstacle baseline after safer clearance tuning

  - id: task_l1_dynamic_cross_002
    task: L1
    status: accepted
    manual_review: accepted
    scenario_type: dynamic_cross_occlusion
    episode_dir: datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002
    preview_path: datasets/task_l1_dynamic_cross_002/episodes/dynamic_cross_002/preview/overlay.mp4
    config_path: configs/task_l1_dynamic_cross_002.yaml
    events:
      - type: person_partial_occlusion
        frame_range: [150, 163]
    expected_qa:
      event_success_flag: true
      frame_count: 360
      intended_partial_occlusion_success: true
      partial_occlusion_area_ratio: 0.7360981464195226
    notes: accepted perpendicular dynamic person-to-person partial occlusion baseline

  - id: task_l2_parallel_occlusion_005
    task: L2-B
    status: accepted
    manual_review: accepted
    scenario_type: parallel_dynamic_occlusion
    episode_dir: datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005
    preview_path: datasets/task_l2_parallel_occlusion_005/episodes/parallel_occlusion_005/preview/overlay.mp4
    config_path: configs/task_l2_parallel_occlusion_005.yaml
    events:
      - type: person_partial_occlusion
        frame_range: [185, 191]
    expected_qa:
      event_success_flag: true
      frame_count: 360
      intended_partial_occlusion_success: true
      partial_occlusion_area_ratio: 0.739938197166114
    notes: accepted same-direction parallel dynamic person occlusion baseline

  - id: task_l2_identity_interference_003
    task: L2-C
    status: accepted
    manual_review: accepted
    scenario_type: identity_interference
    episode_dir: datasets/task_l2_identity_interference_003/episodes/identity_interference_003
    preview_path: datasets/task_l2_identity_interference_003/episodes/identity_interference_003/preview/overlay.mp4
    config_path: configs_l2c/task_l2_identity_interference_003.yaml
    events:
      - type: identity_interference
        frame_range: [137, 220]
    expected_qa:
      event_success_flag: true
      frame_count: 300
      intended_identity_interference_success: true
      min_identity_confuser_distance_px: 98.7484177088423
    notes: accepted side-by-side identity-confuser baseline without occlusion labeling

  - id: task_m_relock_risk_003
    task: M
    status: accepted
    manual_review: accepted
    scenario_type: relock_risk
    episode_dir: datasets/task_m_relock_risk_003/episodes/relock_risk_003
    preview_path: datasets/task_m_relock_risk_003/episodes/relock_risk_003/preview/overlay.mp4
    config_path: configs_l2c/task_m_relock_risk_003.yaml
    events:
      - type: identity_interference
        frame_range: [40, 160]
      - type: out_of_view
        frame_range: [207, 295]
    first_reappearing_frame: 296
    expected_qa:
      event_success_flag: true
      frame_count: 480
      target_lost_frame_count: 89
      target_reappeared_after_loss: true
      intended_identity_interference_success: true
      intended_lost_event_success: true
      min_identity_confuser_distance_px: 29.129023327259016
    notes: first accepted combined identity-interference plus out-of-view re-lock-risk baseline
```

- [ ] **Step 2: Run export on the real registry**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python scripts/export_baseline_summary.py \
  --registry configs_l2c/accepted_baselines.yaml \
  --output-json reports/accepted_baselines_summary.json
```

Expected:

```text
stdout table contains six rows after the header:
  task_h_out_of_view_quality_001
  task_k_static_obstacle_long_003
  task_l1_dynamic_cross_002
  task_l2_parallel_occlusion_005
  task_l2_identity_interference_003
  task_m_relock_risk_003

Every row has qa=PASS.
reports/accepted_baselines_summary.json exists.
```

If expected QA values differ because refreshed metadata changes only derived ratios while keeping event semantics correct, update `expected_qa` to exact current values and rerun export. Do not loosen `event_success_flag`, event-success booleans, or frame counts.

## Task 6: Rewrite README In Chinese

**Files:**

- Modify: `README.md`

- [ ] **Step 1: Replace README with the Chinese two-workflow structure**

Replace `README.md` with:

```markdown
# Tracking SDG

本项目用于在 Isaac Sim Workstation / IRA 环境中生成机器人第一视角的目标人跟随、遮挡、出画、重现、身份干扰和 re-lock risk 数据。

当前主线是 Isaac Sim 4.5.0 Workstation。旧 IsaacLab 生成器不是当前主路径。

## 1. 正式启动

正式启动指真实或在线图像流进入下游 tracking pipeline。这个环节依赖另一个项目里的 ROS 节点：

```text
/home/cmit/cgz/face_yolo_gesture_reid/rostopic_image_sub/tracking_pipeline_node.py
```

这个文件不属于本仓库。本仓库负责生成 synthetic episodes、metadata、bbox、QA 和 replay 分析材料；正式在线跟踪由 `face_yolo_gesture_reid` 项目负责。

典型关系是：

```text
相机 / ROS image topic
  -> /home/cmit/cgz/face_yolo_gesture_reid/rostopic_image_sub/tracking_pipeline_node.py
  -> detector / tracker / ReID / memory
  -> 实时跟踪输出
```

正式启动前需要确认：

```bash
cd /home/cmit/cgz/face_yolo_gesture_reid
# 根据该项目自己的环境启动 ROS、模型权重和 topic 配置。
# 本仓库不伪造具体 rosrun/roslaunch 参数，避免误导正式部署。
```

本仓库在正式启动中的作用是提供可控测试片段和标注定义，用来验证下游 pipeline 在以下情况下是否稳定：

```text
target out_of_view
static_occlusion
person_partial_occlusion
identity_interference
relock_risk
```

不要把 Isaac 数据生成命令当成正式 tracker 启动命令。Isaac 生成的是离线数据，`tracking_pipeline_node.py` 处理的是在线图像流。

## 2. Replay 分析、录制

Replay 分析指复盘 Isaac 生成的 episode，检查 overlay 视频、QA、逐帧 metadata，并导出 accepted baseline summary。录制指继续用 Isaac Sim 生成新的场景片段。

### 2.1 进入项目环境

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
export PYTHONPATH=/data/cgz/tracking_sdg
```

### 2.2 查看 accepted baseline 清单

人工验收通过的 baseline 记录在：

```text
configs_l2c/accepted_baselines.yaml
```

导出 summary：

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/export_baseline_summary.py \
  --registry configs_l2c/accepted_baselines.yaml \
  --output-json reports/accepted_baselines_summary.json
```

输出 JSON：

```text
reports/accepted_baselines_summary.json
```

### 2.3 查看视频和 episode 文件

每个 episode 的基本结构是：

```text
episode/
  rgb/000000.png
  labels/000000.txt
  annotations/frame_labels.jsonl
  camera_params/000000.json
  metadata.json
  preview/overlay.mp4
```

优先查看 registry 中的 `preview_path`。例如：

```text
datasets/task_m_relock_risk_003/episodes/relock_risk_003/preview/overlay.mp4
```

### 2.4 单个 episode QA

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/qa_episode.py \
  --episode-dir datasets/task_m_relock_risk_003/episodes/relock_risk_003 \
  --json
```

关键字段：

```text
event_success_flag
failures
target_lost_frame_count
target_reappeared_after_loss
intended_lost_event_success
intended_partial_occlusion_success
intended_identity_interference_success
partial_occlusion_area_ratio
min_identity_confuser_distance_px
```

### 2.5 从已有原始输出重新生成 metadata / overlay

当代码里的 annotation schema 或 QA 逻辑更新后，旧 episode 可能需要重新转换：

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_003.yaml \
  --convert-existing \
  --stop-on-failure
```

只在已有 raw episode 与 config 匹配时使用 `--convert-existing`。不要用它给没有真实证据的事件强行补 label。

### 2.6 录制新的 Isaac 场景

录制前先检查是否已有 Isaac / Kit 进程占用 GPU：

```bash
ps -eo pid,etime,cmd | grep -E "scripts/run_workstation_ira_episode.py|scripts/sdg_scheduler_profiled.py|isaacsim/kit/python/bin/python3" | grep -v grep || true
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader || true
```

Dry-run：

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_003.yaml \
  --dry-run
```

正式生成：

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_003.yaml \
  --run \
  --stop-on-failure
```

### 2.7 当前项目记忆

历史决策、候选失败原因、人工验收记录和下一步规划记录在：

```text
2026-05-12-memory.md
docs/superpowers/specs/
docs/superpowers/plans/
```
```

- [ ] **Step 2: Manually check README headings**

Run:

```bash
cd /data/cgz/tracking_sdg
grep -n "^## " README.md
```

Expected:

```text
## 1. 正式启动
## 2. Replay 分析、录制
```

## Task 7: Full Verification

**Files:**

- Read: all modified files.

- [ ] **Step 1: Run targeted tests**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests/test_baseline_registry.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
5 passed
```

- [ ] **Step 2: Run full test suite**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
All tests pass.
Previous count before Task N was 107 passed; expected new count is 112 passed if only the five new tests are added.
```

- [ ] **Step 3: Run real registry export**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python scripts/export_baseline_summary.py \
  --registry configs_l2c/accepted_baselines.yaml \
  --output-json reports/accepted_baselines_summary.json
```

Expected:

```text
Six PASS rows in stdout.
reports/accepted_baselines_summary.json exists.
```

## Task 8: Update Memory

**Files:**

- Modify: `2026-05-12-memory.md`

- [ ] **Step 1: Append Task N result**

Append a section:

```markdown
## Task N: Accepted Baseline Registry And Replay Export

Status: implemented.

Artifacts:

```text
registry: configs_l2c/accepted_baselines.yaml
export script: scripts/export_baseline_summary.py
summary json: reports/accepted_baselines_summary.json
tests: tests/test_baseline_registry.py
README: Chinese, split into formal startup and replay analysis/recording
```

Accepted registry entries:

```text
task_h_out_of_view_quality_001
task_k_static_obstacle_long_003
task_l1_dynamic_cross_002
task_l2_parallel_occlusion_005
task_l2_identity_interference_003
task_m_relock_risk_003
```

Important implementation note:

```text
Older accepted K/L1/L2-B metadata was refreshed with --convert-existing so current v2 QA includes identity_role and identity evidence defaults.
Export does not weaken QA. Accepted registry entries must pass evaluate_episode.
```

Verification:

```text
PYTHONPATH=/data/cgz/tracking_sdg python scripts/export_baseline_summary.py --registry configs_l2c/accepted_baselines.yaml --output-json reports/accepted_baselines_summary.json
result: six PASS rows

PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
result: <exact pytest result>
```
```

- [ ] **Step 2: Check git status**

Run:

```bash
cd /data/cgz/tracking_sdg
git status --short
```

Expected:

```text
Modified/created files for Task N are visible.
The repository may still show many untracked files because no initial commit exists.
```

## Self-Review

Spec coverage:

```text
Registry: Task 5.
Export summary script: Tasks 3-5 and 7.
README Chinese two-workflow split: Task 6.
Tests: Tasks 2, 4, 7.
Memory update: Task 8.
No new episode generation or new labels: all tasks operate on existing episodes and current metadata conversion.
```

Placeholder scan:

```text
No TODO/TBD placeholders are present. README explicitly avoids inventing exact ROS launch arguments for the downstream face_yolo project.
```

Type consistency:

```text
Registry uses event frame_range, while scenario configs keep approx_frame_range. The exporter reports registry frame_range and uses existing QA output from evaluate_episode.
```
