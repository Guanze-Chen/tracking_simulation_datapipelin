#!/usr/bin/env python3
"""Analyze whether generated characters entered static obstacle footprints."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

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
            root_position = [float(value) for value in character["root_position"]]
            position = [
                float(value)
                for value in character.get("joint_position", character["root_position"])
            ]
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
                            "root_position": root_position,
                            "checked_position": position,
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
