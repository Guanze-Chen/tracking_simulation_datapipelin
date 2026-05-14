#!/usr/bin/env python3
"""Run a Workstation IRA scenario set and write dataset summaries."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tracking_sdg.scenario_runner import build_episode_request, run_scenario_set
from tracking_sdg.scenario_spec import load_scenario_set


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/task_f_mvp_001.yaml"))
    parser.add_argument("--run", action="store_true", help="Launch Isaac Sim and convert generated output.")
    parser.add_argument("--convert-existing", action="store_true", help="Convert existing raw output without launching Isaac Sim.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned episode requests without launching Isaac.")
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument("--stop-on-failure", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    scenario_set = load_scenario_set(args.config)
    if args.dry_run or (not args.run and not args.convert_existing):
        previews = [build_episode_request(scenario_set, episode) for episode in scenario_set.episodes]
        print(
            json.dumps(
                [
                    {
                        "episode_id": request.episode_id,
                        "work_dir": str(request.work_dir),
                        "episode_dir": str(request.episode_dir),
                        "characters": [command.character_name for command in request.commands],
                        "follow_camera_mode": request.follow_camera_mode,
                        "target_joint": request.target_joint,
                    }
                    for request in previews
                ],
                indent=2,
            )
        )
        return 0

    entries = run_scenario_set(
        scenario_set,
        run_isaac=args.run,
        convert_existing_output=args.convert_existing,
        skip_existing=args.skip_existing,
        write_preview=not args.no_preview,
        stop_on_failure=args.stop_on_failure,
    )
    print(json.dumps(entries, indent=2))
    return 0 if all(entry.get("qa_pass") for entry in entries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
