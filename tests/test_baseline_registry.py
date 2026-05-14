import json
import subprocess
import sys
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
