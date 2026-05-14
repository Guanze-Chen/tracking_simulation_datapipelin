import math

from tracking_sdg.camera_profiles import REALSENSE_D435I_RGB, pinhole_intrinsics_from_fov


def test_realsense_d435i_rgb_profile_matches_robot_camera_resolution():
    profile = REALSENSE_D435I_RGB
    assert profile.width == 1280
    assert profile.height == 720
    assert profile.fps == 30
    assert math.isclose(profile.hfov_deg, 69.4)
    assert math.isclose(profile.vfov_deg, 42.5)


def test_pinhole_intrinsics_from_fov_are_centered():
    intrinsics = pinhole_intrinsics_from_fov(width=1280, height=720, hfov_deg=69.4, vfov_deg=42.5)
    assert abs(intrinsics.fx - 924.3) < 1.0
    assert abs(intrinsics.fy - 925.7) < 1.0
    assert intrinsics.cx == 640.0
    assert intrinsics.cy == 360.0
