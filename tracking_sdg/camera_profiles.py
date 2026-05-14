"""Camera profiles used by the synthetic episode generator."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PinholeIntrinsics:
    width: int
    height: int
    fx: float
    fy: float
    cx: float
    cy: float

    def matrix(self) -> list[list[float]]:
        return [[self.fx, 0.0, self.cx], [0.0, self.fy, self.cy], [0.0, 0.0, 1.0]]


@dataclass(frozen=True)
class CameraProfile:
    name: str
    width: int
    height: int
    fps: int
    hfov_deg: float
    vfov_deg: float

    @property
    def intrinsics(self) -> PinholeIntrinsics:
        return pinhole_intrinsics_from_fov(self.width, self.height, self.hfov_deg, self.vfov_deg)


def pinhole_intrinsics_from_fov(width: int, height: int, hfov_deg: float, vfov_deg: float) -> PinholeIntrinsics:
    fx = width / (2.0 * math.tan(math.radians(hfov_deg) * 0.5))
    fy = height / (2.0 * math.tan(math.radians(vfov_deg) * 0.5))
    return PinholeIntrinsics(width=width, height=height, fx=fx, fy=fy, cx=width / 2.0, cy=height / 2.0)


REALSENSE_D435I_RGB = CameraProfile(
    name="realsense_d435i_rgb",
    width=1280,
    height=720,
    fps=30,
    hfov_deg=69.4,
    vfov_deg=42.5,
)


CAMERA_PROFILES = {REALSENSE_D435I_RGB.name: REALSENSE_D435I_RGB}


def get_camera_profile(name: str | None) -> CameraProfile | None:
    if not name:
        return None
    try:
        return CAMERA_PROFILES[name]
    except KeyError as error:
        raise ValueError(f"unknown camera profile: {name}") from error
