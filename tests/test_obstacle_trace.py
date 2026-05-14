import json
import subprocess
import sys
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
            "checked_position": [1.0, 0.0, 0.0],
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


def test_analyze_obstacle_trace_prefers_joint_position_over_static_root(tmp_path: Path):
    trace_path = tmp_path / "character_trace.jsonl"
    metadata_path = tmp_path / "metadata.json"
    trace_path.write_text(
        json.dumps(
            {
                "frame": 10,
                "characters": [
                    {
                        "name": "Character",
                        "root_position": [0.0, 1.5, 0.0],
                        "joint_position": [1.0, 0.0, 0.9],
                    },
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
    assert report["violations"][0]["root_position"] == [0.0, 1.5, 0.0]
    assert report["violations"][0]["checked_position"] == [1.0, 0.0, 0.9]


def test_analyze_obstacle_trace_cli_runs_from_repo_root(tmp_path: Path):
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

    result = subprocess.run(
        [
            sys.executable,
            "scripts/analyze_obstacle_trace.py",
            "--trace",
            str(trace_path),
            "--metadata",
            str(metadata_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert '"pass": true' in result.stdout
