"""Scenario-set configuration for Workstation IRA Task F runs."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from tracking_sdg.obstacle_geometry import ObstacleFootprint, route_violations


Waypoint3D = tuple[float, float, float]


@dataclass(frozen=True)
class RenderSpec:
    width: int
    height: int
    fps: int
    simulation_length: int
    seed: int = 123456


@dataclass(frozen=True)
class FollowCameraSpec:
    enabled: bool = True
    mode: str = "target-joint"
    target_joint: str = "Pelvis"
    follow_distance: float = 1.6
    camera_height: float = 0.45
    look_at_height: float = 1.2
    side_offset: float = 0.0
    target_forward_axis: str = "-Y"
    follow_frame_lag: int = 0
    follow_lag_ramp_frames: int = 0
    stationary_lock_frames: int = 0
    stationary_movement_epsilon: float = 0.0
    max_forward_turn_degrees_per_frame: float = 180.0


@dataclass(frozen=True)
class IntendedEventSpec:
    type: str
    approx_frame_range: tuple[int, int] | None = None


@dataclass(frozen=True)
class OccluderSpec:
    name: str
    position: Waypoint3D
    scale: Waypoint3D
    color: tuple[float, float, float] = (0.1, 0.1, 0.1)
    semantic_role: str = "visual_occluder"
    collision: bool = False
    blocks_navigation: bool = False
    footprint_margin: float = 0.0


@dataclass(frozen=True)
class DistractorSpec:
    character_name: str
    waypoints: tuple[Waypoint3D, ...]
    final_yaw_deg: float | None = None


@dataclass(frozen=True)
class EpisodeSpec:
    episode_id: str
    scenario_type: str
    route_template: str
    target_character_name: str
    target_waypoints: tuple[Waypoint3D, ...]
    final_yaw_deg: float | None = None
    distractors: tuple[DistractorSpec, ...] = field(default_factory=tuple)
    occluders: tuple[OccluderSpec, ...] = field(default_factory=tuple)
    intended_events: tuple[IntendedEventSpec, ...] = field(default_factory=tuple)

    @property
    def character_num(self) -> int:
        return 1 + len(self.distractors)

    @property
    def distractor_ids(self) -> list[str]:
        return [distractor.character_name for distractor in self.distractors]


@dataclass(frozen=True)
class ScenarioSetSpec:
    scenario_set_id: str
    output_root: Path
    work_root: Path
    render: RenderSpec
    follow_camera: FollowCameraSpec
    episodes: tuple[EpisodeSpec, ...]


def load_scenario_set(path: Path | str) -> ScenarioSetSpec:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as file:
        payload = yaml.safe_load(file) or {}
    if not isinstance(payload, dict):
        raise ValueError(f"scenario set config must be a mapping, got {type(payload).__name__}")

    scenario_set = ScenarioSetSpec(
        scenario_set_id=_required_str(payload, "scenario_set_id"),
        output_root=Path(_required_str(payload, "output_root")),
        work_root=Path(_required_str(payload, "work_root")),
        render=_parse_render(_required_mapping(payload, "render")),
        follow_camera=_parse_follow_camera(payload.get("follow_camera") or {}),
        episodes=tuple(_parse_episode(item) for item in _required_list(payload, "episodes")),
    )
    if not scenario_set.episodes:
        raise ValueError("at least one episode is required")
    _validate_unique_episode_ids(scenario_set.episodes)
    return scenario_set


def _parse_render(payload: dict[str, Any]) -> RenderSpec:
    return RenderSpec(
        width=_required_int(payload, "width"),
        height=_required_int(payload, "height"),
        fps=_required_int(payload, "fps"),
        simulation_length=_required_int(payload, "simulation_length"),
        seed=int(payload.get("seed", 123456)),
    )


def _parse_follow_camera(payload: dict[str, Any]) -> FollowCameraSpec:
    if not isinstance(payload, dict):
        raise ValueError("follow_camera must be a mapping")
    return FollowCameraSpec(
        enabled=bool(payload.get("enabled", True)),
        mode=str(payload.get("mode", "target-joint")),
        target_joint=str(payload.get("target_joint", "Pelvis")),
        follow_distance=float(payload.get("follow_distance", 1.6)),
        camera_height=float(payload.get("camera_height", 0.45)),
        look_at_height=float(payload.get("look_at_height", 1.2)),
        side_offset=float(payload.get("side_offset", 0.0)),
        target_forward_axis=str(payload.get("target_forward_axis", "-Y")),
        follow_frame_lag=int(payload.get("follow_frame_lag", 0)),
        follow_lag_ramp_frames=int(payload.get("follow_lag_ramp_frames", 0)),
        stationary_lock_frames=int(payload.get("stationary_lock_frames", 0)),
        stationary_movement_epsilon=float(payload.get("stationary_movement_epsilon", 0.0)),
        max_forward_turn_degrees_per_frame=float(payload.get("max_forward_turn_degrees_per_frame", 180.0)),
    )


def _parse_episode(payload: Any) -> EpisodeSpec:
    if not isinstance(payload, dict):
        raise ValueError("each episode must be a mapping")
    episode = EpisodeSpec(
        episode_id=_required_str(payload, "episode_id"),
        scenario_type=_required_str(payload, "scenario_type"),
        route_template=_required_str(payload, "route_template"),
        target_character_name=_required_str(payload, "target_character_name"),
        target_waypoints=_parse_waypoints(_required_list(payload, "target_waypoints"), "target_waypoints"),
        final_yaw_deg=_optional_float(payload.get("final_yaw_deg")),
        distractors=tuple(_parse_distractor(item) for item in payload.get("distractors", []) or []),
        occluders=tuple(_parse_occluder(item) for item in payload.get("occluders", []) or []),
        intended_events=tuple(_parse_intended_event(item) for item in payload.get("intended_events", []) or []),
    )
    if len(episode.target_waypoints) < 2:
        raise ValueError(f"episode {episode.episode_id} requires at least two target waypoints")
    _validate_distractors(episode)
    _validate_occluder_route_clearance(episode)
    return episode


def _parse_distractor(payload: Any) -> DistractorSpec:
    if not isinstance(payload, dict):
        raise ValueError("each distractor must be a mapping")
    distractor = DistractorSpec(
        character_name=_required_str(payload, "character_name"),
        waypoints=_parse_waypoints(_required_list(payload, "waypoints"), "distractor.waypoints"),
        final_yaw_deg=_optional_float(payload.get("final_yaw_deg")),
    )
    if len(distractor.waypoints) < 2:
        raise ValueError(f"distractor {distractor.character_name} requires at least two waypoints")
    return distractor


def _parse_intended_event(payload: Any) -> IntendedEventSpec:
    if not isinstance(payload, dict):
        raise ValueError("each intended event must be a mapping")
    frame_range = payload.get("approx_frame_range")
    parsed_range: tuple[int, int] | None = None
    if frame_range is not None:
        if not isinstance(frame_range, list) or len(frame_range) != 2:
            raise ValueError("intended event approx_frame_range must be [start, end]")
        parsed_range = (int(frame_range[0]), int(frame_range[1]))
        if parsed_range[1] < parsed_range[0]:
            raise ValueError("intended event approx_frame_range end must be >= start")
    return IntendedEventSpec(type=_required_str(payload, "type"), approx_frame_range=parsed_range)


def _parse_occluder(payload: Any) -> OccluderSpec:
    if not isinstance(payload, dict):
        raise ValueError("each occluder must be a mapping")
    color = payload.get("color", [0.1, 0.1, 0.1])
    semantic_role = str(payload.get("semantic_role", "visual_occluder"))
    physical_default = semantic_role == "static_occluder"
    blocks_navigation = bool(payload.get("blocks_navigation", physical_default))
    return OccluderSpec(
        name=_required_str(payload, "name"),
        position=_parse_single_vec3(_required_list(payload, "position"), "occluder.position"),
        scale=_parse_single_vec3(_required_list(payload, "scale"), "occluder.scale"),
        color=_parse_single_vec3(color, "occluder.color"),
        semantic_role=semantic_role,
        collision=bool(payload.get("collision", physical_default)),
        blocks_navigation=blocks_navigation,
        footprint_margin=float(payload.get("footprint_margin", 0.35 if blocks_navigation else 0.0)),
    )


def _parse_waypoints(values: list[Any], field_name: str) -> tuple[Waypoint3D, ...]:
    waypoints: list[Waypoint3D] = []
    for value in values:
        if not isinstance(value, list) or len(value) != 3:
            raise ValueError(f"{field_name} entries must be [x, y, z]")
        waypoints.append((float(value[0]), float(value[1]), float(value[2])))
    return tuple(waypoints)


def _parse_single_vec3(value: list[Any], field_name: str) -> Waypoint3D:
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{field_name} must be [x, y, z]")
    return (float(value[0]), float(value[1]), float(value[2]))


def _validate_distractors(episode: EpisodeSpec) -> None:
    names = [distractor.character_name for distractor in episode.distractors]
    if episode.target_character_name in names:
        raise ValueError(f"episode {episode.episode_id} distractor cannot equal target character name")
    if len(set(names)) != len(names):
        raise ValueError(f"episode {episode.episode_id} has duplicate distractor character names")


def _validate_occluder_route_clearance(episode: EpisodeSpec) -> None:
    obstacles = [
        ObstacleFootprint(
            name=occluder.name,
            position=occluder.position,
            scale=occluder.scale,
            margin=occluder.footprint_margin,
        )
        for occluder in episode.occluders
        if occluder.blocks_navigation
    ]
    if not obstacles:
        return

    violations = route_violations(
        character_name=episode.target_character_name,
        waypoints=episode.target_waypoints,
        obstacles=obstacles,
    )
    for distractor in episode.distractors:
        violations.extend(
            route_violations(
                character_name=distractor.character_name,
                waypoints=distractor.waypoints,
                obstacles=obstacles,
            )
        )
    if violations:
        first = violations[0]
        raise ValueError(
            f"episode {episode.episode_id} route segment intersects blocking occluder "
            f"{first.obstacle_name} for {first.character_name} segment {first.segment_index}"
        )


def _validate_unique_episode_ids(episodes: tuple[EpisodeSpec, ...]) -> None:
    ids = [episode.episode_id for episode in episodes]
    if len(set(ids)) != len(ids):
        raise ValueError("scenario set has duplicate episode ids")


def _required_mapping(payload: dict[str, Any], key: str) -> dict[str, Any]:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"{key} is required and must be a mapping")
    return value


def _required_list(payload: dict[str, Any], key: str) -> list[Any]:
    value = payload.get(key)
    if not isinstance(value, list):
        raise ValueError(f"{key} is required and must be a list")
    return value


def _required_str(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{key} is required")
    return value


def _required_int(payload: dict[str, Any], key: str) -> int:
    if key not in payload:
        raise ValueError(f"{key} is required")
    value = int(payload[key])
    if value <= 0:
        raise ValueError(f"{key} must be positive")
    return value


def _optional_float(value: Any) -> float | None:
    return None if value is None else float(value)
