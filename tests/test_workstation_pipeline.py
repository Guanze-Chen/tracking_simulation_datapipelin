import json
from pathlib import Path

from PIL import Image

from tracking_sdg.official_people import PeopleGoToCommand
from tracking_sdg.workstation_pipeline import WorkstationIraEpisodeRequest, run_workstation_ira_episode


def test_run_workstation_ira_episode_dry_run_writes_config_without_conversion(tmp_path: Path):
    request = WorkstationIraEpisodeRequest(
        episode_id="ep_dry",
        work_dir=tmp_path / "work",
        episode_dir=tmp_path / "episode",
        commands=[PeopleGoToCommand("Character_01", [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])],
        simulation_length=60,
    )

    result = run_workstation_ira_episode(request, run_isaac=False, convert_output=False, write_preview=False)

    assert result.config_path == tmp_path / "work" / "config.yaml"
    assert result.command[:2] == ["/data/cgz/isaacsim/python.sh", "/data/cgz/tracking_sdg/scripts/sdg_scheduler_profiled.py"]
    assert result.command[result.command.index("--width") + 1] == "1280"
    assert result.command[result.command.index("--height") + 1] == "720"
    assert "--spawn-from-command-start" in result.command
    assert result.command[result.command.index("--spawn-command-file") + 1] == str(tmp_path / "work" / "people_route_command.txt")
    assert result.metadata is None
    assert (tmp_path / "work" / "people_command.txt").exists()
    assert (tmp_path / "work" / "people_route_command.txt").exists()
    assert not (tmp_path / "episode" / "metadata.json").exists()


def test_run_workstation_ira_episode_can_enable_scripted_follow_camera(tmp_path: Path):
    request = WorkstationIraEpisodeRequest(
        episode_id="ep_follow",
        work_dir=tmp_path / "work",
        episode_dir=tmp_path / "episode",
        commands=[PeopleGoToCommand("Character_01", [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0)])],
        follow_camera=True,
        follow_distance=1.6,
        camera_height=0.45,
        follow_frame_lag=90,
    )

    result = run_workstation_ira_episode(request, run_isaac=False, convert_output=False, write_preview=False)

    assert "--follow-camera" in result.command
    assert result.command[result.command.index("--follow-command-file") + 1] == str(tmp_path / "work" / "people_route_command.txt")
    assert result.command[result.command.index("--follow-distance") + 1] == "1.6"
    assert result.command[result.command.index("--camera-height") + 1] == "0.45"
    assert result.command[result.command.index("--follow-frame-lag") + 1] == "90"


def test_run_workstation_ira_episode_sets_character_num_from_commands(tmp_path: Path):
    request = WorkstationIraEpisodeRequest(
        episode_id="ep_two_people",
        work_dir=tmp_path / "work",
        episode_dir=tmp_path / "episode",
        commands=[
            PeopleGoToCommand("Character_01", [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0)]),
            PeopleGoToCommand("Character_02", [(1.0, -1.0, 0.0), (1.0, 1.0, 0.0)]),
        ],
    )

    result = run_workstation_ira_episode(request, run_isaac=False, convert_output=False, write_preview=False)

    assert result.config_path.read_text(encoding="utf-8").count("num: 2") == 1


def test_run_workstation_ira_episode_converts_existing_raw_output(tmp_path: Path):
    raw = tmp_path / "work" / "output" / "_World_Cameras_Camera"
    (raw / "rgb").mkdir(parents=True)
    (raw / "camera_params").mkdir()
    (raw / "object_detection").mkdir()
    Image.new("RGB", (640, 480), color=(0, 0, 0)).save(raw / "rgb" / "rgb_00000.png")
    (raw / "camera_params" / "camera_params_00000.json").write_text(
        json.dumps({"renderProductResolution": [640, 480]}),
        encoding="utf-8",
    )
    (raw / "object_detection" / "object_detection_00000.json").write_text(
        json.dumps(
            {
                "agents": {
                    "/World/Characters/Character": {
                        "label": {"id": "person_asset"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 160,
                                "y_min": 120,
                                "x_max": 320,
                                "y_max": 360,
                            }
                        },
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    request = WorkstationIraEpisodeRequest(
        episode_id="ep_convert",
        work_dir=tmp_path / "work",
        episode_dir=tmp_path / "episode",
        commands=[PeopleGoToCommand("Character_01", [(0.0, 0.0, 0.0)])],
        simulation_length=1,
    )

    result = run_workstation_ira_episode(request, run_isaac=False, convert_output=True, write_preview=False)

    assert result.metadata is not None
    assert result.metadata["frame_count"] == 1
    assert result.metadata["boxes"] == 1
    assert result.metadata["width"] == 640
    assert result.metadata["height"] == 480
    assert result.metadata["requested_camera_profile"] == {
        "name": "realsense_d435i_rgb",
        "width": 1280,
        "height": 720,
        "fps": 30,
    }
    assert (tmp_path / "episode" / "labels" / "000000.txt").read_text(encoding="utf-8") == (
        "0 0.375000 0.500000 0.250000 0.500000\n"
    )
