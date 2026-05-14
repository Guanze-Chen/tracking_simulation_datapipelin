import json
from pathlib import Path

from PIL import Image

from tracking_sdg.ira_output import convert_ira_output_to_episode, load_ira_detections
from tracking_sdg.yolo import BoxXYXY


def test_load_ira_detections_prefers_agents(tmp_path: Path):
    path = tmp_path / "object_detection_00000.json"
    path.write_text(
        json.dumps(
            {
                "agents": {
                    "/World/Characters/Character": {
                        "label": {"id": "original_female_adult_police_03"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 925,
                                "y_min": 390,
                                "x_max": 988,
                                "y_max": 652,
                                "occlusionRatio": -1.0,
                            }
                        },
                    }
                },
                "objects": {
                    "/World/Characters/Character/mesh": {
                        "label": {"class": "character", "id": "duplicate"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 1,
                                "y_min": 2,
                                "x_max": 3,
                                "y_max": 4,
                            }
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    detections = load_ira_detections(path)

    assert len(detections) == 1
    assert detections[0].prim_path == "/World/Characters/Character"
    assert detections[0].label_id == "original_female_adult_police_03"
    assert detections[0].box == BoxXYXY(925.0, 390.0, 988.0, 652.0)


def test_convert_ira_output_to_episode_writes_yolo_and_frame_labels(tmp_path: Path):
    camera_dir = tmp_path / "writer" / "_World_Cameras_Camera"
    (camera_dir / "rgb").mkdir(parents=True)
    (camera_dir / "camera_params").mkdir()
    (camera_dir / "object_detection").mkdir()
    Image.new("RGB", (1920, 1080), color=(0, 0, 0)).save(camera_dir / "rgb" / "rgb_00000.png")
    (camera_dir / "camera_params" / "camera_params_00000.json").write_text(
        json.dumps({"renderProductResolution": [1920, 1080]}),
        encoding="utf-8",
    )
    (camera_dir / "object_detection" / "object_detection_00000.json").write_text(
        json.dumps(
            {
                "agents": {
                    "/World/Characters/Character": {
                        "label": {"id": "person_asset"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 960,
                                "y_min": 270,
                                "x_max": 1440,
                                "y_max": 810,
                                "occlusionRatio": 0.0,
                            }
                        },
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    metadata = convert_ira_output_to_episode(tmp_path / "writer", tmp_path / "episode", fps=30)

    assert metadata["frame_count"] == 1
    assert metadata["boxes"] == 1
    assert (tmp_path / "episode" / "rgb" / "000000.png").exists()
    assert (tmp_path / "episode" / "labels" / "000000.txt").read_text(encoding="utf-8") == (
        "0 0.625000 0.500000 0.250000 0.500000\n"
    )
    labels = (tmp_path / "episode" / "annotations" / "frame_labels.jsonl").read_text(encoding="utf-8").splitlines()
    frame = json.loads(labels[0])
    assert frame["persons"][0]["source_prim"] == "/World/Characters/Character"
    assert frame["persons"][0]["is_target"] is True


def test_convert_ira_output_to_episode_uses_explicit_target_character_name(tmp_path: Path):
    camera_dir = tmp_path / "writer" / "_World_Cameras_Camera"
    (camera_dir / "rgb").mkdir(parents=True)
    (camera_dir / "camera_params").mkdir()
    (camera_dir / "object_detection").mkdir()
    Image.new("RGB", (640, 360), color=(0, 0, 0)).save(camera_dir / "rgb" / "rgb_00000.png")
    (camera_dir / "camera_params" / "camera_params_00000.json").write_text(
        json.dumps({"renderProductResolution": [640, 360]}),
        encoding="utf-8",
    )
    (camera_dir / "object_detection" / "object_detection_00000.json").write_text(
        json.dumps(
            {
                "agents": {
                    "/World/Characters/Character_02": {
                        "label": {"id": "Character_02"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 10,
                                "y_min": 20,
                                "x_max": 110,
                                "y_max": 220,
                            }
                        },
                    },
                    "/World/Characters/Character_01": {
                        "label": {"id": "Character_01"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 300,
                                "y_min": 40,
                                "x_max": 420,
                                "y_max": 260,
                            }
                        },
                    },
                }
            }
        ),
        encoding="utf-8",
    )

    convert_ira_output_to_episode(
        tmp_path / "writer",
        tmp_path / "episode",
        fps=30,
        target_character_name="Character_01",
        distractor_character_names=["Character_02"],
    )

    labels = (tmp_path / "episode" / "annotations" / "frame_labels.jsonl").read_text(encoding="utf-8").splitlines()
    persons = json.loads(labels[0])["persons"]
    by_character = {person["source_label_id"]: person for person in persons}
    assert by_character["Character_01"]["is_target"] is True
    assert by_character["Character_01"]["role"] == "target"
    assert by_character["Character_01"]["person_id"] == "target_000"
    assert by_character["Character_02"]["is_target"] is False
    assert by_character["Character_02"]["role"] == "distractor"
    assert by_character["Character_02"]["person_id"] == "Character_02"


def test_convert_ira_output_to_episode_marks_lost_and_reappearing_event_states(tmp_path: Path):
    camera_dir = tmp_path / "writer" / "_World_Cameras_Camera"
    (camera_dir / "rgb").mkdir(parents=True)
    (camera_dir / "camera_params").mkdir()
    (camera_dir / "object_detection").mkdir()
    for frame_id in range(3):
        Image.new("RGB", (640, 360), color=(0, 0, 0)).save(camera_dir / "rgb" / f"rgb_{frame_id:05d}.png")
        (camera_dir / "camera_params" / f"camera_params_{frame_id:05d}.json").write_text(
            json.dumps({"renderProductResolution": [640, 360]}),
            encoding="utf-8",
        )

    visible_detection = {
        "agents": {
            "/World/Characters/Character_01": {
                "label": {"id": "Character_01"},
                "annotators": {
                    "bounding_box_2d_tight_fast": {
                        "x_min": 300,
                        "y_min": 40,
                        "x_max": 420,
                        "y_max": 260,
                    }
                },
            }
        }
    }
    (camera_dir / "object_detection" / "object_detection_00000.json").write_text(
        json.dumps(visible_detection),
        encoding="utf-8",
    )
    (camera_dir / "object_detection" / "object_detection_00001.json").write_text(
        json.dumps({"agents": {}}),
        encoding="utf-8",
    )
    (camera_dir / "object_detection" / "object_detection_00002.json").write_text(
        json.dumps(visible_detection),
        encoding="utf-8",
    )

    metadata = convert_ira_output_to_episode(
        tmp_path / "writer",
        tmp_path / "episode",
        fps=30,
        target_character_name="Character_01",
        intended_events=[{"type": "corner_disappear", "approx_frame_range": [1, 1]}],
    )

    frames = [
        json.loads(line)
        for line in (tmp_path / "episode" / "annotations" / "frame_labels.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert frames[0]["target_visible"] is True
    assert frames[0]["target_event_state"] == "visible"
    assert frames[1]["target_visible"] is False
    assert frames[1]["target_event_state"] == "out_of_view"
    assert frames[1]["target_bbox_policy"] == "absent_expected"
    assert frames[1]["active_intended_events"] == ["corner_disappear"]
    assert frames[1]["persons"] == []
    assert (tmp_path / "episode" / "labels" / "000001.txt").read_text(encoding="utf-8") == ""
    assert frames[2]["target_visible"] is True
    assert frames[2]["target_event_state"] == "reappearing"
    assert metadata["annotation_schema_version"] == "tracking_sdg.v2"


def test_convert_ira_output_to_episode_emits_v2_partial_occlusion_metadata(tmp_path: Path):
    camera_dir = tmp_path / "writer" / "_World_Cameras_Camera"
    (camera_dir / "rgb").mkdir(parents=True)
    (camera_dir / "camera_params").mkdir()
    (camera_dir / "object_detection").mkdir()
    Image.new("RGB", (640, 360), color=(0, 0, 0)).save(camera_dir / "rgb" / "rgb_00000.png")
    (camera_dir / "camera_params" / "camera_params_00000.json").write_text(
        json.dumps({"renderProductResolution": [640, 360]}),
        encoding="utf-8",
    )
    (camera_dir / "object_detection" / "object_detection_00000.json").write_text(
        json.dumps(
            {
                "agents": {
                    "/World/Characters/Character_Target": {
                        "label": {"id": "Character_Target"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 20,
                                "y_min": 20,
                                "x_max": 60,
                                "y_max": 100,
                            }
                        },
                    },
                    "/World/Characters/Character_Occluder": {
                        "label": {"id": "Character_Occluder"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 40,
                                "y_min": 10,
                                "x_max": 80,
                                "y_max": 90,
                            }
                        },
                    },
                }
            }
        ),
        encoding="utf-8",
    )

    metadata = convert_ira_output_to_episode(
        tmp_path / "writer",
        tmp_path / "episode",
        fps=30,
        target_character_name="Character_Target",
        distractor_character_names=["Character_Occluder"],
        intended_events=[{"type": "person_partial_occlusion", "approx_frame_range": [0, 0]}],
    )

    frame = json.loads(
        (tmp_path / "episode" / "annotations" / "frame_labels.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    roles = {person["person_id"]: person["occlusion_role"] for person in frame["persons"]}
    assert metadata["annotation_schema_version"] == "tracking_sdg.v2"
    assert "partial_occluded" in metadata["event_taxonomy"]["target_event_states"]
    assert frame["target_event_state"] == "partial_occluded"
    assert frame["target_bbox_policy"] == "required"
    assert frame["event_evidence"]["visible_non_target_overlap"] is True
    assert frame["event_evidence"]["dynamic_occluder_ids"] == ["Character_Occluder"]
    assert roles["target_000"] == "occluded_target"
    assert roles["Character_Occluder"] == "dynamic_occluder"


def test_convert_ira_output_to_episode_emits_identity_interference_metadata(tmp_path: Path):
    camera_dir = tmp_path / "writer" / "_World_Cameras_Camera"
    (camera_dir / "rgb").mkdir(parents=True)
    (camera_dir / "camera_params").mkdir()
    (camera_dir / "object_detection").mkdir()
    Image.new("RGB", (640, 360), color=(0, 0, 0)).save(camera_dir / "rgb" / "rgb_00000.png")
    (camera_dir / "camera_params" / "camera_params_00000.json").write_text(
        json.dumps({"renderProductResolution": [640, 360]}),
        encoding="utf-8",
    )
    (camera_dir / "object_detection" / "object_detection_00000.json").write_text(
        json.dumps(
            {
                "agents": {
                    "/World/Characters/Character_Target": {
                        "label": {"id": "Character_Target"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 100,
                                "y_min": 50,
                                "x_max": 150,
                                "y_max": 170,
                            }
                        },
                    },
                    "/World/Characters/Character_Confuser": {
                        "label": {"id": "Character_Confuser"},
                        "annotators": {
                            "bounding_box_2d_tight_fast": {
                                "x_min": 160,
                                "y_min": 50,
                                "x_max": 210,
                                "y_max": 170,
                            }
                        },
                    },
                }
            }
        ),
        encoding="utf-8",
    )

    metadata = convert_ira_output_to_episode(
        tmp_path / "writer",
        tmp_path / "episode",
        fps=30,
        target_character_name="Character_Target",
        distractor_character_names=["Character_Confuser"],
        intended_events=[{"type": "identity_interference", "approx_frame_range": [0, 0]}],
    )

    frame = json.loads(
        (tmp_path / "episode" / "annotations" / "frame_labels.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    identity_roles = {person["person_id"]: person["identity_role"] for person in frame["persons"]}
    occlusion_roles = {person["person_id"]: person["occlusion_role"] for person in frame["persons"]}
    assert "identity_interference" in frame["active_intended_events"]
    assert frame["target_event_state"] == "visible"
    assert frame["target_bbox_policy"] == "required"
    assert frame["event_evidence"]["visible_identity_confuser_ids"] == ["Character_Confuser"]
    assert frame["event_evidence"]["identity_confuser_count"] == 1
    assert frame["event_evidence"]["min_target_confuser_center_distance_px"] == 60.0
    assert identity_roles["target_000"] == "tracked_target"
    assert identity_roles["Character_Confuser"] == "identity_confuser"
    assert occlusion_roles["target_000"] == "none"
    assert occlusion_roles["Character_Confuser"] == "none"
    assert "identity_confuser" in metadata["event_taxonomy"]["person_identity_roles"]
