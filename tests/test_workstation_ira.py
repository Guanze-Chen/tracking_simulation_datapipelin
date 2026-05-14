from pathlib import Path

from tracking_sdg.official_people import PeopleGoToCommand
from tracking_sdg.workstation_ira import (
    DEFAULT_PROFILED_SDG_SCHEDULER,
    DEFAULT_WORKSTATION_PYTHON,
    WorkstationIraScenario,
    build_workstation_ira_command,
    write_workstation_ira_files,
)


def test_write_workstation_ira_files_creates_config_and_commands(tmp_path: Path):
    scenario = WorkstationIraScenario(
        work_dir=tmp_path / "ep_ira",
        output_dir=tmp_path / "ep_ira" / "raw_output",
        commands=[
            PeopleGoToCommand(
                character_name="Character_01",
                waypoints=[(0.0, 0.0, 0.0), (3.0, 0.0, 0.0)],
                final_yaw_deg=None,
            )
        ],
        simulation_length=90,
        camera_num=1,
        rgb=True,
        camera_params=True,
        object_info_bounding_box_2d_tight=True,
    )

    files = write_workstation_ira_files(scenario)

    assert files.config_path == tmp_path / "ep_ira" / "config.yaml"
    assert files.command_path.read_text(encoding="utf-8") == (
        "Character_01 GoTo 3.000 0.000 0.000 _\n"
    )
    assert files.route_command_path.read_text(encoding="utf-8") == (
        "Character_01 GoTo 0.000 0.000 0.000 3.000 0.000 0.000 _\n"
    )
    assert files.robot_command_path.read_text(encoding="utf-8") == ""

    config = files.config_path.read_text(encoding="utf-8")
    assert "asset_path: /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Simple_Warehouse/full_warehouse.usd" in config
    assert f"command_file: {files.command_path}" in config
    assert f"output_dir: {scenario.output_dir}" in config
    assert "camera_num: 1" in config
    assert "object_info_bounding_box_2d_tight: true" in config

    command = build_workstation_ira_command(files.config_path)
    assert command[:2] == [str(DEFAULT_WORKSTATION_PYTHON), str(DEFAULT_PROFILED_SDG_SCHEDULER)]
    assert command[command.index("--width") + 1] == "1280"
    assert command[command.index("--height") + 1] == "720"
    assert "--preserve-command-file" in command


def test_build_workstation_ira_command_uses_profiled_scheduler(tmp_path: Path):
    config_path = tmp_path / "config.yaml"

    command = build_workstation_ira_command(config_path)

    assert command[:2] == [str(DEFAULT_WORKSTATION_PYTHON), str(DEFAULT_PROFILED_SDG_SCHEDULER)]
    assert command[command.index("-c") + 1] == str(config_path)
    assert command[command.index("--width") + 1] == "1280"
    assert command[command.index("--height") + 1] == "720"


def test_build_workstation_ira_command_accepts_custom_render_size(tmp_path: Path):
    command = build_workstation_ira_command(tmp_path / "config.yaml", width=640, height=480)

    assert command[command.index("--width") + 1] == "640"
    assert command[command.index("--height") + 1] == "480"
    assert "--preserve-command-file" in command


def test_build_workstation_ira_command_accepts_scripted_follow_camera(tmp_path: Path):
    command_path = tmp_path / "people_command.txt"

    command = build_workstation_ira_command(
        tmp_path / "config.yaml",
        follow_camera_command_path=command_path,
        follow_distance=1.6,
        camera_height=0.45,
        target_forward_axis="-Y",
        follow_camera_mode="target-root",
        follow_frame_lag=90,
        follow_lag_ramp_frames=180,
        stationary_lock_frames=60,
        stationary_movement_epsilon=0.01,
        max_forward_turn_degrees_per_frame=2.0,
    )

    assert "--follow-camera" in command
    assert command[command.index("--follow-command-file") + 1] == str(command_path)
    assert command[command.index("--follow-distance") + 1] == "1.6"
    assert command[command.index("--camera-height") + 1] == "0.45"
    assert "--target-forward-axis=-Y" in command
    assert command[command.index("--follow-camera-mode") + 1] == "target-root"
    assert command[command.index("--follow-frame-lag") + 1] == "90"
    assert command[command.index("--follow-lag-ramp-frames") + 1] == "180"
    assert command[command.index("--stationary-lock-frames") + 1] == "60"
    assert command[command.index("--stationary-movement-epsilon") + 1] == "0.01"
    assert command[command.index("--max-forward-turn-degrees-per-frame") + 1] == "2.0"


def test_build_workstation_ira_command_can_save_usd(tmp_path: Path):
    command = build_workstation_ira_command(tmp_path / "config.yaml", save_usd=True)

    assert "--save_usd" in command


def test_build_workstation_ira_command_accepts_occluder_specs(tmp_path: Path):
    command = build_workstation_ira_command(
        tmp_path / "config.yaml",
        occluder_specs=[
            {
                "name": "panel_001",
                "position": [1.5, -0.35, 0.9],
                "scale": [0.08, 1.0, 1.8],
                "color": [0.08, 0.08, 0.08],
            }
        ],
    )

    assert "--occluder-spec" in command
    payload = command[command.index("--occluder-spec") + 1]
    assert '"panel_001"' in payload
    assert '"position": [1.5, -0.35, 0.9]' in payload


def test_build_workstation_ira_command_writes_obstacle_report_path(tmp_path: Path):
    config_path = tmp_path / "config.yaml"

    command = build_workstation_ira_command(
        config_path,
        occluder_specs=[
            {
                "name": "column_001",
                "position": [1.5, 0.0, 0.8],
                "scale": [0.18, 0.18, 0.8],
                "color": [0.08, 0.08, 0.08],
                "semantic_role": "static_occluder",
                "collision": True,
                "blocks_navigation": True,
                "footprint_margin": 0.35,
            }
        ],
    )

    assert "--obstacle-report-path" in command
    assert command[command.index("--obstacle-report-path") + 1] == str(tmp_path / "obstacle_report.json")


def test_build_workstation_ira_command_accepts_command_start_spawn(tmp_path: Path):
    command_path = tmp_path / "people_command.txt"

    command = build_workstation_ira_command(
        tmp_path / "config.yaml",
        spawn_command_path=command_path,
        spawn_from_command_start=True,
    )

    assert "--spawn-from-command-start" in command
    assert command[command.index("--spawn-command-file") + 1] == str(command_path)
