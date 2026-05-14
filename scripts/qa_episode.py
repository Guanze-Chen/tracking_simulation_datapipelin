#!/usr/bin/env python3
"""Evaluate generated tracking episodes."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tracking_sdg.qa import EpisodeQAReport, evaluate_episode


def _episode_dirs(args: argparse.Namespace) -> list[Path]:
    if args.episode_dir is not None:
        return [args.episode_dir]
    if args.dataset_dir is not None:
        return sorted(path for path in args.dataset_dir.iterdir() if (path / "annotations" / "frame_labels.jsonl").exists())
    raise ValueError("--episode-dir or --dataset-dir is required")


def _write_report(path: Path, reports: list[EpisodeQAReport]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [report.to_dict() for report in reports]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode-dir", type=Path, default=None)
    parser.add_argument("--dataset-dir", type=Path, default=None)
    parser.add_argument("--write-report", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    reports = [evaluate_episode(path) for path in _episode_dirs(args)]
    if args.write_report is not None:
        _write_report(args.write_report, reports)

    if args.json:
        print(json.dumps([report.to_dict() for report in reports], indent=2), flush=True)
    else:
        for report in reports:
            status = "PASS" if report.event_success_flag else "FAIL"
            failures = "" if report.event_success_flag else f" failures={';'.join(report.failures)}"
            print(f"{status} event_success_flag={str(report.event_success_flag).lower()} episode={report.episode_dir}{failures}")

    return 0 if all(report.event_success_flag for report in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
