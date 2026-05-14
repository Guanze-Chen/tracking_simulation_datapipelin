import json
from pathlib import Path

from tracking_sdg.qa import evaluate_episode


def _person(person_id: str, role: str, bbox=None, in_view: bool = True, is_target: bool = False):
    return {
        "person_id": person_id,
        "role": role,
        "bbox_2d": bbox if bbox is not None else [10.0, 10.0, 30.0, 60.0],
        "in_view": in_view,
        "is_target": is_target,
    }


def _write_episode(
    root: Path,
    frames: list[dict],
    metadata: dict | None = None,
    event_states: list[dict] | None = None,
) -> Path:
    episode_dir = root / "ep_fixture"
    annotations_dir = episode_dir / "annotations"
    annotations_dir.mkdir(parents=True)
    (episode_dir / "metadata.json").write_text(
        json.dumps(metadata or {"episode_id": "ep_fixture", "frame_count": len(frames), "width": 100, "height": 100}),
        encoding="utf-8",
    )
    (annotations_dir / "frame_labels.jsonl").write_text(
        "".join(json.dumps(frame) + "\n" for frame in frames),
        encoding="utf-8",
    )
    (annotations_dir / "event_state.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in (event_states or [])),
        encoding="utf-8",
    )
    return episode_dir


def _write_ira_files(
    episode_dir: Path,
    frame_count: int,
    *,
    camera_params_count: int | None = None,
    label_lines: list[str] | None = None,
) -> None:
    for name in ["rgb", "labels", "camera_params"]:
        (episode_dir / name).mkdir(parents=True, exist_ok=True)
    for frame_id in range(frame_count):
        stem = f"{frame_id:06d}"
        (episode_dir / "rgb" / f"{stem}.png").write_bytes(b"fake-png")
        label = label_lines[frame_id] if label_lines is not None else "0 0.500000 0.500000 0.200000 0.400000"
        (episode_dir / "labels" / f"{stem}.txt").write_text(label + "\n", encoding="utf-8")
    for frame_id in range(camera_params_count if camera_params_count is not None else frame_count):
        (episode_dir / "camera_params" / f"{frame_id:06d}.json").write_text("{}", encoding="utf-8")


def _valid_crossing_frames(count: int = 12) -> list[dict]:
    frames = []
    for frame_id in range(count):
        frames.append(
            {
                "episode_id": "ep_fixture",
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "crossing",
                "target_visible": True,
                "persons": [
                    _person("person_000", "target", [20.0, 10.0, 45.0, 70.0], is_target=True),
                    _person("person_001", "distractor", [55.0, 10.0, 75.0, 65.0]),
                    _person("person_002", "hard_negative", [48.0, 12.0, 68.0, 68.0]),
                ],
            }
        )
    return frames


def _valid_exit_reenter_frames(count: int = 12) -> list[dict]:
    frames = []
    for frame_id in range(count):
        target_visible = frame_id < 4 or frame_id >= 7
        persons = [
            _person("person_000", "target", [20.0, 10.0, 45.0, 70.0], in_view=target_visible, is_target=True),
            _person("person_001", "distractor", [55.0, 10.0, 75.0, 65.0], in_view=target_visible),
        ]
        if frame_id == 5:
            persons = [
                _person("person_000", "target", None, in_view=False, is_target=True),
                _person("person_001", "distractor", None, in_view=False),
            ]
        frames.append(
            {
                "episode_id": "ep_fixture",
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "exit_reenter",
                "target_visible": target_visible,
                "persons": persons,
            }
        )
    return frames


def test_episode_fails_if_no_target_visible_in_first_10_frames(tmp_path: Path):
    frames = _valid_crossing_frames()
    for frame in frames[:10]:
        frame["target_visible"] = False
        frame["persons"][0]["in_view"] = False
        frame["persons"][0]["bbox_2d"] = None
    episode_dir = _write_episode(tmp_path, frames)

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "target not visible in first 10 frames" in report.failures


def test_crossing_episode_fails_if_hard_negative_never_visible(tmp_path: Path):
    frames = _valid_crossing_frames()
    for frame in frames:
        frame["persons"][2]["in_view"] = False
        frame["persons"][2]["bbox_2d"] = None
    episode_dir = _write_episode(tmp_path, frames)

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "hard_negative never visible for crossing event" in report.failures


def test_episode_fails_if_any_frame_has_no_person_bbox(tmp_path: Path):
    frames = _valid_crossing_frames()
    for person in frames[5]["persons"]:
        person["in_view"] = False
        person["bbox_2d"] = None
    episode_dir = _write_episode(tmp_path, frames)

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "at least one frame has no visible person bbox" in report.failures


def test_exit_reenter_allows_short_no_visible_person_gap(tmp_path: Path):
    episode_dir = _write_episode(tmp_path, _valid_exit_reenter_frames())

    report = evaluate_episode(episode_dir)

    assert report.event_success_flag
    assert "at least one frame has no visible person bbox" not in report.failures


def test_valid_crossing_fixture_passes(tmp_path: Path):
    episode_dir = _write_episode(tmp_path, _valid_crossing_frames())

    report = evaluate_episode(episode_dir)

    assert report.event_success_flag
    assert report.frame_count == 12
    assert report.target_visible_ratio == 1.0
    assert report.num_distractors_visible == 1
    assert report.num_hard_negatives_visible == 1
    assert report.bbox_valid_ratio == 1.0
    assert report.failures == []


def test_ira_episode_fails_if_metadata_or_file_counts_do_not_match_frames(tmp_path: Path):
    frames = [
        {
            "episode_id": "ep_fixture",
            "frame_id": frame_id,
            "timestamp": frame_id / 30.0,
            "event_type": "ira_workstation",
            "target_visible": True,
            "persons": [_person("target_000", "target", [10.0, 10.0, 30.0, 60.0], is_target=True)],
        }
        for frame_id in range(2)
    ]
    episode_dir = _write_episode(
        tmp_path,
        frames,
        metadata={
            "episode_id": "ep_fixture",
            "source": "workstation_ira",
            "frame_count": 3,
            "empty_frames": 0,
            "width": 100,
            "height": 100,
        },
    )
    _write_ira_files(episode_dir, 2, camera_params_count=1)

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "metadata frame_count 3 does not match frame labels 2" in report.failures
    assert "camera_params file count 1 does not match frame labels 2" in report.failures


def test_ira_episode_fails_on_invalid_yolo_values_and_bbox_bounds(tmp_path: Path):
    frames = [
        {
            "episode_id": "ep_fixture",
            "frame_id": 0,
            "timestamp": 0.0,
            "event_type": "ira_workstation",
            "target_visible": True,
            "persons": [_person("target_000", "target", [-1.0, 10.0, 30.0, 60.0], is_target=True)],
        }
    ]
    episode_dir = _write_episode(
        tmp_path,
        frames,
        metadata={
            "episode_id": "ep_fixture",
            "source": "workstation_ira",
            "frame_count": 1,
            "empty_frames": 0,
            "width": 100,
            "height": 100,
        },
    )
    _write_ira_files(episode_dir, 1, label_lines=["0 1.200000 0.500000 0.200000 0.400000"])

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "frame 0 person target_000 bbox is outside image bounds 100x100" in report.failures
    assert "labels/000000.txt line 1 has YOLO values outside [0, 1]" in report.failures


def test_qa_passes_lost_reappear_intended_event_when_target_disappears_and_returns(tmp_path: Path):
    frames = []
    for frame_id in range(5):
        target_visible = frame_id not in {2, 3}
        persons = []
        if target_visible:
            persons.append(_person("target_000", "target", [20.0, 10.0, 45.0, 70.0], is_target=True))
        frames.append(
            {
                "episode_id": "ep_fixture",
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "ira_workstation",
                "target_visible": target_visible,
                "target_event_state": "out_of_view" if not target_visible else "visible",
                "persons": persons,
            }
        )
    episode_dir = _write_episode(
        tmp_path,
        frames,
        metadata={
            "episode_id": "ep_fixture",
            "source": "workstation_ira",
            "frame_count": 5,
            "empty_frames": 2,
            "width": 100,
            "height": 100,
            "intended_events": [{"type": "corner_disappear", "approx_frame_range": [2, 3]}],
        },
    )
    _write_ira_files(
        episode_dir,
        5,
        label_lines=[
            "0 0.500000 0.500000 0.200000 0.400000",
            "0 0.500000 0.500000 0.200000 0.400000",
            "",
            "",
            "0 0.500000 0.500000 0.200000 0.400000",
        ],
    )

    report = evaluate_episode(episode_dir)

    assert report.event_success_flag
    assert report.target_lost_frame_count == 2
    assert report.target_reappeared_after_loss is True
    assert report.intended_lost_event_success is True


def test_qa_fails_lost_reappear_intended_event_without_invisible_window(tmp_path: Path):
    frames = [
        {
            "episode_id": "ep_fixture",
            "frame_id": frame_id,
            "timestamp": frame_id / 30.0,
            "event_type": "ira_workstation",
            "target_visible": True,
            "target_event_state": "visible",
            "persons": [_person("target_000", "target", [20.0, 10.0, 45.0, 70.0], is_target=True)],
        }
        for frame_id in range(5)
    ]
    episode_dir = _write_episode(
        tmp_path,
        frames,
        metadata={
            "episode_id": "ep_fixture",
            "source": "workstation_ira",
            "frame_count": 5,
            "empty_frames": 0,
            "width": 100,
            "height": 100,
            "intended_events": [{"type": "corner_disappear", "approx_frame_range": [2, 3]}],
        },
    )
    _write_ira_files(episode_dir, 5)

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert report.target_lost_frame_count == 0
    assert report.target_reappeared_after_loss is False
    assert report.intended_lost_event_success is False
    assert "intended lost event corner_disappear has no target-invisible frame in [2, 3]" in report.failures


def test_qa_passes_partial_occlusion_when_target_bbox_area_drops_but_remains_visible(tmp_path: Path):
    frames = []
    for frame_id in range(9):
        bbox = [20.0, 10.0, 45.0, 70.0]
        if 4 <= frame_id <= 6:
            bbox = [20.0, 25.0, 45.0, 50.0]
        frames.append(
            {
                "episode_id": "ep_fixture",
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "ira_workstation",
                "target_visible": True,
                "target_event_state": "partial_occlusion" if 4 <= frame_id <= 6 else "visible",
                "persons": [_person("target_000", "target", bbox, is_target=True)],
            }
        )
    episode_dir = _write_episode(
        tmp_path,
        frames,
        metadata={
            "episode_id": "ep_fixture",
            "source": "workstation_ira",
            "frame_count": 9,
            "empty_frames": 0,
            "width": 100,
            "height": 100,
            "intended_events": [{"type": "partial_occlusion", "approx_frame_range": [4, 6]}],
        },
    )
    _write_ira_files(episode_dir, 9)

    report = evaluate_episode(episode_dir)

    assert report.event_success_flag
    assert report.intended_partial_occlusion_success is True
    assert report.partial_occlusion_area_ratio == 625.0 / 1500.0


def test_qa_fails_partial_occlusion_when_target_bbox_area_does_not_drop(tmp_path: Path):
    frames = [
        {
            "episode_id": "ep_fixture",
            "frame_id": frame_id,
            "timestamp": frame_id / 30.0,
            "event_type": "ira_workstation",
            "target_visible": True,
            "target_event_state": "visible",
            "persons": [_person("target_000", "target", [20.0, 10.0, 45.0, 70.0], is_target=True)],
        }
        for frame_id in range(9)
    ]
    episode_dir = _write_episode(
        tmp_path,
        frames,
        metadata={
            "episode_id": "ep_fixture",
            "source": "workstation_ira",
            "frame_count": 9,
            "empty_frames": 0,
            "width": 100,
            "height": 100,
            "intended_events": [{"type": "partial_occlusion", "approx_frame_range": [4, 6]}],
        },
    )
    _write_ira_files(episode_dir, 9)

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert report.intended_partial_occlusion_success is False
    assert report.partial_occlusion_area_ratio == 1.0
    assert "intended partial_occlusion has no material target bbox area drop in [4, 6]" in report.failures


def test_qa_passes_person_partial_occlusion_when_distractor_overlaps_target(tmp_path: Path):
    frames = []
    for frame_id in range(9):
        target_bbox = [20.0, 10.0, 45.0, 70.0]
        distractor_bbox = [70.0, 10.0, 90.0, 60.0]
        if 4 <= frame_id <= 6:
            target_bbox = [20.0, 25.0, 45.0, 50.0]
            distractor_bbox = [18.0, 15.0, 48.0, 58.0]
        frames.append(
            {
                "episode_id": "ep_fixture",
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "ira_workstation",
                "target_visible": True,
                "target_event_state": "partial_occlusion" if 4 <= frame_id <= 6 else "visible",
                "persons": [
                    _person("target_000", "target", target_bbox, is_target=True),
                    _person("distractor_001", "distractor", distractor_bbox),
                ],
            }
        )
    episode_dir = _write_episode(
        tmp_path,
        frames,
        metadata={
            "episode_id": "ep_fixture",
            "source": "workstation_ira",
            "frame_count": 9,
            "empty_frames": 0,
            "width": 100,
            "height": 100,
            "intended_events": [{"type": "person_partial_occlusion", "approx_frame_range": [4, 6]}],
        },
    )
    _write_ira_files(episode_dir, 9)

    report = evaluate_episode(episode_dir)

    assert report.event_success_flag
    assert report.intended_partial_occlusion_success is True
    assert report.partial_occlusion_area_ratio == 625.0 / 1500.0


def test_qa_fails_person_partial_occlusion_without_distractor_overlap(tmp_path: Path):
    frames = []
    for frame_id in range(9):
        target_bbox = [20.0, 10.0, 45.0, 70.0]
        if 4 <= frame_id <= 6:
            target_bbox = [20.0, 25.0, 45.0, 50.0]
        frames.append(
            {
                "episode_id": "ep_fixture",
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "ira_workstation",
                "target_visible": True,
                "target_event_state": "partial_occlusion" if 4 <= frame_id <= 6 else "visible",
                "persons": [
                    _person("target_000", "target", target_bbox, is_target=True),
                    _person("distractor_001", "distractor", [70.0, 10.0, 90.0, 60.0]),
                ],
            }
        )
    episode_dir = _write_episode(
        tmp_path,
        frames,
        metadata={
            "episode_id": "ep_fixture",
            "source": "workstation_ira",
            "frame_count": 9,
            "empty_frames": 0,
            "width": 100,
            "height": 100,
            "intended_events": [{"type": "person_partial_occlusion", "approx_frame_range": [4, 6]}],
        },
    )
    _write_ira_files(episode_dir, 9)

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert report.intended_partial_occlusion_success is False
    assert report.partial_occlusion_area_ratio == 625.0 / 1500.0
    assert "intended person_partial_occlusion has no visible non-target overlap in [4, 6]" in report.failures


def test_v2_qa_fails_partial_occlusion_when_active_frame_marked_visible(tmp_path: Path):
    frames = _v2_person_partial_occlusion_frames()
    for frame in frames:
        if 4 <= frame["frame_id"] <= 6:
            frame["target_event_state"] = "visible"
    episode_dir = _write_episode(tmp_path, frames, metadata=_v2_partial_metadata(len(frames)))
    _write_ira_files(episode_dir, len(frames))

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert report.intended_partial_occlusion_success is False
    assert "v2 frame 4 active person_partial_occlusion must use target_event_state partial_occluded" in report.failures


def test_v2_qa_fails_required_target_bbox_policy_without_visible_target_bbox(tmp_path: Path):
    frames = _v2_person_partial_occlusion_frames(count=12)
    frames[5]["persons"][0]["in_view"] = False
    frames[5]["persons"][0]["bbox_2d"] = None
    frames[5]["target_event_state"] = "partial_occluded"
    frames[5]["target_bbox_policy"] = "required"
    frames[5]["event_evidence"]["target_bbox_area"] = None
    episode_dir = _write_episode(tmp_path, frames, metadata=_v2_partial_metadata(len(frames)))
    _write_ira_files(episode_dir, len(frames))

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "v2 frame 5 target_bbox_policy required but no visible target bbox exists" in report.failures


def test_v2_qa_passes_consistent_person_partial_occlusion_metadata(tmp_path: Path):
    frames = _v2_person_partial_occlusion_frames()
    episode_dir = _write_episode(tmp_path, frames, metadata=_v2_partial_metadata(len(frames)))
    _write_ira_files(episode_dir, len(frames))

    report = evaluate_episode(episode_dir)

    assert report.event_success_flag
    assert report.intended_partial_occlusion_success is True


def test_v2_qa_passes_consistent_identity_interference_metadata(tmp_path: Path):
    frames = _v2_identity_interference_frames()
    episode_dir = _write_episode(tmp_path, frames, metadata=_v2_identity_metadata(len(frames)))
    _write_ira_files(episode_dir, len(frames))

    report = evaluate_episode(episode_dir)

    assert report.event_success_flag
    assert report.intended_identity_interference_success is True
    assert report.min_identity_confuser_distance_px == 60.0
    assert report.intended_partial_occlusion_success is None
    assert report.partial_occlusion_area_ratio is None


def test_v2_qa_fails_identity_interference_when_target_disappears(tmp_path: Path):
    frames = _v2_identity_interference_frames()
    frame = frames[8]
    frame["target_visible"] = False
    frame["target_event_state"] = "lost"
    frame["target_bbox_policy"] = "absent_unexpected"
    frame["event_evidence"]["target_bbox_area"] = None
    frame["event_evidence"]["visible_identity_confuser_ids"] = []
    frame["event_evidence"]["identity_confuser_count"] = 0
    frame["event_evidence"]["min_target_confuser_center_distance_px"] = None
    frame["persons"] = [person for person in frame["persons"] if not person.get("is_target")]
    episode_dir = _write_episode(tmp_path, frames, metadata=_v2_identity_metadata(len(frames)))
    _write_ira_files(episode_dir, len(frames))

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert report.intended_identity_interference_success is False
    assert "intended identity_interference should keep target visible in [5, 34]" in report.failures


def test_v2_qa_fails_identity_interference_when_confuser_is_too_far(tmp_path: Path):
    frames = _v2_identity_interference_frames(confuser_bbox=[280.0, 50.0, 330.0, 170.0])
    episode_dir = _write_episode(tmp_path, frames, metadata=_v2_identity_metadata(len(frames)))
    _write_ira_files(episode_dir, len(frames))

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert report.intended_identity_interference_success is False
    assert "intended identity_interference confuser distance exceeds 120.0 px in [5, 34]" in report.failures


def _v2_partial_metadata(frame_count: int) -> dict:
    return {
        "episode_id": "ep_fixture",
        "source": "workstation_ira",
        "annotation_schema_version": "tracking_sdg.v2",
        "frame_count": frame_count,
        "empty_frames": 0,
        "width": 100,
        "height": 100,
        "intended_events": [{"type": "person_partial_occlusion", "approx_frame_range": [4, 6]}],
    }


def _v2_person_partial_occlusion_frames(count: int = 9) -> list[dict]:
    frames = []
    for frame_id in range(count):
        target_bbox = [20.0, 10.0, 45.0, 70.0]
        distractor_bbox = [70.0, 10.0, 90.0, 60.0]
        active_events = []
        target_event_state = "visible"
        target_role = "none"
        distractor_role = "none"
        evidence = {
            "active_events": [],
            "target_bbox_area": 1500.0,
            "visible_non_target_overlap": False,
            "max_non_target_overlap_ratio": 0.0,
            "dynamic_occluder_ids": [],
            "visible_identity_confuser_ids": [],
            "identity_confuser_count": 0,
            "min_target_confuser_center_distance_px": None,
            "max_target_confuser_iou": 0.0,
        }
        if 4 <= frame_id <= 6:
            target_bbox = [20.0, 25.0, 45.0, 50.0]
            distractor_bbox = [18.0, 15.0, 48.0, 58.0]
            active_events = ["person_partial_occlusion"]
            target_event_state = "partial_occluded"
            target_role = "occluded_target"
            distractor_role = "dynamic_occluder"
            evidence = {
                "active_events": active_events,
                "target_bbox_area": 625.0,
                "visible_non_target_overlap": True,
                "max_non_target_overlap_ratio": 1.0,
                "dynamic_occluder_ids": ["distractor_001"],
                "visible_identity_confuser_ids": [],
                "identity_confuser_count": 0,
                "min_target_confuser_center_distance_px": None,
                "max_target_confuser_iou": 0.0,
            }
        frames.append(
            {
                "episode_id": "ep_fixture",
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "ira_workstation",
                "target_visible": True,
                "target_event_state": target_event_state,
                "target_bbox_policy": "required",
                "active_intended_events": active_events,
                "event_evidence": evidence,
                "persons": [
                    {
                        **_person("target_000", "target", target_bbox, is_target=True),
                        "occlusion_role": target_role,
                        "identity_role": "none",
                    },
                    {
                        **_person("distractor_001", "distractor", distractor_bbox),
                        "occlusion_role": distractor_role,
                        "identity_role": "none",
                    },
                ],
            }
        )
    return frames


def _v2_identity_metadata(frame_count: int) -> dict:
    return {
        "episode_id": "ep_fixture",
        "source": "workstation_ira",
        "annotation_schema_version": "tracking_sdg.v2",
        "frame_count": frame_count,
        "empty_frames": 0,
        "width": 400,
        "height": 220,
        "intended_events": [{"type": "identity_interference", "approx_frame_range": [5, 34]}],
    }


def _v2_identity_interference_frames(
    count: int = 40,
    confuser_bbox: list[float] | None = None,
) -> list[dict]:
    frames = []
    target_bbox = [100.0, 50.0, 150.0, 170.0]
    normal_confuser_bbox = [260.0, 50.0, 310.0, 170.0]
    active_confuser_bbox = confuser_bbox or [160.0, 50.0, 210.0, 170.0]
    for frame_id in range(count):
        is_active = 5 <= frame_id <= 34
        distractor_bbox = active_confuser_bbox if is_active else normal_confuser_bbox
        distance = abs(
            ((target_bbox[0] + target_bbox[2]) * 0.5)
            - ((distractor_bbox[0] + distractor_bbox[2]) * 0.5)
        )
        active_events = ["identity_interference"] if is_active else []
        target_identity_role = "tracked_target" if is_active else "none"
        distractor_identity_role = "identity_confuser" if is_active and distance <= 120.0 else "none"
        evidence = {
            "active_events": active_events,
            "target_bbox_area": 6000.0,
            "visible_non_target_overlap": False,
            "max_non_target_overlap_ratio": 0.0,
            "dynamic_occluder_ids": [],
            "visible_identity_confuser_ids": ["distractor_001"] if distractor_identity_role == "identity_confuser" else [],
            "identity_confuser_count": 1 if distractor_identity_role == "identity_confuser" else 0,
            "min_target_confuser_center_distance_px": distance if is_active else None,
            "max_target_confuser_iou": 0.0,
        }
        frames.append(
            {
                "episode_id": "ep_fixture",
                "frame_id": frame_id,
                "timestamp": frame_id / 30.0,
                "event_type": "ira_workstation",
                "target_visible": True,
                "target_event_state": "visible",
                "target_bbox_policy": "required",
                "active_intended_events": active_events,
                "event_evidence": evidence,
                "persons": [
                    {
                        **_person("target_000", "target", target_bbox, is_target=True),
                        "occlusion_role": "none",
                        "identity_role": target_identity_role,
                    },
                    {
                        **_person("distractor_001", "distractor", distractor_bbox),
                        "occlusion_role": "none",
                        "identity_role": distractor_identity_role,
                    },
                ],
            }
        )
    return frames


def test_v2_qa_fails_static_occlusion_without_static_occluder_metadata(tmp_path: Path):
    frames = _v2_static_occlusion_frames()
    metadata = _v2_static_occlusion_metadata(len(frames))
    metadata["occluders"] = []
    episode_dir = _write_episode(tmp_path, frames, metadata=metadata)
    _write_ira_files(
        episode_dir,
        len(frames),
        label_lines=[
            "0 0.500000 0.500000 0.200000 0.400000",
            "",
            "0 0.500000 0.500000 0.200000 0.400000",
        ],
    )

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "v2 static_occlusion requires a static_occluder metadata entry" in report.failures


def test_v2_qa_fails_static_occlusion_invisible_frame_marked_out_of_view(tmp_path: Path):
    frames = _v2_static_occlusion_frames()
    frames[1]["target_event_state"] = "out_of_view"
    episode_dir = _write_episode(tmp_path, frames, metadata=_v2_static_occlusion_metadata(len(frames)))
    _write_ira_files(
        episode_dir,
        len(frames),
        label_lines=[
            "0 0.500000 0.500000 0.200000 0.400000",
            "",
            "0 0.500000 0.500000 0.200000 0.400000",
        ],
    )

    report = evaluate_episode(episode_dir)

    assert not report.event_success_flag
    assert "v2 frame 1 active static_occlusion invisible target must use target_event_state fully_occluded" in report.failures


def _v2_static_occlusion_metadata(frame_count: int) -> dict:
    return {
        "episode_id": "ep_fixture",
        "source": "workstation_ira",
        "annotation_schema_version": "tracking_sdg.v2",
        "frame_count": frame_count,
        "empty_frames": 1,
        "width": 100,
        "height": 100,
        "occluders": [
            {
                "name": "column_001",
                "position": [1.0, 0.0, 0.8],
                "scale": [0.2, 0.2, 0.8],
                "semantic_role": "static_occluder",
                "collision": True,
                "blocks_navigation": True,
                "footprint_margin": 0.35,
            }
        ],
        "intended_events": [{"type": "static_occlusion", "approx_frame_range": [1, 1]}],
    }


def _v2_static_occlusion_frames() -> list[dict]:
    return [
        {
            "episode_id": "ep_fixture",
            "frame_id": 0,
            "timestamp": 0.0,
            "event_type": "ira_workstation",
            "target_visible": True,
            "target_event_state": "visible",
            "target_bbox_policy": "required",
            "active_intended_events": [],
            "event_evidence": {
                "active_events": [],
                "target_bbox_area": 1000.0,
                "visible_non_target_overlap": False,
                "max_non_target_overlap_ratio": 0.0,
                "dynamic_occluder_ids": [],
                "visible_identity_confuser_ids": [],
                "identity_confuser_count": 0,
                "min_target_confuser_center_distance_px": None,
                "max_target_confuser_iou": 0.0,
            },
            "persons": [
                {
                    **_person("target_000", "target", [10.0, 10.0, 30.0, 60.0], is_target=True, in_view=True),
                    "occlusion_role": "none",
                    "identity_role": "none",
                }
            ],
        },
        {
            "episode_id": "ep_fixture",
            "frame_id": 1,
            "timestamp": 1.0 / 30.0,
            "event_type": "ira_workstation",
            "target_visible": False,
            "target_event_state": "fully_occluded",
            "target_bbox_policy": "absent_expected",
            "active_intended_events": ["static_occlusion"],
            "event_evidence": {
                "active_events": ["static_occlusion"],
                "target_bbox_area": None,
                "visible_non_target_overlap": False,
                "max_non_target_overlap_ratio": 0.0,
                "dynamic_occluder_ids": [],
                "visible_identity_confuser_ids": [],
                "identity_confuser_count": 0,
                "min_target_confuser_center_distance_px": None,
                "max_target_confuser_iou": 0.0,
            },
            "persons": [],
        },
        {
            "episode_id": "ep_fixture",
            "frame_id": 2,
            "timestamp": 2.0 / 30.0,
            "event_type": "ira_workstation",
            "target_visible": True,
            "target_event_state": "reappearing",
            "target_bbox_policy": "required",
            "active_intended_events": [],
            "event_evidence": {
                "active_events": [],
                "target_bbox_area": 1000.0,
                "visible_non_target_overlap": False,
                "max_non_target_overlap_ratio": 0.0,
                "dynamic_occluder_ids": [],
                "visible_identity_confuser_ids": [],
                "identity_confuser_count": 0,
                "min_target_confuser_center_distance_px": None,
                "max_target_confuser_iou": 0.0,
            },
            "persons": [
                {
                    **_person("target_000", "target", [10.0, 10.0, 30.0, 60.0], is_target=True, in_view=True),
                    "occlusion_role": "none",
                    "identity_role": "none",
                }
            ],
        },
    ]
