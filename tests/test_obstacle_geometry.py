from tracking_sdg.obstacle_geometry import (
    ObstacleFootprint,
    RouteViolation,
    route_violations,
)


def test_route_violations_flags_segment_through_expanded_obstacle():
    obstacle = ObstacleFootprint(
        name="column_001",
        position=(1.0, 0.0, 0.8),
        scale=(0.2, 0.2, 0.8),
        margin=0.35,
    )

    violations = route_violations(
        character_name="Character",
        waypoints=((0.0, 0.0, 0.0), (2.0, 0.0, 0.0)),
        obstacles=[obstacle],
    )

    assert violations == [
        RouteViolation(
            character_name="Character",
            obstacle_name="column_001",
            segment_index=0,
        )
    ]


def test_route_violations_allows_clear_segment_next_to_obstacle():
    obstacle = ObstacleFootprint(
        name="column_001",
        position=(1.0, 0.0, 0.8),
        scale=(0.2, 0.2, 0.8),
        margin=0.35,
    )

    violations = route_violations(
        character_name="Character",
        waypoints=((0.0, 1.0, 0.0), (2.0, 1.0, 0.0)),
        obstacles=[obstacle],
    )

    assert violations == []
