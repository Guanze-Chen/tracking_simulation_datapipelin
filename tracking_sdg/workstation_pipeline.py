"""End-to-end orchestration for Workstation IRA episode generation."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from tracking_sdg.camera_profiles import REALSENSE_D435I_RGB
from tracking_sdg.ira_output import convert_ira_output_to_episode
from tracking_sdg.official_people import PeopleGoToCommand
from tracking_sdg.preview import write_overlay_video
from tracking_sdg.workstation_ira import (
    WorkstationIraScenario,
    build_workstation_ira_command,
    write_workstation_ira_files,
)


@dataclass(frozen=True)
class WorkstationIraEpisodeRequest:
    episode_id: str
    work_dir: Path
    episode_dir: Path
    commands: Sequence[PeopleGoToCommand]
    simulation_length: int = 120
    fps: int = REALSENSE_D435I_RGB.fps
    render_width: int = REALSENSE_D435I_RGB.width
    render_height: int = REALSENSE_D435I_RGB.height
    seed: int = 123456
    camera_num: int = 1
    character_num: int | None = None
    save_usd: bool = False
    follow_camera: bool = False
    follow_distance: float = 1.6
    camera_height: float = 0.45
    look_at_height: float = 1.2
    side_offset: float = 0.0
    target_forward_axis: str = "-Y"
    follow_camera_mode: str = "waypoint"
    target_joint: str = "Pelvis"
    follow_frame_lag: int = 0
    follow_lag_ramp_frames: int = 0
    stationary_lock_frames: int = 0
    stationary_movement_epsilon: float = 0.0
    max_forward_turn_degrees_per_frame: float = 180.0
    target_character_name: str | None = None
    distractor_character_names: Sequence[str] = ()
    occluders: Sequence[dict[str, Any]] = ()
    intended_events: Sequence[dict[str, Any]] = ()


@dataclass(frozen=True)
class WorkstationIraEpisodeResult:
    episode_id: str
    config_path: Path
    raw_output_dir: Path
    episode_dir: Path
    command: list[str]
    metadata: dict[str, Any] | None


def run_workstation_ira_episode(
    request: WorkstationIraEpisodeRequest,
    run_isaac: bool = False,
    convert_output: bool = True,
    write_preview: bool = True,
) -> WorkstationIraEpisodeResult:
    raw_output_dir = request.work_dir / "output"
    scenario = WorkstationIraScenario(
        work_dir=request.work_dir,
        output_dir=raw_output_dir,
        commands=request.commands,
        simulation_length=request.simulation_length,
        seed=request.seed,
        camera_num=request.camera_num,
        character_num=request.character_num or len(request.commands),
        render_width=request.render_width,
        render_height=request.render_height,
        fps=request.fps,
    )
    files = write_workstation_ira_files(scenario)
    command = build_workstation_ira_command(
        files.config_path,
        save_usd=request.save_usd,
        width=request.render_width,
        height=request.render_height,
        follow_camera_command_path=files.route_command_path if request.follow_camera else None,
        follow_distance=request.follow_distance,
        camera_height=request.camera_height,
        look_at_height=request.look_at_height,
        side_offset=request.side_offset,
        target_forward_axis=request.target_forward_axis,
        follow_camera_mode=request.follow_camera_mode,
        target_joint=request.target_joint,
        follow_frame_lag=request.follow_frame_lag,
        follow_lag_ramp_frames=request.follow_lag_ramp_frames,
        stationary_lock_frames=request.stationary_lock_frames,
        stationary_movement_epsilon=request.stationary_movement_epsilon,
        max_forward_turn_degrees_per_frame=request.max_forward_turn_degrees_per_frame,
        occluder_specs=request.occluders,
        spawn_command_path=files.route_command_path,
        spawn_from_command_start=True,
    )

    if run_isaac:
        env = os.environ.copy()
        env.setdefault("OMNI_KIT_ACCEPT_EULA", "YES")
        subprocess.run(command, cwd="/data/cgz/isaacsim", env=env, check=True)

    metadata: dict[str, Any] | None = None
    if convert_output:
        metadata = convert_ira_output_to_episode(
            writer_dir=files.output_dir,
            episode_dir=request.episode_dir,
            fps=request.fps,
            target_character_name=request.target_character_name,
            distractor_character_names=list(request.distractor_character_names),
            intended_events=list(request.intended_events),
        )
        metadata["episode_id"] = request.episode_id
        metadata["requested_camera_profile"] = {
            "name": REALSENSE_D435I_RGB.name,
            "width": request.render_width,
            "height": request.render_height,
            "fps": request.fps,
        }
        if write_preview:
            preview_path = write_overlay_video(request.episode_dir, fps=request.fps)
            metadata["preview_path"] = str(preview_path)
        (request.episode_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return WorkstationIraEpisodeResult(
        episode_id=request.episode_id,
        config_path=files.config_path,
        raw_output_dir=files.output_dir,
        episode_dir=request.episode_dir,
        command=command,
        metadata=metadata,
    )
