"""Conservative 2D obstacle-footprint helpers for static occlusion probes."""

from __future__ import annotations

from dataclasses import dataclass


Waypoint3D = tuple[float, float, float]


@dataclass(frozen=True)
class ObstacleFootprint:
    name: str
    position: Waypoint3D
    scale: Waypoint3D
    margin: float = 0.35

    @property
    def min_x(self) -> float:
        return float(self.position[0]) - float(self.scale[0]) - float(self.margin)

    @property
    def max_x(self) -> float:
        return float(self.position[0]) + float(self.scale[0]) + float(self.margin)

    @property
    def min_y(self) -> float:
        return float(self.position[1]) - float(self.scale[1]) - float(self.margin)

    @property
    def max_y(self) -> float:
        return float(self.position[1]) + float(self.scale[1]) + float(self.margin)

    def contains_xy(self, x: float, y: float) -> bool:
        return self.min_x <= x <= self.max_x and self.min_y <= y <= self.max_y

    def clearance_xy(self, x: float, y: float) -> float:
        if self.contains_xy(x, y):
            return 0.0
        dx = max(self.min_x - x, 0.0, x - self.max_x)
        dy = max(self.min_y - y, 0.0, y - self.max_y)
        return (dx * dx + dy * dy) ** 0.5


@dataclass(frozen=True)
class RouteViolation:
    character_name: str
    obstacle_name: str
    segment_index: int


def route_violations(
    character_name: str,
    waypoints: tuple[Waypoint3D, ...],
    obstacles: list[ObstacleFootprint],
) -> list[RouteViolation]:
    violations: list[RouteViolation] = []
    for segment_index, (start, end) in enumerate(zip(waypoints, waypoints[1:])):
        for obstacle in obstacles:
            if _segment_intersects_aabb(start, end, obstacle):
                violations.append(
                    RouteViolation(
                        character_name=character_name,
                        obstacle_name=obstacle.name,
                        segment_index=segment_index,
                    )
                )
    return violations


def _segment_intersects_aabb(start: Waypoint3D, end: Waypoint3D, obstacle: ObstacleFootprint) -> bool:
    x0, y0 = float(start[0]), float(start[1])
    x1, y1 = float(end[0]), float(end[1])
    dx = x1 - x0
    dy = y1 - y0
    t_min = 0.0
    t_max = 1.0
    for origin, direction, lower, upper in [
        (x0, dx, obstacle.min_x, obstacle.max_x),
        (y0, dy, obstacle.min_y, obstacle.max_y),
    ]:
        if abs(direction) < 1e-12:
            if origin < lower or origin > upper:
                return False
            continue
        t1 = (lower - origin) / direction
        t2 = (upper - origin) / direction
        t_enter = min(t1, t2)
        t_exit = max(t1, t2)
        t_min = max(t_min, t_enter)
        t_max = min(t_max, t_exit)
        if t_min > t_max:
            return False
    return True
