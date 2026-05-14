"""Helpers for the Workstation Isaac Sim IRA / Agent SDG route."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from tracking_sdg.camera_profiles import REALSENSE_D435I_RGB
from tracking_sdg.official_people import PeopleGoToCommand, write_command_file


DEFAULT_ISAACSIM_ROOT = Path("/data/cgz/isaacsim")
DEFAULT_WORKSTATION_PYTHON = DEFAULT_ISAACSIM_ROOT / "python.sh"
DEFAULT_SDG_SCHEDULER = Path("tools/agent_sdg/sdg_scheduler.py")
DEFAULT_PROFILED_SDG_SCHEDULER = Path("/data/cgz/tracking_sdg/scripts/sdg_scheduler_profiled.py")
DEFAULT_SCENE_USD = Path(
    "/data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Simple_Warehouse/full_warehouse.usd"
)
DEFAULT_CHARACTER_ASSET_DIR = Path("/data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/People/Characters")


@dataclass(frozen=True)
class WorkstationIraScenario:
    work_dir: Path
    output_dir: Path
    commands: Sequence[PeopleGoToCommand]
    scene_usd: Path = DEFAULT_SCENE_USD
    character_asset_dir: Path = DEFAULT_CHARACTER_ASSET_DIR
    simulation_length: int = 120
    seed: int = 123456
    camera_num: int = 1
    render_width: int = REALSENSE_D435I_RGB.width
    render_height: int = REALSENSE_D435I_RGB.height
    fps: int = REALSENSE_D435I_RGB.fps
    character_num: int = 1
    rgb: bool = True
    camera_params: bool = True
    object_info_bounding_box_2d_tight: bool = True
    object_info_bounding_box_2d_loose: bool = False
    object_info_bounding_box_3d: bool = False
    spawn_from_first_waypoint: bool = True
    extra_replicator_parameters: dict[str, bool | int | float | str] = field(default_factory=dict)


@dataclass(frozen=True)
class WorkstationIraFiles:
    config_path: Path
    command_path: Path
    route_command_path: Path
    robot_command_path: Path
    output_dir: Path


def _yaml_scalar(value: bool | int | float | str | Path) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def render_workstation_ira_config(scenario: WorkstationIraScenario, command_path: Path, robot_command_path: Path) -> str:
    parameters: dict[str, bool | int | float | str] = {
        "output_dir": str(scenario.output_dir),
        "rgb": scenario.rgb,
        "camera_params": scenario.camera_params,
        "object_info_bounding_box_2d_tight": scenario.object_info_bounding_box_2d_tight,
        "object_info_bounding_box_2d_loose": scenario.object_info_bounding_box_2d_loose,
        "object_info_bounding_box_3d": scenario.object_info_bounding_box_3d,
    }
    parameters.update(scenario.extra_replicator_parameters)
    parameter_lines = "\n".join(f"      {key}: {_yaml_scalar(value)}" for key, value in parameters.items())
    return (
        "isaacsim.replicator.agent:\n"
        "  version: 0.5.1\n"
        "  global:\n"
        f"    seed: {scenario.seed}\n"
        f"    simulation_length: {scenario.simulation_length}\n"
        "  scene:\n"
        f"    asset_path: {scenario.scene_usd}\n"
        "  sensor:\n"
        f"    camera_num: {scenario.camera_num}\n"
        "  character:\n"
        f"    asset_path: {scenario.character_asset_dir}/\n"
        f"    command_file: {command_path}\n"
        "    filters: \"\"\n"
        f"    num: {scenario.character_num}\n"
        "  robot:\n"
        f"    command_file: {robot_command_path}\n"
        "    nova_carter_num: 0\n"
        "    transporter_num: 0\n"
        "    write_data: false\n"
        "  replicator:\n"
        "    writer: IRABasicWriter\n"
        "    parameters:\n"
        f"{parameter_lines}\n"
    )


def write_workstation_ira_files(scenario: WorkstationIraScenario) -> WorkstationIraFiles:
    if scenario.camera_num < 1:
        raise ValueError("camera_num must be at least 1 for IRABasicWriter render products")
    if not scenario.commands:
        raise ValueError("at least one PeopleGoToCommand is required")

    scenario.work_dir.mkdir(parents=True, exist_ok=True)
    scenario.output_dir.mkdir(parents=True, exist_ok=True)
    command_path = scenario.work_dir / "people_command.txt"
    route_command_path = scenario.work_dir / "people_route_command.txt"
    robot_command_path = scenario.work_dir / "robot_command.txt"
    config_path = scenario.work_dir / "config.yaml"

    write_command_file(route_command_path, scenario.commands)
    write_command_file(command_path, _people_motion_commands(scenario))
    robot_command_path.write_text("", encoding="utf-8")
    config_path.write_text(
        render_workstation_ira_config(scenario, command_path=command_path, robot_command_path=robot_command_path),
        encoding="utf-8",
    )
    return WorkstationIraFiles(
        config_path=config_path,
        command_path=command_path,
        route_command_path=route_command_path,
        robot_command_path=robot_command_path,
        output_dir=scenario.output_dir,
    )


def _people_motion_commands(scenario: WorkstationIraScenario) -> list[PeopleGoToCommand]:
    if not scenario.spawn_from_first_waypoint:
        return list(scenario.commands)
    commands: list[PeopleGoToCommand] = []
    for command in scenario.commands:
        waypoints = command.waypoints[1:] if len(command.waypoints) > 1 else command.waypoints
        commands.append(
            PeopleGoToCommand(
                character_name=command.character_name,
                waypoints=waypoints,
                final_yaw_deg=command.final_yaw_deg,
            )
        )
    return commands


def build_workstation_ira_command(
    config_path: Path | str,
    isaacsim_python: Path | str = DEFAULT_WORKSTATION_PYTHON,
    scheduler: Path | str = DEFAULT_PROFILED_SDG_SCHEDULER,
    save_usd: bool = False,
    width: int = REALSENSE_D435I_RGB.width,
    height: int = REALSENSE_D435I_RGB.height,
    follow_camera_command_path: Path | str | None = None,
    follow_distance: float = 1.6,
    camera_height: float = 0.45,
    look_at_height: float = 1.2,
    side_offset: float = 0.0,
    target_forward_axis: str = "-Y",
    follow_camera_mode: str = "waypoint",
    target_joint: str = "Pelvis",
    follow_frame_lag: int = 0,
    follow_lag_ramp_frames: int = 0,
    stationary_lock_frames: int = 0,
    stationary_movement_epsilon: float = 0.0,
    max_forward_turn_degrees_per_frame: float = 180.0,
    occluder_specs: Sequence[dict[str, object]] = (),
    spawn_command_path: Path | str | None = None,
    spawn_from_command_start: bool = False,
    preserve_command_file: bool = True,
) -> list[str]:
    if follow_frame_lag < 0:
        raise ValueError("follow_frame_lag must be non-negative")
    if follow_lag_ramp_frames < 0:
        raise ValueError("follow_lag_ramp_frames must be non-negative")
    if stationary_lock_frames < 0:
        raise ValueError("stationary_lock_frames must be non-negative")
    if stationary_movement_epsilon < 0.0:
        raise ValueError("stationary_movement_epsilon must be non-negative")
    if max_forward_turn_degrees_per_frame < 0.0:
        raise ValueError("max_forward_turn_degrees_per_frame must be non-negative")
    command = [str(isaacsim_python), str(scheduler), "-c", str(config_path)]
    command.extend(["--width", str(width), "--height", str(height)])
    if preserve_command_file:
        command.append("--preserve-command-file")
    if spawn_from_command_start and spawn_command_path is not None:
        command.extend(["--spawn-from-command-start", "--spawn-command-file", str(spawn_command_path)])
    if follow_camera_command_path is not None:
        command.extend(
            [
                "--follow-camera",
                "--follow-command-file",
                str(follow_camera_command_path),
                "--follow-distance",
                str(follow_distance),
                "--camera-height",
                str(camera_height),
                "--look-at-height",
                str(look_at_height),
                "--side-offset",
                str(side_offset),
                f"--target-forward-axis={target_forward_axis}",
                "--follow-camera-mode",
                follow_camera_mode,
                "--target-joint",
                target_joint,
                "--follow-frame-lag",
                str(follow_frame_lag),
                "--follow-lag-ramp-frames",
                str(follow_lag_ramp_frames),
                "--stationary-lock-frames",
                str(stationary_lock_frames),
                "--stationary-movement-epsilon",
                str(stationary_movement_epsilon),
                "--max-forward-turn-degrees-per-frame",
                str(max_forward_turn_degrees_per_frame),
            ]
        )
    for spec in occluder_specs:
        command.extend(["--occluder-spec", json.dumps(spec)])
    if occluder_specs:
        report_path = Path(config_path).parent / "obstacle_report.json"
        command.extend(["--obstacle-report-path", str(report_path)])
    if save_usd:
        command.append("--save_usd")
    return command
