from pathlib import Path

import pytest

from tracking_sdg.scenario_spec import load_scenario_set


def test_load_task_f_mvp_config_has_required_episodes():
    scenario_set = load_scenario_set(Path("configs/task_f_mvp_001.yaml"))

    assert scenario_set.scenario_set_id == "task_f_mvp_001"
    assert scenario_set.output_root == Path("/data/cgz/tracking_sdg/datasets/task_f_mvp_001")
    assert scenario_set.work_root == Path("/data/cgz/tracking_sdg/tmp/task_f_mvp_001")
    assert scenario_set.render.width == 640
    assert scenario_set.render.height == 360
    assert scenario_set.render.fps == 30
    assert scenario_set.render.simulation_length == 300
    assert scenario_set.follow_camera.enabled is True
    assert scenario_set.follow_camera.mode == "target-joint"
    assert scenario_set.follow_camera.target_joint == "Pelvis"
    assert scenario_set.follow_camera.follow_frame_lag == 0

    episode_ids = [episode.episode_id for episode in scenario_set.episodes]
    assert episode_ids == [
        "straight_follow_001",
        "l_turn_001",
        "u_turn_001",
        "two_person_cross_001",
    ]
    crossing = scenario_set.episodes[-1]
    assert crossing.character_num == 2
    assert crossing.distractors[0].character_name == "Character_02"
    assert crossing.intended_events[0].type == "distractor_crossing"
    assert crossing.intended_events[0].approx_frame_range == (110, 190)


def test_load_scenario_set_rejects_duplicate_distractor_names(tmp_path: Path):
    config = tmp_path / "bad.yaml"
    config.write_text(
        """
scenario_set_id: bad_set
output_root: /tmp/out
work_root: /tmp/work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 60
follow_camera:
  enabled: true
episodes:
  - episode_id: bad_episode
    scenario_type: crossing_distractor
    route_template: two_person_cross
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [1, 0, 0]
    distractors:
      - character_name: Character_02
        waypoints:
          - [0, 1, 0]
          - [1, 1, 0]
      - character_name: Character_02
        waypoints:
          - [0, -1, 0]
          - [1, -1, 0]
""",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="duplicate distractor"):
        load_scenario_set(config)


def test_load_scenario_set_rejects_static_target_route(tmp_path: Path):
    config = tmp_path / "bad.yaml"
    config.write_text(
        """
scenario_set_id: bad_set
output_root: /tmp/out
work_root: /tmp/work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 60
follow_camera:
  enabled: true
episodes:
  - episode_id: bad_episode
    scenario_type: single_target_follow
    route_template: straight
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
""",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="at least two target waypoints"):
        load_scenario_set(config)


def test_load_scenario_set_accepts_follow_frame_lag(tmp_path: Path):
    config = tmp_path / "lag.yaml"
    config.write_text(
        """
scenario_set_id: lag_set
output_root: /tmp/out
work_root: /tmp/work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 60
follow_camera:
  enabled: true
  follow_frame_lag: 90
episodes:
  - episode_id: lag_episode
    scenario_type: corner_disappear_probe
    route_template: occlusion_turn_probe
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [1, 0, 0]
""",
        encoding="utf-8",
    )

    scenario_set = load_scenario_set(config)

    assert scenario_set.follow_camera.follow_frame_lag == 90


def test_load_scenario_set_accepts_camera_quality_controls(tmp_path: Path):
    config = tmp_path / "camera_quality.yaml"
    config.write_text(
        """
scenario_set_id: camera_quality_set
output_root: /tmp/out
work_root: /tmp/work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 60
follow_camera:
  enabled: true
  follow_frame_lag: 120
  follow_lag_ramp_frames: 180
  stationary_lock_frames: 45
  stationary_movement_epsilon: 0.01
  max_forward_turn_degrees_per_frame: 2.0
episodes:
  - episode_id: quality_episode
    scenario_type: out_of_view_long
    route_template: occlusion_turn_probe
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [1, 0, 0]
""",
        encoding="utf-8",
    )

    scenario_set = load_scenario_set(config)

    assert scenario_set.follow_camera.follow_frame_lag == 120
    assert scenario_set.follow_camera.follow_lag_ramp_frames == 180
    assert scenario_set.follow_camera.stationary_lock_frames == 45
    assert scenario_set.follow_camera.stationary_movement_epsilon == 0.01
    assert scenario_set.follow_camera.max_forward_turn_degrees_per_frame == 2.0


def test_parse_episode_occluders(tmp_path: Path):
    config = tmp_path / "occluder.yaml"
    config.write_text(
        """
scenario_set_id: occluder_parse_test
output_root: /tmp/occluder_parse_test
work_root: /tmp/occluder_parse_test_work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 120
follow_camera:
  enabled: true
episodes:
  - episode_id: occlusion_short_001
    scenario_type: partial_occlusion_short
    route_template: straight
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [3, 0, 0]
    occluders:
      - name: panel_001
        position: [1.5, -0.35, 0.9]
        scale: [0.08, 1.0, 1.8]
        color: [0.08, 0.08, 0.08]
    intended_events:
      - type: partial_occlusion
        approx_frame_range: [50, 90]
""",
        encoding="utf-8",
    )

    scenario_set = load_scenario_set(config)
    occluder = scenario_set.episodes[0].occluders[0]

    assert occluder.name == "panel_001"
    assert occluder.position == (1.5, -0.35, 0.9)
    assert occluder.scale == (0.08, 1.0, 1.8)
    assert occluder.color == (0.08, 0.08, 0.08)


def test_parse_episode_occluders_accepts_physical_fields(tmp_path: Path):
    config = tmp_path / "physical_occluder.yaml"
    config.write_text(
        """
scenario_set_id: physical_occluder_parse_test
output_root: /tmp/physical_occluder_parse_test
work_root: /tmp/physical_occluder_parse_test_work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 120
follow_camera:
  enabled: true
episodes:
  - episode_id: static_obstacle_probe_001
    scenario_type: static_obstacle_probe
    route_template: straight
    target_character_name: Character
    target_waypoints:
      - [0.0, 1.0, 0.0]
      - [3.0, 1.0, 0.0]
    occluders:
      - name: column_001
        position: [1.5, 0.0, 0.8]
        scale: [0.18, 0.18, 0.8]
        color: [0.08, 0.08, 0.08]
        semantic_role: static_occluder
        collision: true
        blocks_navigation: true
        footprint_margin: 0.35
""",
        encoding="utf-8",
    )

    scenario_set = load_scenario_set(config)
    occluder = scenario_set.episodes[0].occluders[0]

    assert occluder.semantic_role == "static_occluder"
    assert occluder.collision is True
    assert occluder.blocks_navigation is True
    assert occluder.footprint_margin == 0.35


def test_load_scenario_set_rejects_route_through_blocking_occluder(tmp_path: Path):
    config = tmp_path / "bad_static_obstacle.yaml"
    config.write_text(
        """
scenario_set_id: bad_static_obstacle
output_root: /tmp/bad_static_obstacle
work_root: /tmp/bad_static_obstacle_work
render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 120
follow_camera:
  enabled: true
episodes:
  - episode_id: bad_static_obstacle_001
    scenario_type: static_obstacle_probe
    route_template: straight
    target_character_name: Character
    target_waypoints:
      - [0.0, 0.0, 0.0]
      - [3.0, 0.0, 0.0]
    occluders:
      - name: column_001
        position: [1.5, 0.0, 0.8]
        scale: [0.18, 0.18, 0.8]
        semantic_role: static_occluder
        blocks_navigation: true
        footprint_margin: 0.35
""",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="route segment intersects blocking occluder"):
        load_scenario_set(config)


def test_load_task_h_out_of_view_long_config():
    scenario_set = load_scenario_set(Path("configs/task_h_out_of_view_long_001.yaml"))

    assert scenario_set.scenario_set_id == "task_h_out_of_view_long_001"
    assert scenario_set.render.simulation_length >= 600
    assert scenario_set.follow_camera.follow_frame_lag >= 120
    assert len(scenario_set.episodes) == 1
    episode = scenario_set.episodes[0]
    assert episode.scenario_type == "out_of_view_long"
    assert episode.route_template == "occlusion_turn_probe"
    assert len(episode.target_waypoints) >= 6
    assert episode.intended_events[0].type == "out_of_view"


def test_load_task_h_out_of_view_quality_config():
    scenario_set = load_scenario_set(Path("configs/task_h_out_of_view_quality_001.yaml"))

    assert scenario_set.scenario_set_id == "task_h_out_of_view_quality_001"
    assert scenario_set.render.simulation_length == 720
    assert scenario_set.follow_camera.follow_frame_lag == 120
    assert scenario_set.follow_camera.follow_lag_ramp_frames == 180
    assert scenario_set.follow_camera.stationary_lock_frames == 60
    assert len(scenario_set.episodes[0].target_waypoints) >= 10


def test_load_task_k_static_obstacle_probe_config():
    scenario_set = load_scenario_set(Path("configs/task_k_static_obstacle_probe_001.yaml"))

    assert scenario_set.scenario_set_id == "task_k_static_obstacle_probe_001"
    assert len(scenario_set.episodes) == 1
    episode = scenario_set.episodes[0]
    assert episode.scenario_type == "static_obstacle_probe"
    assert episode.intended_events[0].type == "static_occlusion"
    assert episode.occluders[0].semantic_role == "static_occluder"
    assert episode.occluders[0].collision is True
    assert episode.occluders[0].blocks_navigation is True


def test_load_task_k_static_obstacle_probe_002_config():
    scenario_set = load_scenario_set(Path("configs/task_k_static_obstacle_probe_002.yaml"))

    assert scenario_set.scenario_set_id == "task_k_static_obstacle_probe_002"
    assert scenario_set.follow_camera.side_offset == -1.1
    episode = scenario_set.episodes[0]
    assert episode.scenario_type == "static_obstacle_probe"
    assert episode.intended_events[0].type == "static_occlusion"
    assert episode.occluders[0].name == "wall_column_001"
    assert episode.occluders[0].semantic_role == "static_occluder"
    assert episode.occluders[0].collision is True
    assert episode.occluders[0].blocks_navigation is True
    assert episode.occluders[0].footprint_margin == 0.25
