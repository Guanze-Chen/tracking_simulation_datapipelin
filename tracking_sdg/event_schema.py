"""Event annotation schema helpers for tracking SDG episodes."""

from __future__ import annotations

from typing import Any


ANNOTATION_SCHEMA_VERSION = "tracking_sdg.v2"

TARGET_EVENT_STATES = {
    "visible",
    "partial_occluded",
    "fully_occluded",
    "out_of_view",
    "lost",
    "reappearing",
}
TARGET_BBOX_POLICIES = {
    "required",
    "optional",
    "absent_expected",
    "absent_unexpected",
}
PERSON_OCCLUSION_ROLES = {
    "none",
    "occluded_target",
    "dynamic_occluder",
    "static_occluder",
}
PERSON_IDENTITY_ROLES = {
    "none",
    "tracked_target",
    "identity_confuser",
}

PARTIAL_OCCLUSION_EVENT_TYPES = {"partial_occlusion", "person_partial_occlusion"}
OUT_OF_VIEW_EVENT_TYPES = {"corner_disappear", "out_of_view", "lost_reappear"}
IDENTITY_INTERFERENCE_EVENT_TYPES = {"identity_interference"}
IDENTITY_INTERFERENCE_MAX_CENTER_DISTANCE_PX = 120.0


def select_target_event_state(
    target_visible: bool,
    active_events: list[str] | None,
    lost_target_previous_frame: bool,
) -> str:
    """Select the v2 target event state from visibility and intended events."""

    events = set(active_events or [])
    if target_visible:
        if lost_target_previous_frame:
            return "reappearing"
        if events & PARTIAL_OCCLUSION_EVENT_TYPES:
            return "partial_occluded"
        return "visible"
    if "static_occlusion" in events:
        return "fully_occluded"
    if events & OUT_OF_VIEW_EVENT_TYPES:
        return "out_of_view"
    return "lost"


def select_target_bbox_policy(target_event_state: str) -> str:
    if target_event_state in {"visible", "partial_occluded", "reappearing"}:
        return "required"
    if target_event_state in {"fully_occluded", "out_of_view"}:
        return "absent_expected"
    if target_event_state == "lost":
        return "absent_unexpected"
    raise ValueError(f"unknown target event state: {target_event_state}")


def apply_occlusion_roles(
    persons: list[dict[str, Any]],
    active_events: list[str] | None,
) -> list[dict[str, Any]]:
    """Return person records annotated with v2 occlusion roles."""

    events = set(active_events or [])
    annotated = [dict(person, occlusion_role="none") for person in persons]
    if not events & PARTIAL_OCCLUSION_EVENT_TYPES:
        return annotated

    target_boxes = [
        person.get("bbox_2d")
        for person in annotated
        if person.get("is_target") and person.get("in_view") and bbox_is_valid(person.get("bbox_2d"))
    ]
    if not target_boxes:
        return annotated

    for person in annotated:
        bbox = person.get("bbox_2d")
        if not person.get("in_view") or not bbox_is_valid(bbox):
            continue
        if person.get("is_target"):
            person["occlusion_role"] = "occluded_target"
        elif any(bbox_intersection_area(target_box, bbox) > 0.0 for target_box in target_boxes):
            person["occlusion_role"] = "dynamic_occluder"
    return annotated


def apply_identity_roles(
    persons: list[dict[str, Any]],
    active_events: list[str] | None,
    max_center_distance_px: float = IDENTITY_INTERFERENCE_MAX_CENTER_DISTANCE_PX,
) -> list[dict[str, Any]]:
    """Return person records annotated with identity-interference roles."""

    events = set(active_events or [])
    annotated = [dict(person, identity_role="none") for person in persons]
    if not events & IDENTITY_INTERFERENCE_EVENT_TYPES:
        return annotated

    target_people = [
        person
        for person in annotated
        if person.get("is_target") and person.get("in_view") and bbox_is_valid(person.get("bbox_2d"))
    ]
    if not target_people:
        return annotated

    for person in target_people:
        person["identity_role"] = "tracked_target"

    target_boxes = [person["bbox_2d"] for person in target_people]
    for person in annotated:
        bbox = person.get("bbox_2d")
        if person.get("is_target") or not person.get("in_view") or not bbox_is_valid(bbox):
            continue
        if any(bbox_center_distance(target_box, bbox) <= max_center_distance_px for target_box in target_boxes):
            person["identity_role"] = "identity_confuser"
    return annotated


def compute_event_evidence(
    persons: list[dict[str, Any]],
    active_events: list[str] | None,
) -> dict[str, Any]:
    """Compute factual, frame-local evidence used by strict QA."""

    target_boxes = [
        person.get("bbox_2d")
        for person in persons
        if person.get("is_target") and person.get("in_view") and bbox_is_valid(person.get("bbox_2d"))
    ]
    non_target_people = [
        person
        for person in persons
        if not person.get("is_target") and person.get("in_view") and bbox_is_valid(person.get("bbox_2d"))
    ]

    target_area = bbox_area(target_boxes[0]) if target_boxes else None
    max_overlap_ratio = 0.0
    max_target_confuser_iou = 0.0
    target_confuser_distances: list[float] = []
    dynamic_occluder_ids: list[str] = []
    visible_identity_confuser_ids: list[str] = []
    for person in non_target_people:
        bbox = person["bbox_2d"]
        person_overlaps_target = False
        for target_box in target_boxes:
            target_box_area = bbox_area(target_box)
            if target_box_area <= 0.0:
                continue
            overlap_ratio = bbox_intersection_area(target_box, bbox) / target_box_area
            if overlap_ratio > 0.0:
                person_overlaps_target = True
            max_overlap_ratio = max(max_overlap_ratio, overlap_ratio)
            target_confuser_distances.append(bbox_center_distance(target_box, bbox))
            max_target_confuser_iou = max(max_target_confuser_iou, bbox_iou(target_box, bbox))
        if person.get("occlusion_role") == "dynamic_occluder" or person_overlaps_target:
            dynamic_occluder_ids.append(str(person.get("person_id")))
        if person.get("identity_role") == "identity_confuser":
            visible_identity_confuser_ids.append(str(person.get("person_id")))

    return {
        "active_events": list(active_events or []),
        "target_bbox_area": target_area,
        "visible_non_target_overlap": max_overlap_ratio > 0.0,
        "max_non_target_overlap_ratio": max_overlap_ratio,
        "dynamic_occluder_ids": dynamic_occluder_ids,
        "visible_identity_confuser_ids": visible_identity_confuser_ids,
        "identity_confuser_count": len(visible_identity_confuser_ids),
        "min_target_confuser_center_distance_px": min(target_confuser_distances) if target_confuser_distances else None,
        "max_target_confuser_iou": max_target_confuser_iou,
    }


def bbox_is_valid(bbox: Any) -> bool:
    if not isinstance(bbox, list) or len(bbox) != 4:
        return False
    try:
        x_min, y_min, x_max, y_max = [float(value) for value in bbox]
    except (TypeError, ValueError):
        return False
    return x_max > x_min and y_max > y_min


def bbox_area(bbox: list[float]) -> float:
    return max(0.0, float(bbox[2]) - float(bbox[0])) * max(0.0, float(bbox[3]) - float(bbox[1]))


def bbox_center(bbox: list[float]) -> tuple[float, float]:
    return ((float(bbox[0]) + float(bbox[2])) * 0.5, (float(bbox[1]) + float(bbox[3])) * 0.5)


def bbox_center_distance(first: list[float], second: list[float]) -> float:
    first_center = bbox_center(first)
    second_center = bbox_center(second)
    return ((first_center[0] - second_center[0]) ** 2 + (first_center[1] - second_center[1]) ** 2) ** 0.5


def bbox_intersection_area(first: list[float], second: list[float]) -> float:
    x_min = max(float(first[0]), float(second[0]))
    y_min = max(float(first[1]), float(second[1]))
    x_max = min(float(first[2]), float(second[2]))
    y_max = min(float(first[3]), float(second[3]))
    return max(0.0, x_max - x_min) * max(0.0, y_max - y_min)


def bbox_iou(first: list[float], second: list[float]) -> float:
    intersection = bbox_intersection_area(first, second)
    if intersection <= 0.0:
        return 0.0
    union = bbox_area(first) + bbox_area(second) - intersection
    return intersection / union if union > 0.0 else 0.0
