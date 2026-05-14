import tracking_sdg.event_schema as event_schema

from tracking_sdg.event_schema import (
    apply_occlusion_roles,
    compute_event_evidence,
    select_target_bbox_policy,
    select_target_event_state,
)


def test_partial_occlusion_state_requires_target_bbox():
    state = select_target_event_state(
        target_visible=True,
        active_events=["person_partial_occlusion"],
        lost_target_previous_frame=False,
    )

    assert state == "partial_occluded"
    assert select_target_bbox_policy(state) == "required"


def test_out_of_view_state_expects_absent_target_bbox():
    state = select_target_event_state(
        target_visible=False,
        active_events=["out_of_view"],
        lost_target_previous_frame=False,
    )

    assert state == "out_of_view"
    assert select_target_bbox_policy(state) == "absent_expected"


def test_dynamic_occluder_role_and_evidence_are_derived_from_overlap():
    persons = [
        {
            "person_id": "target_000",
            "role": "target",
            "bbox_2d": [20.0, 20.0, 60.0, 100.0],
            "in_view": True,
            "is_target": True,
        },
        {
            "person_id": "Character_01",
            "role": "distractor",
            "bbox_2d": [40.0, 10.0, 80.0, 90.0],
            "in_view": True,
            "is_target": False,
        },
        {
            "person_id": "Character_02",
            "role": "distractor",
            "bbox_2d": [120.0, 10.0, 150.0, 80.0],
            "in_view": True,
            "is_target": False,
        },
    ]

    annotated = apply_occlusion_roles(persons, ["person_partial_occlusion"])
    evidence = compute_event_evidence(annotated, ["person_partial_occlusion"])

    roles = {person["person_id"]: person["occlusion_role"] for person in annotated}
    assert roles == {
        "target_000": "occluded_target",
        "Character_01": "dynamic_occluder",
        "Character_02": "none",
    }
    assert evidence["visible_non_target_overlap"] is True
    assert evidence["dynamic_occluder_ids"] == ["Character_01"]
    assert evidence["target_bbox_area"] == 3200.0
    assert round(evidence["max_non_target_overlap_ratio"], 3) == 0.438


def test_identity_interference_roles_and_evidence_are_derived_from_close_visible_confuser():
    persons = [
        {
            "person_id": "target_000",
            "role": "target",
            "bbox_2d": [100.0, 50.0, 150.0, 170.0],
            "in_view": True,
            "is_target": True,
        },
        {
            "person_id": "Character_01",
            "role": "distractor",
            "bbox_2d": [160.0, 50.0, 210.0, 170.0],
            "in_view": True,
            "is_target": False,
        },
        {
            "person_id": "Character_02",
            "role": "distractor",
            "bbox_2d": [320.0, 50.0, 370.0, 170.0],
            "in_view": True,
            "is_target": False,
        },
    ]

    annotated = event_schema.apply_identity_roles(persons, ["identity_interference"])
    evidence = compute_event_evidence(annotated, ["identity_interference"])

    roles = {person["person_id"]: person["identity_role"] for person in annotated}
    assert roles == {
        "target_000": "tracked_target",
        "Character_01": "identity_confuser",
        "Character_02": "none",
    }
    assert evidence["visible_identity_confuser_ids"] == ["Character_01"]
    assert evidence["identity_confuser_count"] == 1
    assert evidence["min_target_confuser_center_distance_px"] == 60.0
    assert evidence["max_target_confuser_iou"] == 0.0
