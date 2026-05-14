from pathlib import Path

import pytest

from tracking_sdg.route_templates import build_people_commands
from tracking_sdg.scenario_spec import load_scenario_set


def _episode(episode_id: str):
    scenario_set = load_scenario_set(Path("configs/task_f_mvp_001.yaml"))
    for episode in scenario_set.episodes:
        if episode.episode_id == episode_id:
            return episode
    raise AssertionError(f"missing episode {episode_id}")


@pytest.mark.parametrize(
    ("episode_id", "route_template"),
    [
        ("straight_follow_001", "straight"),
        ("l_turn_001", "l_turn"),
        ("u_turn_001", "u_turn"),
    ],
)
def test_single_target_templates_emit_target_command_first(episode_id: str, route_template: str):
    episode = _episode(episode_id)

    commands = build_people_commands(episode)

    assert episode.route_template == route_template
    assert len(commands) == 1
    assert commands[0].character_name == "Character"
    assert commands[0].waypoints == episode.target_waypoints


def test_two_person_cross_emits_target_then_distractor_commands():
    episode = _episode("two_person_cross_001")

    commands = build_people_commands(episode)

    assert len(commands) == 2
    assert commands[0].character_name == "Character"
    assert commands[0].waypoints == episode.target_waypoints
    assert commands[1].character_name == "Character_01"
    assert commands[1].waypoints == episode.distractors[0].waypoints


def test_build_people_commands_rejects_unknown_template(tmp_path: Path):
    config = tmp_path / "unknown.yaml"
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
    route_template: unknown_template
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [1, 0, 0]
""",
        encoding="utf-8",
    )
    episode = load_scenario_set(config).episodes[0]

    with pytest.raises(ValueError, match="unknown route_template"):
        build_people_commands(episode)
