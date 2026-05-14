"""Scenario-set runner for Workstation IRA Task F episodes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tracking_sdg.qa import EpisodeQAReport, evaluate_episode
from tracking_sdg.route_templates import build_people_commands
from tracking_sdg.scenario_spec import EpisodeSpec, ScenarioSetSpec
from tracking_sdg.workstation_pipeline import WorkstationIraEpisodeRequest, run_workstation_ira_episode


def build_episode_request(scenario_set: ScenarioSetSpec, episode: EpisodeSpec) -> WorkstationIraEpisodeRequest:
    follow_camera = scenario_set.follow_camera
    commands = build_people_commands(episode)
    return WorkstationIraEpisodeRequest(
        episode_id=episode.episode_id,
        work_dir=scenario_set.work_root / episode.episode_id,
        episode_dir=scenario_set.output_root / "episodes" / episode.episode_id,
        commands=commands,
        simulation_length=scenario_set.render.simulation_length,
        fps=scenario_set.render.fps,
        render_width=scenario_set.render.width,
        render_height=scenario_set.render.height,
        seed=scenario_set.render.seed,
        character_num=episode.character_num,
        follow_camera=follow_camera.enabled,
        follow_distance=follow_camera.follow_distance,
        camera_height=follow_camera.camera_height,
        look_at_height=follow_camera.look_at_height,
        side_offset=follow_camera.side_offset,
        target_forward_axis=follow_camera.target_forward_axis,
        follow_camera_mode=follow_camera.mode,
        target_joint=follow_camera.target_joint,
        follow_frame_lag=follow_camera.follow_frame_lag,
        follow_lag_ramp_frames=follow_camera.follow_lag_ramp_frames,
        stationary_lock_frames=follow_camera.stationary_lock_frames,
        stationary_movement_epsilon=follow_camera.stationary_movement_epsilon,
        max_forward_turn_degrees_per_frame=follow_camera.max_forward_turn_degrees_per_frame,
        target_character_name=commands[0].character_name,
        distractor_character_names=tuple(command.character_name for command in commands[1:]),
        occluders=tuple(occluder_metadata(episode)),
        intended_events=tuple(scenario_metadata(scenario_set, episode)["intended_events"]),
    )


def occluder_metadata(episode: EpisodeSpec) -> list[dict[str, Any]]:
    return [
        {
            "name": item.name,
            "position": list(item.position),
            "scale": list(item.scale),
            "color": list(item.color),
            "semantic_role": item.semantic_role,
            "collision": item.collision,
            "blocks_navigation": item.blocks_navigation,
            "footprint_margin": item.footprint_margin,
        }
        for item in episode.occluders
    ]


def scenario_metadata(scenario_set: ScenarioSetSpec, episode: EpisodeSpec) -> dict[str, Any]:
    commands = build_people_commands(episode)
    return {
        "scenario_set_id": scenario_set.scenario_set_id,
        "scenario_type": episode.scenario_type,
        "route_template": episode.route_template,
        "target_id": "target_000",
        "target_character_name": commands[0].character_name,
        "distractor_ids": [command.character_name for command in commands[1:]],
        "configured_target_character_name": episode.target_character_name,
        "configured_distractor_ids": episode.distractor_ids,
        "occluders": occluder_metadata(episode),
        "intended_events": [
            {
                "type": event.type,
                "approx_frame_range": list(event.approx_frame_range) if event.approx_frame_range else None,
            }
            for event in episode.intended_events
        ],
    }


def merge_episode_metadata(episode_dir: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    metadata_path = episode_dir / "metadata.json"
    existing = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    existing.update(metadata)
    metadata_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return existing


def qa_summary(report: EpisodeQAReport) -> dict[str, Any]:
    return {
        "qa_pass": report.event_success_flag,
        "frame_count": report.frame_count,
        "target_visible_ratio": report.target_visible_ratio,
        "empty_frame_ratio": report.empty_frame_ratio,
        "bbox_valid_ratio": report.bbox_valid_ratio,
        "failures": report.failures,
    }


def dataset_summary_entry(
    scenario_set: ScenarioSetSpec,
    episode: EpisodeSpec,
    report: EpisodeQAReport,
    preview_path: str | None,
) -> dict[str, Any]:
    summary = qa_summary(report)
    return {
        "episode_id": episode.episode_id,
        "episode_dir": str(scenario_set.output_root / "episodes" / episode.episode_id),
        "scenario_type": episode.scenario_type,
        "route_template": episode.route_template,
        "qa_pass": summary["qa_pass"],
        "frame_count": summary["frame_count"],
        "target_visible_ratio": summary["target_visible_ratio"],
        "empty_frame_ratio": summary["empty_frame_ratio"],
        "bbox_valid_ratio": summary["bbox_valid_ratio"],
        "preview_path": preview_path,
        "failures": summary["failures"],
    }


def write_dataset_summaries(
    output_root: Path,
    scenario_set_id: str,
    entries: list[dict[str, Any]],
) -> tuple[Path, Path]:
    output_root.mkdir(parents=True, exist_ok=True)
    json_path = output_root / "dataset_summary.json"
    md_path = output_root / "dataset_summary.md"
    pass_count = sum(1 for entry in entries if entry.get("qa_pass"))
    payload = {
        "scenario_set_id": scenario_set_id,
        "episode_count": len(entries),
        "pass_count": pass_count,
        "fail_count": len(entries) - pass_count,
        "episodes": entries,
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    md_path.write_text(_render_summary_markdown(payload), encoding="utf-8")
    return json_path, md_path


def run_scenario_set(
    scenario_set: ScenarioSetSpec,
    run_isaac: bool,
    convert_existing_output: bool = False,
    skip_existing: bool = False,
    write_preview: bool = True,
    stop_on_failure: bool = False,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for episode in scenario_set.episodes:
        request = build_episode_request(scenario_set, episode)
        metadata_path = request.episode_dir / "metadata.json"
        if not (skip_existing and metadata_path.exists()):
            run_workstation_ira_episode(
                request,
                run_isaac=run_isaac,
                convert_output=run_isaac or convert_existing_output,
                write_preview=write_preview,
            )
        if run_isaac or metadata_path.exists():
            metadata = merge_episode_metadata(request.episode_dir, scenario_metadata(scenario_set, episode))
            report = evaluate_episode(request.episode_dir)
            report_payload = qa_summary(report)
            metadata["qa_summary"] = report_payload
            metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
            entries.append(dataset_summary_entry(scenario_set, episode, report, metadata.get("preview_path")))
            if stop_on_failure and not report.event_success_flag:
                break
        else:
            entries.append(
                {
                    "episode_id": episode.episode_id,
                    "episode_dir": str(request.episode_dir),
                    "scenario_type": episode.scenario_type,
                    "route_template": episode.route_template,
                    "qa_pass": None,
                    "frame_count": None,
                    "target_visible_ratio": None,
                    "empty_frame_ratio": None,
                    "bbox_valid_ratio": None,
                    "preview_path": None,
                    "failures": ["dry run: episode was not generated"],
                    "command": request_command_preview(request),
                }
            )
    write_dataset_summaries(scenario_set.output_root, scenario_set.scenario_set_id, entries)
    return entries


def request_command_preview(request: WorkstationIraEpisodeRequest) -> dict[str, Any]:
    return {
        "episode_id": request.episode_id,
        "work_dir": str(request.work_dir),
        "episode_dir": str(request.episode_dir),
        "characters": [command.character_name for command in request.commands],
        "follow_camera_mode": request.follow_camera_mode,
        "target_joint": request.target_joint,
    }


def _render_summary_markdown(payload: dict[str, Any]) -> str:
    lines = [
        f"# {payload['scenario_set_id']} Dataset Summary",
        "",
        f"Pass: {payload['pass_count']}/{payload['episode_count']}",
        "",
        "| Episode | Status | Frames | Target Visible | Empty Frames | BBox Valid | Preview |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for entry in payload["episodes"]:
        status = "PASS" if entry.get("qa_pass") else ("PENDING" if entry.get("qa_pass") is None else "FAIL")
        lines.append(
            "| {episode_id} | {status} | {frame_count} | {target_visible_ratio} | {empty_frame_ratio} | "
            "{bbox_valid_ratio} | {preview_path} |".format(status=status, **entry)
        )
    lines.append("")
    return "\n".join(lines)
