"""Post-process Workstation IRA / IRABasicWriter output into tracking episodes."""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from tracking_sdg.event_schema import (
    ANNOTATION_SCHEMA_VERSION,
    PERSON_IDENTITY_ROLES,
    PERSON_OCCLUSION_ROLES,
    TARGET_BBOX_POLICIES,
    TARGET_EVENT_STATES,
    apply_identity_roles,
    apply_occlusion_roles,
    compute_event_evidence,
    select_target_bbox_policy,
    select_target_event_state,
)
from tracking_sdg.yolo import BoxXYXY, write_yolo_labels


@dataclass(frozen=True)
class IraDetection:
    prim_path: str
    label_id: str
    box: BoxXYXY
    occlusion_ratio: float | None = None


def frame_id_from_path(path: Path | str) -> int | None:
    match = re.search(r"_(\d+)\.", Path(path).name)
    return int(match.group(1)) if match else None


def resolve_camera_writer_dir(writer_dir: Path | str) -> Path:
    root = Path(writer_dir)
    if (root / "rgb").is_dir() and (root / "object_detection").is_dir():
        return root
    candidates = sorted(
        child for child in root.iterdir() if child.is_dir() and (child / "rgb").is_dir() and (child / "object_detection").is_dir()
    )
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise FileNotFoundError(f"no IRA camera writer directory found under {root}")
    raise ValueError(f"multiple IRA camera writer directories found under {root}: {candidates}")


def _annotation_box(payload: dict[str, Any]) -> BoxXYXY | None:
    annotators = payload.get("annotators") or {}
    box_payload = annotators.get("bounding_box_2d_tight_fast") or annotators.get("bounding_box_2d_tight")
    if not box_payload:
        return None
    return BoxXYXY(
        float(box_payload["x_min"]),
        float(box_payload["y_min"]),
        float(box_payload["x_max"]),
        float(box_payload["y_max"]),
    )


def load_ira_detections(path: Path | str) -> list[IraDetection]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    source = data.get("agents") or {}
    if not source:
        source = {
            prim_path: payload
            for prim_path, payload in (data.get("objects") or {}).items()
            if (payload.get("label") or {}).get("class") == "character"
        }

    detections: list[IraDetection] = []
    for prim_path, payload in sorted(source.items()):
        box = _annotation_box(payload)
        if box is None:
            continue
        label = payload.get("label") or {}
        annotators = payload.get("annotators") or {}
        box_payload = annotators.get("bounding_box_2d_tight_fast") or annotators.get("bounding_box_2d_tight") or {}
        detections.append(
            IraDetection(
                prim_path=prim_path,
                label_id=str(label.get("id") or label.get("class") or Path(prim_path).name),
                box=box,
                occlusion_ratio=box_payload.get("occlusionRatio"),
            )
        )
    return detections


def infer_resolution(camera_dir: Path, fallback_image: Path | None = None) -> tuple[int, int]:
    camera_params = sorted((camera_dir / "camera_params").glob("camera_params_*.json"))
    if camera_params:
        data = json.loads(camera_params[0].read_text(encoding="utf-8"))
        resolution = data.get("renderProductResolution")
        if resolution and len(resolution) == 2:
            return int(resolution[0]), int(resolution[1])
    if fallback_image is not None:
        with Image.open(fallback_image) as image:
            return image.width, image.height
    raise ValueError(f"cannot infer resolution for {camera_dir}")


def convert_ira_output_to_episode(
    writer_dir: Path | str,
    episode_dir: Path | str,
    fps: int = 30,
    width: int | None = None,
    height: int | None = None,
    class_id: int = 0,
    target_character_name: str | None = None,
    distractor_character_names: list[str] | None = None,
    intended_events: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    camera_dir = resolve_camera_writer_dir(writer_dir)
    output = Path(episode_dir)
    rgb_out = output / "rgb"
    labels_out = output / "labels"
    annotations_out = output / "annotations"
    camera_params_out = output / "camera_params"
    for directory in [rgb_out, labels_out, annotations_out, camera_params_out]:
        directory.mkdir(parents=True, exist_ok=True)

    rgb_files = sorted((camera_dir / "rgb").glob("rgb_*.png"))
    if not rgb_files:
        raise FileNotFoundError(f"no rgb_*.png files found in {camera_dir / 'rgb'}")
    if width is None or height is None:
        inferred_width, inferred_height = infer_resolution(camera_dir, rgb_files[0])
        width = width or inferred_width
        height = height or inferred_height

    frame_labels: list[dict[str, Any]] = []
    boxes_written = 0
    empty_frames = 0
    target_prim: str | None = None
    known_distractors = set(distractor_character_names or [])
    lost_target_previous_frame = False

    for rgb_file in rgb_files:
        frame_id = frame_id_from_path(rgb_file)
        if frame_id is None:
            continue
        stem = f"{frame_id:06d}"
        shutil.copy2(rgb_file, rgb_out / f"{stem}.png")

        camera_params = camera_dir / "camera_params" / f"camera_params_{frame_id:05d}.json"
        if camera_params.exists():
            shutil.copy2(camera_params, camera_params_out / f"{stem}.json")

        detection_path = camera_dir / "object_detection" / f"object_detection_{frame_id:05d}.json"
        detections = load_ira_detections(detection_path) if detection_path.exists() else []
        if target_prim is None and detections:
            explicit_target = _find_detection_for_character(detections, target_character_name)
            target_prim = explicit_target.prim_path if explicit_target is not None else detections[0].prim_path

        count = write_yolo_labels(labels_out / f"{stem}.txt", [item.box for item in detections], width, height, class_id)
        boxes_written += count
        if count == 0:
            empty_frames += 1

        persons = []
        for index, detection in enumerate(detections):
            is_target = detection.prim_path == target_prim
            matched_distractor = _matched_character_name(detection, known_distractors)
            persons.append(
                {
                    "person_id": "target_000" if is_target else (matched_distractor or f"person_{index:03d}"),
                    "source_prim": detection.prim_path,
                    "source_label_id": detection.label_id,
                    "role": "target" if is_target else "distractor",
                    "bbox_2d": [
                        detection.box.x_min,
                        detection.box.y_min,
                        detection.box.x_max,
                        detection.box.y_max,
                    ],
                    "in_view": True,
                    "is_target": is_target,
                    "occlusion_ratio": detection.occlusion_ratio,
                }
            )

        target_visible = any(person["is_target"] for person in persons)
        active_events = _active_intended_event_types(frame_id, intended_events or [])
        persons = apply_occlusion_roles(persons, active_events)
        persons = apply_identity_roles(persons, active_events)
        target_event_state = select_target_event_state(
            target_visible=target_visible,
            active_events=active_events,
            lost_target_previous_frame=lost_target_previous_frame,
        )
        target_bbox_policy = select_target_bbox_policy(target_event_state)
        event_evidence = compute_event_evidence(persons, active_events)
        lost_target_previous_frame = not target_visible
        frame_labels.append(
            {
                "episode_id": output.name,
                "frame_id": frame_id,
                "timestamp": frame_id / float(fps),
                "event_type": "ira_workstation",
                "target_visible": target_visible,
                "target_event_state": target_event_state,
                "target_bbox_policy": target_bbox_policy,
                "active_intended_events": active_events,
                "event_evidence": event_evidence,
                "persons": persons,
            }
        )

    (annotations_out / "frame_labels.jsonl").write_text(
        "".join(json.dumps(label) + "\n" for label in frame_labels),
        encoding="utf-8",
    )
    metadata = {
        "episode_id": output.name,
        "source": "workstation_ira",
        "annotation_schema_version": ANNOTATION_SCHEMA_VERSION,
        "event_taxonomy": {
            "target_event_states": sorted(TARGET_EVENT_STATES),
            "target_bbox_policies": sorted(TARGET_BBOX_POLICIES),
            "person_occlusion_roles": sorted(PERSON_OCCLUSION_ROLES),
            "person_identity_roles": sorted(PERSON_IDENTITY_ROLES),
        },
        "writer_dir": str(camera_dir),
        "frame_count": len(frame_labels),
        "boxes": boxes_written,
        "empty_frames": empty_frames,
        "width": width,
        "height": height,
        "fps": fps,
        "class_names": ["person"],
        "intended_events": intended_events or [],
    }
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def _find_detection_for_character(detections: list[IraDetection], character_name: str | None) -> IraDetection | None:
    if not character_name:
        return None
    for detection in detections:
        if _detection_matches_character(detection, character_name):
            return detection
    return None


def _matched_character_name(detection: IraDetection, character_names: set[str]) -> str | None:
    for character_name in sorted(character_names):
        if _detection_matches_character(detection, character_name):
            return character_name
    return None


def _detection_matches_character(detection: IraDetection, character_name: str) -> bool:
    return character_name in detection.prim_path or character_name in detection.label_id


def _active_intended_event_types(frame_id: int, intended_events: list[dict[str, Any]]) -> list[str]:
    active: list[str] = []
    for event in intended_events:
        event_type = event.get("type")
        frame_range = event.get("approx_frame_range")
        if not event_type or frame_range is None:
            continue
        if len(frame_range) != 2:
            continue
        start, end = int(frame_range[0]), int(frame_range[1])
        if start <= frame_id <= end:
            active.append(str(event_type))
    return active


def _target_event_state(
    target_visible: bool,
    active_events: list[str],
    lost_target_previous_frame: bool,
) -> str:
    return select_target_event_state(
        target_visible=target_visible,
        active_events=active_events,
        lost_target_previous_frame=lost_target_previous_frame,
    )
