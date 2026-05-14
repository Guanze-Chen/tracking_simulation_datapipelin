"""Deterministic People command builders for Workstation IRA scenarios."""

from __future__ import annotations

from tracking_sdg.official_people import PeopleGoToCommand
from tracking_sdg.scenario_spec import EpisodeSpec


SUPPORTED_ROUTE_TEMPLATES = {
    "straight",
    "l_turn",
    "u_turn",
    "two_person_cross",
    "occlusion_turn_probe",
}


def agent_sdg_character_name(index: int) -> str:
    if index < 0:
        raise ValueError("character index must be non-negative")
    return "Character" if index == 0 else f"Character_{index:02d}"


def build_people_commands(episode: EpisodeSpec) -> list[PeopleGoToCommand]:
    """Build People GoTo commands with the target command first."""
    if episode.route_template not in SUPPORTED_ROUTE_TEMPLATES:
        raise ValueError(f"unknown route_template: {episode.route_template}")

    commands = [
        PeopleGoToCommand(
            character_name=agent_sdg_character_name(0),
            waypoints=episode.target_waypoints,
            final_yaw_deg=episode.final_yaw_deg,
        )
    ]
    for index, distractor in enumerate(episode.distractors, start=1):
        commands.append(
            PeopleGoToCommand(
                character_name=agent_sdg_character_name(index),
                waypoints=distractor.waypoints,
                final_yaw_deg=distractor.final_yaw_deg,
            )
        )
    return commands
