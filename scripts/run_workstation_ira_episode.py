#!/usr/bin/env python3
"""Generate, optionally run, and convert a Workstation IRA episode."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tracking_sdg.official_people import PeopleGoToCommand
from tracking_sdg.workstation_pipeline import WorkstationIraEpisodeRequest, run_workstation_ira_episode


def parse_waypoint(value: str) -> tuple[float, float, float]:
    parts = value.split(",")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("waypoint must be formatted as x,y,z")
    return float(parts[0]), float(parts[1]), float(parts[2])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode-id", required=True)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--episode-dir", required=True, type=Path)
    parser.add_argument("--character-name", default="Character_01")
    parser.add_argument("--waypoint", action="append", type=parse_waypoint, required=True)
    parser.add_argument("--final-yaw-deg", default=None, type=float)
    parser.add_argument("--simulation-length", default=120, type=int)
    parser.add_argument("--fps", default=30, type=int)
    parser.add_argument("--render-width", default=1280, type=int)
    parser.add_argument("--render-height", default=720, type=int)
    parser.add_argument("--seed", default=123456, type=int)
    parser.add_argument("--save-usd", action="store_true")
    parser.add_argument("--follow-camera", action="store_true", help="Use a scripted low robot-dog follow camera.")
    parser.add_argument("--follow-distance", default=1.6, type=float)
    parser.add_argument("--camera-height", default=0.45, type=float)
    parser.add_argument("--look-at-height", default=1.2, type=float)
    parser.add_argument("--side-offset", default=0.0, type=float)
    parser.add_argument("--target-forward-axis", default="-Y", choices=["+X", "-X", "+Y", "-Y", "X", "Y"])
    parser.add_argument("--follow-camera-mode", default="waypoint", choices=["waypoint", "target-root", "target-joint"])
    parser.add_argument("--target-joint", default="Pelvis")
    parser.add_argument("--follow-frame-lag", default=0, type=int)
    parser.add_argument("--run", action="store_true", help="Run Workstation Isaac Sim scheduler.")
    parser.add_argument("--no-convert", action="store_true", help="Skip raw IRA output conversion.")
    parser.add_argument("--no-preview", action="store_true", help="Skip preview MP4 generation.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    request = WorkstationIraEpisodeRequest(
        episode_id=args.episode_id,
        work_dir=args.work_dir,
        episode_dir=args.episode_dir,
        commands=[
            PeopleGoToCommand(
                character_name=args.character_name,
                waypoints=args.waypoint,
                final_yaw_deg=args.final_yaw_deg,
            )
        ],
        simulation_length=args.simulation_length,
        fps=args.fps,
        render_width=args.render_width,
        render_height=args.render_height,
        seed=args.seed,
        save_usd=args.save_usd,
        follow_camera=args.follow_camera,
        follow_distance=args.follow_distance,
        camera_height=args.camera_height,
        look_at_height=args.look_at_height,
        side_offset=args.side_offset,
        target_forward_axis=args.target_forward_axis,
        follow_camera_mode=args.follow_camera_mode,
        target_joint=args.target_joint,
        follow_frame_lag=args.follow_frame_lag,
    )
    result = run_workstation_ira_episode(
        request,
        run_isaac=args.run,
        convert_output=not args.no_convert,
        write_preview=not args.no_preview,
    )
    print(
        json.dumps(
            {
                "episode_id": result.episode_id,
                "config_path": str(result.config_path),
                "raw_output_dir": str(result.raw_output_dir),
                "episode_dir": str(result.episode_dir),
                "command": result.command,
                "metadata": result.metadata,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
