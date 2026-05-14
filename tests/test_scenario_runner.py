import json
from dataclasses import replace
from pathlib import Path

from tracking_sdg.qa import EpisodeQAReport
from tracking_sdg.scenario_runner import (
    build_episode_request,
    run_scenario_set,
    scenario_metadata,
    write_dataset_summaries,
)
from tracking_sdg.scenario_spec import load_scenario_set


def test_build_episode_request_uses_baseline_follow_camera_and_multi_person_fields():
    scenario_set = load_scenario_set(Path("configs/task_f_mvp_001.yaml"))
    episode = scenario_set.episodes[-1]

    request = build_episode_request(scenario_set, episode)

    assert request.episode_id == "two_person_cross_001"
    assert request.work_dir == scenario_set.work_root / "two_person_cross_001"
    assert request.episode_dir == scenario_set.output_root / "episodes" / "two_person_cross_001"
    assert request.render_width == 640
    assert request.render_height == 360
    assert request.simulation_length == 300
    assert request.follow_camera is True
    assert request.follow_camera_mode == "target-joint"
    assert request.target_joint == "Pelvis"
    assert request.follow_frame_lag == 0
    assert request.follow_lag_ramp_frames == 0
    assert request.stationary_lock_frames == 0
    assert request.stationary_movement_epsilon == 0.0
    assert request.character_num == 2
    assert request.target_character_name == "Character"
    assert request.distractor_character_names == ("Character_01",)
    assert [command.character_name for command in request.commands] == ["Character", "Character_01"]


def test_scenario_metadata_contains_task_f_fields():
    scenario_set = load_scenario_set(Path("configs/task_f_mvp_001.yaml"))
    episode = scenario_set.episodes[-1]

    metadata = scenario_metadata(scenario_set, episode)

    assert metadata["scenario_set_id"] == "task_f_mvp_001"
    assert metadata["scenario_type"] == "crossing_distractor"
    assert metadata["route_template"] == "two_person_cross"
    assert metadata["target_id"] == "target_000"
    assert metadata["target_character_name"] == "Character"
    assert metadata["distractor_ids"] == ["Character_01"]
    assert metadata["intended_events"] == [
        {"type": "distractor_crossing", "approx_frame_range": [110, 190]}
    ]


def test_write_dataset_summaries_writes_json_and_markdown(tmp_path: Path):
    entries = [
        {
            "episode_id": "straight_follow_001",
            "episode_dir": str(tmp_path / "episodes" / "straight_follow_001"),
            "scenario_type": "single_target_follow",
            "route_template": "straight",
            "qa_pass": True,
            "frame_count": 300,
            "target_visible_ratio": 1.0,
            "empty_frame_ratio": 0.0,
            "bbox_valid_ratio": 1.0,
            "preview_path": str(tmp_path / "episodes" / "straight_follow_001" / "preview" / "overlay.mp4"),
            "failures": [],
        }
    ]

    json_path, md_path = write_dataset_summaries(tmp_path, "task_f_mvp_001", entries)

    summary = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary["scenario_set_id"] == "task_f_mvp_001"
    assert summary["episode_count"] == 1
    assert summary["pass_count"] == 1
    assert summary["episodes"] == entries
    assert "| straight_follow_001 | PASS |" in md_path.read_text(encoding="utf-8")


def test_run_scenario_set_can_convert_existing_output_without_launching_isaac(tmp_path: Path, monkeypatch):
    scenario_set = load_scenario_set(Path("configs/task_f_mvp_001.yaml"))
    scenario_set = replace(
        scenario_set,
        output_root=tmp_path / "dataset",
        work_root=tmp_path / "work",
        episodes=scenario_set.episodes[:1],
    )
    calls = []

    def fake_run_workstation_ira_episode(request, run_isaac: bool, convert_output: bool, write_preview: bool):
        calls.append(
            {
                "episode_id": request.episode_id,
                "run_isaac": run_isaac,
                "convert_output": convert_output,
                "write_preview": write_preview,
            }
        )
        request.episode_dir.mkdir(parents=True, exist_ok=True)
        (request.episode_dir / "metadata.json").write_text(
            json.dumps({"preview_path": str(request.episode_dir / "preview" / "overlay.mp4")}),
            encoding="utf-8",
        )

    def fake_evaluate_episode(episode_dir):
        return EpisodeQAReport(
            episode_dir=str(episode_dir),
            frame_count=300,
            target_visible_ratio=1.0,
            target_initial_visible=True,
            num_distractors_visible=0,
            num_hard_negatives_visible=0,
            bbox_valid_ratio=1.0,
            min_target_hard_negative_distance_px=None,
            event_success_flag=True,
            failures=[],
            metadata_frame_count=300,
            empty_frame_ratio=0.0,
        )

    monkeypatch.setattr("tracking_sdg.scenario_runner.run_workstation_ira_episode", fake_run_workstation_ira_episode)
    monkeypatch.setattr("tracking_sdg.scenario_runner.evaluate_episode", fake_evaluate_episode)

    entries = run_scenario_set(
        scenario_set,
        run_isaac=False,
        convert_existing_output=True,
        write_preview=False,
    )

    assert calls == [
        {
            "episode_id": "straight_follow_001",
            "run_isaac": False,
            "convert_output": True,
            "write_preview": False,
        }
    ]
    assert entries[0]["qa_pass"] is True
    assert (scenario_set.output_root / "dataset_summary.json").exists()


def test_build_episode_request_carries_camera_quality_controls():
    scenario_set = load_scenario_set(Path("configs/task_h_out_of_view_quality_001.yaml"))

    request = build_episode_request(scenario_set, scenario_set.episodes[0])

    assert request.follow_frame_lag == 120
    assert request.follow_lag_ramp_frames == 180
    assert request.stationary_lock_frames == 60
    assert request.stationary_movement_epsilon == 0.01


def test_build_episode_request_carries_occluders():
    scenario_set = load_scenario_set(Path("configs/task_h_partial_occlusion_short_001.yaml"))

    request = build_episode_request(scenario_set, scenario_set.episodes[0])

    assert request.occluders[0]["name"] == "panel_001"
    assert request.occluders[0]["position"] == [1.5, -0.35, 0.9]
    assert request.occluders[0]["semantic_role"] == "visual_occluder"
    assert request.occluders[0]["collision"] is False
    assert request.occluders[0]["blocks_navigation"] is False
    assert request.occluders[0]["footprint_margin"] == 0.0
