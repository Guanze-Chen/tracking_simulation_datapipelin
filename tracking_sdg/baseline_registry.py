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
