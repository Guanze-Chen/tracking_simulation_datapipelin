"""Scripted low-mounted follow camera helpers for Workstation IRA."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from tracking_sdg.official_people import PeopleGoToCommand, Waypoint3D

TargetFrame2D = tuple[tuple[float, float], tuple[float, float]]


@dataclass(frozen=True)
class ScriptedFollowCameraConfig:
    follow_distance: float = 1.6
    camera_height: float = 0.45
    look_at_height: float = 1.2
    focal_length: float = 924.0
    side_offset: float = 0.0


@dataclass(frozen=True)
class StationaryCameraLockState:
    last_target_xy: tuple[float, float] | None = None
    stationary_frames: int = 0
    locked_camera_state: dict[str, float] | None = None


def parse_axis_vector(value: str) -> tuple[float, float, float]:
    normalized = value.strip().upper()
    vectors = {
        "+X": (1.0, 0.0, 0.0),
        "X": (1.0, 0.0, 0.0),
        "-X": (-1.0, 0.0, 0.0),
        "+Y": (0.0, 1.0, 0.0),
        "Y": (0.0, 1.0, 0.0),
        "-Y": (0.0, -1.0, 0.0),
    }
    if normalized not in vectors:
        raise ValueError("target forward axis must be one of +X, -X, +Y, -Y")
    return vectors[normalized]


def parse_first_goto_command(path: Path | str) -> PeopleGoToCommand:
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if not parts:
            continue
        if len(parts) < 6 or parts[1] != "GoTo":
            raise ValueError(f"unsupported people command: {line}")
        numeric = parts[2:-1]
        if len(numeric) % 3 != 0:
            raise ValueError(f"GoTo command must contain xyz waypoint triples: {line}")
        waypoints = [
            (float(numeric[index]), float(numeric[index + 1]), float(numeric[index + 2]))
            for index in range(0, len(numeric), 3)
        ]
        return PeopleGoToCommand(character_name=parts[0], waypoints=waypoints)
    raise ValueError(f"no GoTo command found in {path}")


def _segment_lengths(waypoints: Sequence[Waypoint3D]) -> list[float]:
    return [
        math.hypot(waypoints[index + 1][0] - waypoints[index][0], waypoints[index + 1][1] - waypoints[index][1])
        for index in range(len(waypoints) - 1)
    ]


def _target_xy_yaw(waypoints: Sequence[Waypoint3D], frame: int, total_frames: int) -> tuple[float, float, float]:
    if len(waypoints) == 1:
        return waypoints[0][0], waypoints[0][1], 0.0

    lengths = _segment_lengths(waypoints)
    total_length = sum(lengths)
    if total_length <= 1e-6:
        return waypoints[0][0], waypoints[0][1], 0.0

    progress = min(1.0, max(0.0, frame / max(1, total_frames - 1)))
    distance = progress * total_length
    for index, segment_length in enumerate(lengths):
        start = waypoints[index]
        end = waypoints[index + 1]
        if distance <= segment_length or index == len(lengths) - 1:
            alpha = 0.0 if segment_length <= 1e-6 else distance / segment_length
            x = start[0] + (end[0] - start[0]) * alpha
            y = start[1] + (end[1] - start[1]) * alpha
            yaw = math.atan2(end[1] - start[1], end[0] - start[0])
            return x, y, yaw
        distance -= segment_length
    raise RuntimeError("unreachable waypoint interpolation state")


def effective_frame_lag(frame_index: int, target_lag: int, ramp_frames: int = 0) -> int:
    if frame_index < 0:
        raise ValueError("frame_index must be non-negative")
    if target_lag < 0:
        raise ValueError("target_lag must be non-negative")
    if ramp_frames < 0:
        raise ValueError("ramp_frames must be non-negative")
    if ramp_frames == 0:
        return target_lag
    ramp_ratio = min(1.0, frame_index / max(1, ramp_frames))
    return int(round(target_lag * ramp_ratio))


def select_lagged_target_frame(
    history: Sequence[TargetFrame2D],
    frame_lag: int,
    lag_ramp_frames: int = 0,
) -> TargetFrame2D:
    if frame_lag < 0:
        raise ValueError("frame_lag must be non-negative")
    if not history:
        raise ValueError("history must contain at least one target frame")
    lag = effective_frame_lag(
        frame_index=len(history) - 1,
        target_lag=frame_lag,
        ramp_frames=lag_ramp_frames,
    )
    index = max(0, len(history) - 1 - lag)
    return history[index]


def apply_stationary_camera_lock(
    target_xy: tuple[float, float],
    camera_state: dict[str, float],
    lock_state: StationaryCameraLockState,
    lock_frames: int,
    movement_epsilon: float,
) -> tuple[dict[str, float], StationaryCameraLockState]:
    if lock_frames <= 0:
        return camera_state, StationaryCameraLockState(last_target_xy=target_xy)
    if movement_epsilon < 0.0:
        raise ValueError("movement_epsilon must be non-negative")

    if lock_state.last_target_xy is None:
        return camera_state, StationaryCameraLockState(last_target_xy=target_xy)

    delta = math.hypot(target_xy[0] - lock_state.last_target_xy[0], target_xy[1] - lock_state.last_target_xy[1])
    if delta > movement_epsilon:
        return camera_state, StationaryCameraLockState(last_target_xy=target_xy)

    stationary_frames = lock_state.stationary_frames + 1
    locked_camera_state = lock_state.locked_camera_state
    if stationary_frames >= lock_frames:
        locked_camera_state = locked_camera_state or dict(camera_state)
        return locked_camera_state, StationaryCameraLockState(
            last_target_xy=target_xy,
            stationary_frames=stationary_frames,
            locked_camera_state=locked_camera_state,
        )

    return camera_state, StationaryCameraLockState(
        last_target_xy=target_xy,
        stationary_frames=stationary_frames,
        locked_camera_state=None,
    )


def camera_state_for_frame(
    waypoints: Sequence[Waypoint3D],
    frame: int,
    total_frames: int,
    config: ScriptedFollowCameraConfig = ScriptedFollowCameraConfig(),
) -> dict[str, float]:
    target_x, target_y, target_yaw = _target_xy_yaw(waypoints, frame=frame, total_frames=total_frames)
    eye_x = target_x - config.follow_distance * math.cos(target_yaw)
    eye_y = target_y - config.follow_distance * math.sin(target_yaw)
    horizontal_distance = max(1e-6, math.hypot(target_x - eye_x, target_y - eye_y))
    pitch_deg = math.degrees(math.atan2(config.look_at_height - config.camera_height, horizontal_distance))
    return {
        "x": eye_x,
        "y": eye_y,
        "height": config.camera_height,
        "look_at_x": target_x,
        "look_at_y": target_y,
        "look_at_height": config.look_at_height,
        "yaw": math.degrees(target_yaw),
        "pitch": pitch_deg,
        "focal_length": config.focal_length,
    }


def camera_state_from_target(
    target_xy: tuple[float, float],
    target_yaw: float,
    config: ScriptedFollowCameraConfig = ScriptedFollowCameraConfig(),
) -> dict[str, float]:
    target_x, target_y = target_xy
    eye_x = target_x - config.follow_distance * math.cos(target_yaw)
    eye_y = target_y - config.follow_distance * math.sin(target_yaw)
    horizontal_distance = max(1e-6, math.hypot(target_x - eye_x, target_y - eye_y))
    pitch_deg = math.degrees(math.atan2(config.look_at_height - config.camera_height, horizontal_distance))
    return {
        "x": eye_x,
        "y": eye_y,
        "height": config.camera_height,
        "look_at_x": target_x,
        "look_at_y": target_y,
        "look_at_height": config.look_at_height,
        "yaw": math.degrees(target_yaw),
        "pitch": pitch_deg,
        "focal_length": config.focal_length,
    }


def camera_state_from_target_frame(
    target_xy: tuple[float, float],
    forward_xy: tuple[float, float],
    config: ScriptedFollowCameraConfig = ScriptedFollowCameraConfig(),
) -> dict[str, float]:
    target_x, target_y = target_xy
    forward_x, forward_y = forward_xy
    norm = math.hypot(forward_x, forward_y)
    if norm <= 1e-6:
        raise ValueError("forward_xy must be non-zero")

    forward_x /= norm
    forward_y /= norm
    left_x = -forward_y
    left_y = forward_x

    eye_x = target_x - config.follow_distance * forward_x + config.side_offset * left_x
    eye_y = target_y - config.follow_distance * forward_y + config.side_offset * left_y
    return {
        "x": eye_x,
        "y": eye_y,
        "height": config.camera_height,
        "look_at_x": target_x,
        "look_at_y": target_y,
        "look_at_height": config.look_at_height,
        "focal_length": config.focal_length,
    }


def update_forward_from_motion(
    previous_forward_xy: tuple[float, float],
    previous_target_xy: tuple[float, float],
    current_target_xy: tuple[float, float],
    movement_epsilon: float,
    max_turn_degrees: float | None = None,
) -> tuple[float, float]:
    if movement_epsilon < 0.0:
        raise ValueError("movement_epsilon must be non-negative")
    if max_turn_degrees is not None and max_turn_degrees < 0.0:
        raise ValueError("max_turn_degrees must be non-negative")

    delta_x = current_target_xy[0] - previous_target_xy[0]
    delta_y = current_target_xy[1] - previous_target_xy[1]
    delta_norm = math.hypot(delta_x, delta_y)
    if delta_norm <= max(1e-6, movement_epsilon):
        return previous_forward_xy

    desired_forward = (delta_x / delta_norm, delta_y / delta_norm)
    if max_turn_degrees is None or max_turn_degrees >= 180.0:
        return desired_forward

    previous_norm = math.hypot(previous_forward_xy[0], previous_forward_xy[1])
    if previous_norm <= 1e-6:
        return desired_forward

    previous_angle = math.atan2(previous_forward_xy[1] / previous_norm, previous_forward_xy[0] / previous_norm)
    desired_angle = math.atan2(desired_forward[1], desired_forward[0])
    angle_delta = (desired_angle - previous_angle + math.pi) % (2.0 * math.pi) - math.pi
    max_turn = math.radians(max_turn_degrees)
    if abs(angle_delta) <= max_turn:
        return desired_forward

    limited_angle = previous_angle + math.copysign(max_turn, angle_delta)
    return math.cos(limited_angle), math.sin(limited_angle)
