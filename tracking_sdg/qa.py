"""Quality checks for generated tracking episodes."""

from __future__ import annotations

import json
import math
import statistics
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from tracking_sdg.event_schema import (
    ANNOTATION_SCHEMA_VERSION,
    PERSON_IDENTITY_ROLES,
    PERSON_OCCLUSION_ROLES,
    TARGET_BBOX_POLICIES,
    TARGET_EVENT_STATES,
    select_target_bbox_policy,
)


@dataclass(frozen=True)
class EpisodeQAReport:
    episode_dir: str
    frame_count: int
    target_visible_ratio: float
    target_initial_visible: bool
    num_distractors_visible: int
    num_hard_negatives_visible: int
    bbox_valid_ratio: float
    min_target_hard_negative_distance_px: float | None
    event_success_flag: bool
    failures: list[str]
    metadata_frame_count: int | None = None
    empty_frame_ratio: float | None = None
    yolo_valid_ratio: float | None = None
    file_counts: dict[str, int] = field(default_factory=dict)
    target_lost_frame_count: int = 0
    target_reappeared_after_loss: bool = False
    intended_lost_event_success: bool | None = None
    intended_partial_occlusion_success: bool | None = None
    partial_occlusion_area_ratio: float | None = None
    intended_identity_interference_success: bool | None = None
    min_identity_confuser_distance_px: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def _bbox_is_valid(bbox: Any) -> bool:
    if not isinstance(bbox, list) or len(bbox) != 4:
        return False
    x_min, y_min, x_max, y_max = [float(value) for value in bbox]
    return x_max > x_min and y_max > y_min


def _bbox_center(bbox: list[float]) -> tuple[float, float]:
    return ((float(bbox[0]) + float(bbox[2])) * 0.5, (float(bbox[1]) + float(bbox[3])) * 0.5)


def _visible_people(frame: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        person
        for person in frame.get("persons", [])
        if person.get("in_view") and _bbox_is_valid(person.get("bbox_2d"))
    ]


def _visible_roles(frames: list[dict[str, Any]], role: str) -> set[str]:
    ids: set[str] = set()
    for frame in frames:
        for person in _visible_people(frame):
            if person.get("role") == role:
                ids.add(str(person.get("person_id")))
    return ids


def _load_metadata(episode_path: Path) -> dict[str, Any]:
    path = episode_path / "metadata.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _is_ira_episode(frames: list[dict[str, Any]], metadata: dict[str, Any]) -> bool:
    if metadata.get("source") == "workstation_ira":
        return True
    return any(frame.get("event_type") == "ira_workstation" for frame in frames)


def _is_v2_episode(metadata: dict[str, Any]) -> bool:
    return metadata.get("annotation_schema_version") == ANNOTATION_SCHEMA_VERSION


def _metadata_has_static_occluder(metadata: dict[str, Any]) -> bool:
    occluders = metadata.get("occluders") or []
    if not isinstance(occluders, list):
        return False
    return any(
        isinstance(item, dict) and item.get("semantic_role") == "static_occluder"
        for item in occluders
    )


def _count_files(path: Path, pattern: str) -> int:
    if not path.is_dir():
        return 0
    return len(list(path.glob(pattern)))


def _check_ira_file_counts(
    episode_path: Path,
    frame_count: int,
    metadata: dict[str, Any],
    failures: list[str],
) -> dict[str, int]:
    metadata_frame_count = metadata.get("frame_count")
    if metadata_frame_count is not None and int(metadata_frame_count) != frame_count:
        failures.append(f"metadata frame_count {metadata_frame_count} does not match frame labels {frame_count}")

    counts = {
        "rgb": _count_files(episode_path / "rgb", "*.png"),
        "labels": _count_files(episode_path / "labels", "*.txt"),
        "camera_params": _count_files(episode_path / "camera_params", "*.json"),
    }
    for name, count in counts.items():
        if count != frame_count:
            failures.append(f"{name} file count {count} does not match frame labels {frame_count}")
    return counts


def _check_ira_bbox_bounds(
    frames: list[dict[str, Any]],
    metadata: dict[str, Any],
    failures: list[str],
) -> None:
    width = metadata.get("width")
    height = metadata.get("height")
    if width is None or height is None:
        failures.append("metadata width/height missing for IRA bbox bounds check")
        return
    image_width = int(width)
    image_height = int(height)
    for frame in frames:
        frame_id = frame.get("frame_id")
        for person in frame.get("persons", []):
            bbox = person.get("bbox_2d")
            if not _bbox_is_valid(bbox):
                continue
            x_min, y_min, x_max, y_max = [float(value) for value in bbox]
            if x_min < 0 or y_min < 0 or x_max > image_width or y_max > image_height:
                person_id = person.get("person_id", "unknown")
                failures.append(f"frame {frame_id} person {person_id} bbox is outside image bounds {image_width}x{image_height}")


def _check_yolo_labels(episode_path: Path, failures: list[str]) -> tuple[int, int]:
    total_lines = 0
    valid_lines = 0
    for label_path in sorted((episode_path / "labels").glob("*.txt")):
        for line_number, line in enumerate(label_path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            total_lines += 1
            parts = line.split()
            if len(parts) != 5:
                failures.append(f"labels/{label_path.name} line {line_number} is not a 5-field YOLO label")
                continue
            try:
                int(parts[0])
                values = [float(value) for value in parts[1:]]
            except ValueError:
                failures.append(f"labels/{label_path.name} line {line_number} contains non-numeric YOLO values")
                continue
            if any(value < 0.0 or value > 1.0 for value in values):
                failures.append(f"labels/{label_path.name} line {line_number} has YOLO values outside [0, 1]")
                continue
            _, _, box_width, box_height = values
            if box_width <= 0.0 or box_height <= 0.0:
                failures.append(f"labels/{label_path.name} line {line_number} has non-positive YOLO box size")
                continue
            valid_lines += 1
    return valid_lines, total_lines


def _min_target_hard_negative_distance_px(frames: list[dict[str, Any]]) -> float | None:
    distances: list[float] = []
    for frame in frames:
        target_people = [person for person in _visible_people(frame) if person.get("is_target")]
        hard_negative_people = [person for person in _visible_people(frame) if person.get("role") == "hard_negative"]
        for target in target_people:
            target_center = _bbox_center(target["bbox_2d"])
            for hard_negative in hard_negative_people:
                hard_center = _bbox_center(hard_negative["bbox_2d"])
                distances.append(math.hypot(target_center[0] - hard_center[0], target_center[1] - hard_center[1]))
    if not distances:
        return None
    return min(distances)


LOST_EVENT_TYPES = {"static_occlusion", "corner_disappear", "out_of_view", "lost_reappear"}
PARTIAL_OCCLUSION_MAX_AREA_RATIO = 0.75
PARTIAL_OCCLUSION_EVENT_TYPES = {"partial_occlusion", "person_partial_occlusion"}
IDENTITY_INTERFERENCE_EVENT_TYPES = {"identity_interference"}
IDENTITY_INTERFERENCE_MAX_CENTER_DISTANCE_PX = 120.0
IDENTITY_INTERFERENCE_MIN_FRAME_COUNT = 30


def _intended_lost_events(metadata: dict[str, Any]) -> list[dict[str, Any]]:
    events = metadata.get("intended_events") or []
    if not isinstance(events, list):
        return []
    return [event for event in events if isinstance(event, dict) and event.get("type") in LOST_EVENT_TYPES]


def _intended_partial_occlusion_events(metadata: dict[str, Any]) -> list[dict[str, Any]]:
    events = metadata.get("intended_events") or []
    if not isinstance(events, list):
        return []
    return [event for event in events if isinstance(event, dict) and event.get("type") in PARTIAL_OCCLUSION_EVENT_TYPES]


def _intended_identity_interference_events(metadata: dict[str, Any]) -> list[dict[str, Any]]:
    events = metadata.get("intended_events") or []
    if not isinstance(events, list):
        return []
    return [event for event in events if isinstance(event, dict) and event.get("type") in IDENTITY_INTERFERENCE_EVENT_TYPES]


def _frame_id(frame: dict[str, Any], fallback_index: int) -> int:
    value = frame.get("frame_id")
    return fallback_index if value is None else int(value)


def _target_reappeared_after_loss(frames: list[dict[str, Any]]) -> bool:
    seen_loss = False
    for frame in frames:
        if not bool(frame.get("target_visible")):
            seen_loss = True
        elif seen_loss:
            return True
    return False


def _check_intended_lost_events(
    frames: list[dict[str, Any]],
    metadata: dict[str, Any],
    failures: list[str],
) -> bool | None:
    events = _intended_lost_events(metadata)
    if not events:
        return None

    success = True
    for event in events:
        frame_range = event.get("approx_frame_range")
        event_type = event.get("type")
        if not isinstance(frame_range, list) or len(frame_range) != 2:
            failures.append(f"intended lost event {event_type} missing approx_frame_range")
            success = False
            continue
        start, end = int(frame_range[0]), int(frame_range[1])
        window = [
            frame
            for index, frame in enumerate(frames)
            if start <= _frame_id(frame, index) <= end
        ]
        if not any(not bool(frame.get("target_visible")) for frame in window):
            failures.append(f"intended lost event {event_type} has no target-invisible frame in [{start}, {end}]")
            success = False
            continue

        if _is_v2_episode(metadata) and event_type == "static_occlusion":
            if not _metadata_has_static_occluder(metadata):
                failures.append("v2 static_occlusion requires a static_occluder metadata entry")
                success = False
            for frame in window:
                if bool(frame.get("target_visible")):
                    continue
                frame_id = _frame_id(frame, 0)
                if frame.get("target_event_state") != "fully_occluded":
                    failures.append(
                        f"v2 frame {frame_id} active static_occlusion invisible target must use "
                        "target_event_state fully_occluded"
                    )
                    success = False
                if frame.get("target_bbox_policy") != "absent_expected":
                    failures.append(
                        f"v2 frame {frame_id} active static_occlusion invisible target must use "
                        "target_bbox_policy absent_expected"
                    )
                    success = False

        first_lost_index = next(
            index
            for index, frame in enumerate(frames)
            if start <= _frame_id(frame, index) <= end and not bool(frame.get("target_visible"))
        )
        if not any(bool(frame.get("target_visible")) for frame in frames[first_lost_index + 1 :]):
            failures.append(f"intended lost event {event_type} has no target reappearance after loss")
            success = False
    return success


def _bbox_area(bbox: list[float]) -> float:
    return max(0.0, float(bbox[2]) - float(bbox[0])) * max(0.0, float(bbox[3]) - float(bbox[1]))


def _bbox_intersection_area(first: list[float], second: list[float]) -> float:
    x_min = max(float(first[0]), float(second[0]))
    y_min = max(float(first[1]), float(second[1]))
    x_max = min(float(first[2]), float(second[2]))
    y_max = min(float(first[3]), float(second[3]))
    return max(0.0, x_max - x_min) * max(0.0, y_max - y_min)


def _target_bbox_area(frame: dict[str, Any]) -> float | None:
    for person in _visible_people(frame):
        if person.get("is_target"):
            return _bbox_area(person["bbox_2d"])
    return None


def _visible_target_people(frame: dict[str, Any]) -> list[dict[str, Any]]:
    return [person for person in _visible_people(frame) if person.get("is_target")]


def _has_visible_non_target_overlap(frame: dict[str, Any]) -> bool:
    visible_people = _visible_people(frame)
    target_boxes = [person["bbox_2d"] for person in visible_people if person.get("is_target")]
    non_target_boxes = [person["bbox_2d"] for person in visible_people if not person.get("is_target")]
    return any(
        _bbox_intersection_area(target_box, non_target_box) > 0.0
        for target_box in target_boxes
        for non_target_box in non_target_boxes
    )


def _has_dynamic_occluder_role(frame: dict[str, Any]) -> bool:
    target_boxes = [person["bbox_2d"] for person in _visible_target_people(frame)]
    if not target_boxes:
        return False
    for person in _visible_people(frame):
        if person.get("is_target") or person.get("occlusion_role") != "dynamic_occluder":
            continue
        if any(_bbox_intersection_area(target_box, person["bbox_2d"]) > 0.0 for target_box in target_boxes):
            return True
    return False


def _target_confuser_distances(frame: dict[str, Any]) -> list[float]:
    target_boxes = [person["bbox_2d"] for person in _visible_target_people(frame)]
    non_target_boxes = [person["bbox_2d"] for person in _visible_people(frame) if not person.get("is_target")]
    distances: list[float] = []
    for target_box in target_boxes:
        target_center = _bbox_center(target_box)
        for non_target_box in non_target_boxes:
            non_target_center = _bbox_center(non_target_box)
            distances.append(math.hypot(target_center[0] - non_target_center[0], target_center[1] - non_target_center[1]))
    return distances


def _check_v2_frame_schema(
    frames: list[dict[str, Any]],
    failures: list[str],
) -> None:
    visible_states = {"visible", "partial_occluded", "reappearing"}
    invisible_states = {"fully_occluded", "out_of_view", "lost"}
    evidence_keys = {
        "active_events",
        "target_bbox_area",
        "visible_non_target_overlap",
        "max_non_target_overlap_ratio",
        "dynamic_occluder_ids",
        "visible_identity_confuser_ids",
        "identity_confuser_count",
        "min_target_confuser_center_distance_px",
        "max_target_confuser_iou",
    }
    for index, frame in enumerate(frames):
        frame_id = _frame_id(frame, index)
        active_events = frame.get("active_intended_events")
        if not isinstance(active_events, list):
            failures.append(f"v2 frame {frame_id} active_intended_events must be a list")

        state = frame.get("target_event_state")
        if state not in TARGET_EVENT_STATES:
            failures.append(f"v2 frame {frame_id} has invalid target_event_state {state}")

        policy = frame.get("target_bbox_policy")
        if policy not in TARGET_BBOX_POLICIES:
            failures.append(f"v2 frame {frame_id} has invalid target_bbox_policy {policy}")

        evidence = frame.get("event_evidence")
        if not isinstance(evidence, dict):
            failures.append(f"v2 frame {frame_id} event_evidence must be an object")
        else:
            missing_keys = sorted(evidence_keys - set(evidence))
            if missing_keys:
                failures.append(f"v2 frame {frame_id} event_evidence missing keys {missing_keys}")

        for person in frame.get("persons", []):
            role = person.get("occlusion_role")
            if role not in PERSON_OCCLUSION_ROLES:
                person_id = person.get("person_id", "unknown")
                failures.append(f"v2 frame {frame_id} person {person_id} has invalid occlusion_role {role}")
            identity_role = person.get("identity_role")
            if identity_role not in PERSON_IDENTITY_ROLES:
                person_id = person.get("person_id", "unknown")
                failures.append(f"v2 frame {frame_id} person {person_id} has invalid identity_role {identity_role}")

        if state in visible_states and not bool(frame.get("target_visible")):
            failures.append(f"v2 frame {frame_id} state {state} requires target_visible true")
        if state in invisible_states and bool(frame.get("target_visible")):
            failures.append(f"v2 frame {frame_id} state {state} requires target_visible false")

        if state in TARGET_EVENT_STATES and policy in TARGET_BBOX_POLICIES:
            expected_policy = select_target_bbox_policy(str(state))
            if policy != expected_policy:
                failures.append(
                    f"v2 frame {frame_id} target_bbox_policy {policy} does not match state {state}; expected {expected_policy}"
                )

        has_visible_target = bool(_visible_target_people(frame))
        if policy == "required" and not has_visible_target:
            failures.append(f"v2 frame {frame_id} target_bbox_policy required but no visible target bbox exists")
        if policy in {"absent_expected", "absent_unexpected"} and has_visible_target:
            failures.append(f"v2 frame {frame_id} target_bbox_policy {policy} but visible target bbox exists")


def _check_intended_partial_occlusion_events(
    frames: list[dict[str, Any]],
    metadata: dict[str, Any],
    failures: list[str],
) -> tuple[bool | None, float | None]:
    events = _intended_partial_occlusion_events(metadata)
    if not events:
        return None, None

    success = True
    area_ratios: list[float] = []
    is_v2 = _is_v2_episode(metadata)
    for event in events:
        frame_range = event.get("approx_frame_range")
        event_type = str(event.get("type"))
        if not isinstance(frame_range, list) or len(frame_range) != 2:
            failures.append(f"intended {event_type} missing approx_frame_range")
            success = False
            continue

        start, end = int(frame_range[0]), int(frame_range[1])
        inside_frames = [
            frame
            for index, frame in enumerate(frames)
            if start <= _frame_id(frame, index) <= end
        ]
        outside_frames = [
            frame
            for index, frame in enumerate(frames)
            if not start <= _frame_id(frame, index) <= end
        ]
        if not inside_frames:
            failures.append(f"intended {event_type} has no frames in [{start}, {end}]")
            success = False
            continue
        if any(not bool(frame.get("target_visible")) for frame in inside_frames):
            failures.append(f"intended {event_type} should keep target visible in [{start}, {end}]")
            success = False
        if event_type == "person_partial_occlusion" and not any(_has_visible_non_target_overlap(frame) for frame in inside_frames):
            failures.append(f"intended person_partial_occlusion has no visible non-target overlap in [{start}, {end}]")
            success = False
        if is_v2:
            for frame in inside_frames:
                frame_id = _frame_id(frame, 0)
                if frame.get("target_event_state") != "partial_occluded":
                    failures.append(f"v2 frame {frame_id} active {event_type} must use target_event_state partial_occluded")
                    success = False
                if frame.get("target_bbox_policy") != "required":
                    failures.append(f"v2 frame {frame_id} active {event_type} must use target_bbox_policy required")
                    success = False
                target_roles = [
                    person
                    for person in _visible_target_people(frame)
                    if person.get("occlusion_role") == "occluded_target"
                ]
                if not target_roles:
                    failures.append(f"v2 frame {frame_id} active {event_type} missing occluded_target role")
                    success = False
                if event_type == "person_partial_occlusion" and not _has_dynamic_occluder_role(frame):
                    failures.append(f"v2 frame {frame_id} active person_partial_occlusion missing dynamic_occluder role")
                    success = False
                evidence = frame.get("event_evidence")
                if isinstance(evidence, dict):
                    if event_type == "person_partial_occlusion" and evidence.get("visible_non_target_overlap") is not True:
                        failures.append(f"v2 frame {frame_id} active person_partial_occlusion evidence has no visible overlap")
                        success = False
                    if event_type == "person_partial_occlusion" and not evidence.get("dynamic_occluder_ids"):
                        failures.append(f"v2 frame {frame_id} active person_partial_occlusion evidence has no dynamic occluder ids")
                        success = False

        inside_areas = [area for frame in inside_frames if (area := _target_bbox_area(frame)) is not None]
        outside_areas = [area for frame in outside_frames if (area := _target_bbox_area(frame)) is not None]
        if not inside_areas:
            failures.append(f"intended {event_type} has no visible target bbox in [{start}, {end}]")
            success = False
            continue
        if not outside_areas:
            failures.append(f"intended {event_type} has no visible reference target bbox outside [{start}, {end}]")
            success = False
            continue

        outside_median = float(statistics.median(outside_areas))
        if outside_median <= 0.0:
            failures.append(f"intended {event_type} has invalid reference target bbox area outside [{start}, {end}]")
            success = False
            continue

        area_ratio = float(statistics.median(inside_areas)) / outside_median
        area_ratios.append(area_ratio)
        if area_ratio > PARTIAL_OCCLUSION_MAX_AREA_RATIO:
            failures.append(f"intended {event_type} has no material target bbox area drop in [{start}, {end}]")
            success = False

    return success, max(area_ratios) if area_ratios else None


def _check_intended_identity_interference_events(
    frames: list[dict[str, Any]],
    metadata: dict[str, Any],
    failures: list[str],
) -> tuple[bool | None, float | None]:
    events = _intended_identity_interference_events(metadata)
    if not events:
        return None, None

    success = True
    min_distances: list[float] = []
    is_v2 = _is_v2_episode(metadata)
    for event in events:
        frame_range = event.get("approx_frame_range")
        event_type = str(event.get("type"))
        if not isinstance(frame_range, list) or len(frame_range) != 2:
            failures.append(f"intended {event_type} missing approx_frame_range")
            success = False
            continue

        start, end = int(frame_range[0]), int(frame_range[1])
        inside_frames = [
            frame
            for index, frame in enumerate(frames)
            if start <= _frame_id(frame, index) <= end
        ]
        if not inside_frames:
            failures.append(f"intended {event_type} has no frames in [{start}, {end}]")
            success = False
            continue
        if len(inside_frames) < IDENTITY_INTERFERENCE_MIN_FRAME_COUNT:
            failures.append(
                f"intended {event_type} requires at least {IDENTITY_INTERFERENCE_MIN_FRAME_COUNT} frames in [{start}, {end}]"
            )
            success = False

        if any(not bool(frame.get("target_visible")) for frame in inside_frames):
            failures.append(f"intended {event_type} should keep target visible in [{start}, {end}]")
            success = False

        window_min_distances: list[float] = []
        for frame in inside_frames:
            distances = _target_confuser_distances(frame)
            if not distances:
                continue
            window_min_distances.append(min(distances))
        if not window_min_distances:
            failures.append(f"intended {event_type} has no visible identity confuser in [{start}, {end}]")
            success = False
        else:
            min_distances.append(min(window_min_distances))
            if any(distance > IDENTITY_INTERFERENCE_MAX_CENTER_DISTANCE_PX for distance in window_min_distances):
                failures.append(
                    f"intended {event_type} confuser distance exceeds "
                    f"{IDENTITY_INTERFERENCE_MAX_CENTER_DISTANCE_PX} px in [{start}, {end}]"
                )
                success = False

        if not is_v2:
            continue
        for frame in inside_frames:
            frame_id = _frame_id(frame, 0)
            if frame.get("target_event_state") != "visible":
                failures.append(f"v2 frame {frame_id} active {event_type} must use target_event_state visible")
                success = False
            if frame.get("target_bbox_policy") != "required":
                failures.append(f"v2 frame {frame_id} active {event_type} must use target_bbox_policy required")
                success = False
            target_roles = [
                person
                for person in _visible_target_people(frame)
                if person.get("identity_role") == "tracked_target"
            ]
            if not target_roles:
                failures.append(f"v2 frame {frame_id} active {event_type} missing tracked_target identity_role")
                success = False
            confuser_roles = [
                person
                for person in _visible_people(frame)
                if not person.get("is_target") and person.get("identity_role") == "identity_confuser"
            ]
            if not confuser_roles:
                failures.append(f"v2 frame {frame_id} active {event_type} missing identity_confuser role")
                success = False
            evidence = frame.get("event_evidence")
            if isinstance(evidence, dict):
                if evidence.get("identity_confuser_count", 0) < 1:
                    failures.append(f"v2 frame {frame_id} active {event_type} evidence has no identity confuser")
                    success = False
                evidence_distance = evidence.get("min_target_confuser_center_distance_px")
                if evidence_distance is None:
                    failures.append(f"v2 frame {frame_id} active {event_type} evidence has no confuser distance")
                    success = False
                elif float(evidence_distance) > IDENTITY_INTERFERENCE_MAX_CENTER_DISTANCE_PX:
                    failures.append(f"v2 frame {frame_id} active {event_type} evidence confuser distance is too large")
                    success = False

    return success, min(min_distances) if min_distances else None


def evaluate_episode(episode_dir: Path | str) -> EpisodeQAReport:
    episode_path = Path(episode_dir)
    frames = load_jsonl(episode_path / "annotations" / "frame_labels.jsonl")
    metadata = _load_metadata(episode_path)
    failures: list[str] = []

    frame_count = len(frames)
    if frame_count == 0:
        return EpisodeQAReport(
            episode_dir=str(episode_path),
            frame_count=0,
            target_visible_ratio=0.0,
            target_initial_visible=False,
            num_distractors_visible=0,
            num_hard_negatives_visible=0,
            bbox_valid_ratio=0.0,
            min_target_hard_negative_distance_px=None,
            event_success_flag=False,
            failures=["no frame labels found"],
            metadata_frame_count=metadata.get("frame_count"),
        )

    target_visible_frames = sum(1 for frame in frames if bool(frame.get("target_visible")))
    target_visible_ratio = target_visible_frames / frame_count
    target_lost_frame_count = frame_count - target_visible_frames
    target_reappeared_after_loss = _target_reappeared_after_loss(frames)
    intended_lost_events = _intended_lost_events(metadata)
    intended_lost_event_success = _check_intended_lost_events(frames, metadata, failures)
    intended_partial_occlusion_success, partial_occlusion_area_ratio = _check_intended_partial_occlusion_events(
        frames,
        metadata,
        failures,
    )
    intended_identity_interference_success, min_identity_confuser_distance_px = _check_intended_identity_interference_events(
        frames,
        metadata,
        failures,
    )
    event_type = str(frames[0].get("event_type", ""))
    initial_window = frames[: min(10, frame_count)]
    target_initial_visible = any(bool(frame.get("target_visible")) for frame in initial_window)
    if not target_initial_visible:
        failures.append("target not visible in first 10 frames")

    visible_counts = [len(_visible_people(frame)) for frame in frames]
    if event_type != "exit_reenter" and not intended_lost_events and any(count == 0 for count in visible_counts):
        failures.append("at least one frame has no visible person bbox")
    if event_type == "exit_reenter":
        visible_indices = [index for index, frame in enumerate(frames) if bool(frame.get("target_visible"))]
        invisible_indices = [index for index, frame in enumerate(frames) if not bool(frame.get("target_visible"))]
        if invisible_indices and not any(index > min(invisible_indices) for index in visible_indices):
            failures.append("target does not reenter view after exit")

    total_people_records = sum(len(frame.get("persons", [])) for frame in frames)
    valid_bbox_records = sum(1 for frame in frames for person in frame.get("persons", []) if _bbox_is_valid(person.get("bbox_2d")))
    bbox_valid_ratio = valid_bbox_records / total_people_records if total_people_records else 0.0

    distractor_ids = _visible_roles(frames, "distractor")
    hard_negative_ids = _visible_roles(frames, "hard_negative")
    if event_type == "crossing" and not hard_negative_ids:
        failures.append("hard_negative never visible for crossing event")

    min_distance = _min_target_hard_negative_distance_px(frames)
    file_counts: dict[str, int] = {}
    yolo_valid_ratio: float | None = None
    empty_frame_ratio: float | None = None
    if _is_ira_episode(frames, metadata):
        file_counts = _check_ira_file_counts(episode_path, frame_count, metadata, failures)
        _check_ira_bbox_bounds(frames, metadata, failures)
        if _is_v2_episode(metadata):
            _check_v2_frame_schema(frames, failures)
        valid_yolo_lines, total_yolo_lines = _check_yolo_labels(episode_path, failures)
        yolo_valid_ratio = valid_yolo_lines / total_yolo_lines if total_yolo_lines else 0.0
        metadata_empty_frames = metadata.get("empty_frames")
        if metadata_empty_frames is not None:
            empty_frame_ratio = int(metadata_empty_frames) / frame_count

    event_success_flag = len(failures) == 0

    return EpisodeQAReport(
        episode_dir=str(episode_path),
        frame_count=frame_count,
        target_visible_ratio=target_visible_ratio,
        target_initial_visible=target_initial_visible,
        num_distractors_visible=len(distractor_ids),
        num_hard_negatives_visible=len(hard_negative_ids),
        bbox_valid_ratio=bbox_valid_ratio,
        min_target_hard_negative_distance_px=min_distance,
        event_success_flag=event_success_flag,
        failures=failures,
        metadata_frame_count=metadata.get("frame_count"),
        empty_frame_ratio=empty_frame_ratio,
        yolo_valid_ratio=yolo_valid_ratio,
        file_counts=file_counts,
        target_lost_frame_count=target_lost_frame_count,
        target_reappeared_after_loss=target_reappeared_after_loss,
        intended_lost_event_success=intended_lost_event_success,
        intended_partial_occlusion_success=intended_partial_occlusion_success,
        partial_occlusion_area_ratio=partial_occlusion_area_ratio,
        intended_identity_interference_success=intended_identity_interference_success,
        min_identity_confuser_distance_px=min_identity_confuser_distance_px,
    )
