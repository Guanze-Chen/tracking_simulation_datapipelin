import math
from pathlib import Path

from tracking_sdg.workstation_camera import (
    StationaryCameraLockState,
    ScriptedFollowCameraConfig,
    apply_stationary_camera_lock,
    camera_state_from_target_frame,
    camera_state_from_target,
    camera_state_for_frame,
    effective_frame_lag,
    parse_axis_vector,
    parse_first_goto_command,
    select_lagged_target_frame,
)


def test_parse_first_goto_command_reads_waypoints_and_ignores_final_yaw(tmp_path: Path):
    path = tmp_path / "people_command.txt"
    path.write_text("Character_01 GoTo 0.000 0.000 0.000 3.000 1.000 0.000 180.000\n", encoding="utf-8")

    command = parse_first_goto_command(path)

    assert command.character_name == "Character_01"
    assert command.waypoints == [(0.0, 0.0, 0.0), (3.0, 1.0, 0.0)]


def test_parse_axis_vector_accepts_signed_horizontal_axes():
    assert parse_axis_vector("+X") == (1.0, 0.0, 0.0)
    assert parse_axis_vector("-X") == (-1.0, 0.0, 0.0)
    assert parse_axis_vector("+Y") == (0.0, 1.0, 0.0)
    assert parse_axis_vector("-Y") == (0.0, -1.0, 0.0)


def test_parse_axis_vector_rejects_unsupported_axis():
    try:
        parse_axis_vector("+Z")
    except ValueError as exc:
        assert "target forward axis" in str(exc)
    else:
        raise AssertionError("expected unsupported axis to fail")


def test_scripted_follow_camera_stays_behind_target_path_at_robot_height():
    config = ScriptedFollowCameraConfig(
        follow_distance=1.6,
        camera_height=0.45,
        look_at_height=1.2,
        focal_length=924.0,
    )

    first = camera_state_for_frame([(0.0, 0.0, 0.0), (4.0, 0.0, 0.0)], frame=0, total_frames=10, config=config)
    middle = camera_state_for_frame([(0.0, 0.0, 0.0), (4.0, 0.0, 0.0)], frame=5, total_frames=10, config=config)

    assert math.isclose(first["x"], -1.6)
    assert math.isclose(first["y"], 0.0)
    assert math.isclose(first["height"], 0.45)
    assert math.isclose(first["yaw"], 0.0)
    assert first["pitch"] > 0.0
    assert middle["x"] > first["x"]
    assert math.isclose(middle["focal_length"], 924.0)


def test_scripted_follow_camera_yaw_tracks_turning_path():
    config = ScriptedFollowCameraConfig(follow_distance=1.5)

    state = camera_state_for_frame([(0.0, 0.0, 0.0), (0.0, 3.0, 0.0)], frame=0, total_frames=10, config=config)

    assert math.isclose(state["yaw"], 90.0)
    assert state["y"] < 0.0


def test_scripted_follow_camera_can_use_actual_target_position():
    config = ScriptedFollowCameraConfig(follow_distance=1.6, camera_height=0.45)

    state = camera_state_from_target((10.0, 2.0), target_yaw=0.0, config=config)

    assert math.isclose(state["x"], 8.4)
    assert math.isclose(state["y"], 2.0)
    assert math.isclose(state["height"], 0.45)


def test_target_root_frame_camera_uses_character_forward_direction():
    config = ScriptedFollowCameraConfig(follow_distance=1.6, camera_height=0.45, look_at_height=1.2)

    state = camera_state_from_target_frame((10.0, 2.0), forward_xy=(0.0, 1.0), config=config)

    assert math.isclose(state["x"], 10.0)
    assert math.isclose(state["y"], 0.4)
    assert math.isclose(state["height"], 0.45)
    assert math.isclose(state["look_at_x"], 10.0)
    assert math.isclose(state["look_at_y"], 2.0)
    assert math.isclose(state["look_at_height"], 1.2)


def test_target_root_frame_camera_supports_side_offset_in_target_frame():
    config = ScriptedFollowCameraConfig(follow_distance=2.0, side_offset=0.3)

    state = camera_state_from_target_frame((0.0, 0.0), forward_xy=(1.0, 0.0), config=config)

    assert math.isclose(state["x"], -2.0)
    assert math.isclose(state["y"], 0.3)


def test_target_root_frame_camera_rejects_zero_forward_direction():
    config = ScriptedFollowCameraConfig()

    try:
        camera_state_from_target_frame((0.0, 0.0), forward_xy=(0.0, 0.0), config=config)
    except ValueError as exc:
        assert "forward_xy" in str(exc)
    else:
        raise AssertionError("expected zero forward vector to fail")


def test_joint_forward_keeps_previous_direction_for_stationary_jitter():
    from tracking_sdg import workstation_camera as wc

    assert wc.update_forward_from_motion(
        previous_forward_xy=(1.0, 0.0),
        previous_target_xy=(10.0, 2.0),
        current_target_xy=(10.003, 2.004),
        movement_epsilon=0.01,
    ) == (1.0, 0.0)


def test_joint_forward_updates_direction_for_real_target_motion():
    from tracking_sdg import workstation_camera as wc

    forward = wc.update_forward_from_motion(
        previous_forward_xy=(1.0, 0.0),
        previous_target_xy=(10.0, 2.0),
        current_target_xy=(10.0, 2.2),
        movement_epsilon=0.01,
    )

    assert math.isclose(forward[0], 0.0, abs_tol=1e-9)
    assert math.isclose(forward[1], 1.0)


def test_joint_forward_limits_large_turns_to_camera_turn_rate():
    from tracking_sdg import workstation_camera as wc

    forward = wc.update_forward_from_motion(
        previous_forward_xy=(1.0, 0.0),
        previous_target_xy=(0.0, 0.0),
        current_target_xy=(0.0, 1.0),
        movement_epsilon=0.01,
        max_turn_degrees=10.0,
    )

    assert math.isclose(forward[0], math.cos(math.radians(10.0)))
    assert math.isclose(forward[1], math.sin(math.radians(10.0)))


def test_joint_forward_uses_desired_direction_when_turn_is_within_rate():
    from tracking_sdg import workstation_camera as wc

    desired_degrees = 5.0
    forward = wc.update_forward_from_motion(
        previous_forward_xy=(1.0, 0.0),
        previous_target_xy=(0.0, 0.0),
        current_target_xy=(math.cos(math.radians(desired_degrees)), math.sin(math.radians(desired_degrees))),
        movement_epsilon=0.01,
        max_turn_degrees=10.0,
    )

    assert math.isclose(forward[0], math.cos(math.radians(desired_degrees)))
    assert math.isclose(forward[1], math.sin(math.radians(desired_degrees)))


def test_select_lagged_target_frame_uses_prior_target_pose_when_available():
    history = [
        ((0.0, 0.0), (1.0, 0.0)),
        ((1.0, 0.0), (1.0, 0.0)),
        ((2.0, 0.0), (0.0, 1.0)),
    ]

    assert select_lagged_target_frame(history, frame_lag=0) == history[2]
    assert select_lagged_target_frame(history, frame_lag=1) == history[1]
    assert select_lagged_target_frame(history, frame_lag=10) == history[0]


def test_effective_frame_lag_ramps_up_from_zero():
    assert effective_frame_lag(frame_index=0, target_lag=120, ramp_frames=180) == 0
    assert effective_frame_lag(frame_index=90, target_lag=120, ramp_frames=180) == 60
    assert effective_frame_lag(frame_index=180, target_lag=120, ramp_frames=180) == 120
    assert effective_frame_lag(frame_index=240, target_lag=120, ramp_frames=180) == 120


def test_select_lagged_target_frame_applies_lag_ramp():
    history = [
        ((float(index), 0.0), (1.0, 0.0))
        for index in range(101)
    ]

    assert select_lagged_target_frame(history, frame_lag=80, lag_ramp_frames=200) == history[60]


def test_stationary_camera_lock_freezes_and_releases_camera_state():
    lock_state = StationaryCameraLockState()

    state0, lock_state = apply_stationary_camera_lock(
        target_xy=(0.0, 0.0),
        camera_state={"x": 0.0, "look_at_x": 0.0},
        lock_state=lock_state,
        lock_frames=2,
        movement_epsilon=0.01,
    )
    state1, lock_state = apply_stationary_camera_lock(
        target_xy=(0.001, 0.0),
        camera_state={"x": 1.0, "look_at_x": 0.001},
        lock_state=lock_state,
        lock_frames=2,
        movement_epsilon=0.01,
    )
    state2, lock_state = apply_stationary_camera_lock(
        target_xy=(0.002, 0.0),
        camera_state={"x": 2.0, "look_at_x": 0.002},
        lock_state=lock_state,
        lock_frames=2,
        movement_epsilon=0.01,
    )
    state3, lock_state = apply_stationary_camera_lock(
        target_xy=(0.003, 0.0),
        camera_state={"x": 3.0, "look_at_x": 0.003},
        lock_state=lock_state,
        lock_frames=2,
        movement_epsilon=0.01,
    )
    released, lock_state = apply_stationary_camera_lock(
        target_xy=(0.5, 0.0),
        camera_state={"x": 4.0, "look_at_x": 0.5},
        lock_state=lock_state,
        lock_frames=2,
        movement_epsilon=0.01,
    )

    assert state0["x"] == 0.0
    assert state1["x"] == 1.0
    assert state2["x"] == 2.0
    assert state3 == state2
    assert released["x"] == 4.0
