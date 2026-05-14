#!/usr/bin/env python3
"""Probe IRA character runtime transforms through omni.anim.graph.core."""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any


OFFICIAL_SCHEDULER = Path("/data/cgz/isaacsim/tools/agent_sdg/sdg_scheduler.py")


def _load_official_scheduler():
    spec = importlib.util.spec_from_file_location("isaacsim_agent_sdg_scheduler_anim_graph_probe", OFFICIAL_SCHEDULER)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load official scheduler from {OFFICIAL_SCHEDULER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _vec3_to_list(value: Any) -> list[float]:
    return [float(value.x), float(value.y), float(value.z)]


def _quat_to_list(value: Any) -> list[float]:
    return [float(value.x), float(value.y), float(value.z), float(value.w)]


def _summarize_samples(samples: list[dict[str, Any]]) -> dict[str, Any]:
    if len(samples) < 2:
        return {
            "sample_count": len(samples),
            "xy_displacement": 0.0,
            "z_displacement": 0.0,
            "max_step_xy": 0.0,
            "samples": samples,
        }

    first = samples[0]["position"]
    last = samples[-1]["position"]
    max_step_xy = 0.0
    for left, right in zip(samples, samples[1:]):
        lx, ly, _ = left["position"]
        rx, ry, _ = right["position"]
        max_step_xy = max(max_step_xy, math.hypot(rx - lx, ry - ly))

    return {
        "sample_count": len(samples),
        "first_position": first,
        "last_position": last,
        "xy_displacement": math.hypot(last[0] - first[0], last[1] - first[1]),
        "z_displacement": abs(last[2] - first[2]),
        "max_step_xy": max_step_xy,
        "samples": samples[:5] + samples[-5:] if len(samples) > 10 else samples,
    }


def _patch_probe_run_loop(output_json: Path, probe_frames: int, sample_every: int, joints: list[str]) -> None:
    import carb
    import omni.anim.graph.core as ag
    import omni.replicator.core as rep
    import omni.timeline
    from isaacsim.replicator.agent.core.data_generation.data_generation import DataGeneration
    from isaacsim.replicator.agent.core.stage_util import CharacterUtil

    async def run_async(self, will_wait_until_complete):
        if self._init_recorder() == False:
            carb.log_error("[AnimGraphProbe] Init recorder failed.")
            self._clear_recorder()
            return

        timeline = omni.timeline.get_timeline_interface()
        records: dict[str, dict[str, Any]] = {}

        for frame in range(probe_frames):
            await rep.orchestrator.step_async(pause_timeline=False, delta_time=1 / 30)
            if rep.orchestrator.get_is_stopped():
                break
            if frame % sample_every != 0:
                continue

            skelroots = CharacterUtil.get_characters_skelroot_list()
            skelroot_paths = [str(prim.GetPath()) for prim in skelroots if prim is not None and prim.IsValid()]
            character_count = ag.get_character_count()
            carb.log_info(
                f"[AnimGraphProbe] frame={frame} skelroots={skelroot_paths} ag_character_count={character_count}"
            )

            for skelroot_path in skelroot_paths:
                character = ag.get_character(skelroot_path)
                key = f"character:{skelroot_path}"
                record = records.setdefault(
                    key,
                    {"kind": "character_world", "skelroot_path": skelroot_path, "samples": []},
                )
                if character is None:
                    record.setdefault("errors", []).append({"frame": frame, "error": "ag.get_character returned None"})
                    continue

                pos = carb.Float3(0.0, 0.0, 0.0)
                rot = carb.Float4(0.0, 0.0, 0.0, 0.0)
                ok = character.get_world_transform(pos, rot)
                if not ok:
                    record.setdefault("errors", []).append({"frame": frame, "error": "get_world_transform failed"})
                else:
                    record["samples"].append(
                        {"frame": frame, "position": _vec3_to_list(pos), "rotation_xyzw": _quat_to_list(rot)}
                    )

                for joint in joints:
                    joint_key = f"joint:{skelroot_path}:{joint}"
                    joint_record = records.setdefault(
                        joint_key,
                        {
                            "kind": "joint_world",
                            "skelroot_path": skelroot_path,
                            "joint": joint,
                            "samples": [],
                        },
                    )
                    joint_pos = carb.Float3(0.0, 0.0, 0.0)
                    joint_rot = carb.Float4(0.0, 0.0, 0.0, 0.0)
                    joint_ok = character.get_joint_transform(joint, joint_pos, joint_rot)
                    if not joint_ok:
                        joint_record.setdefault("errors", []).append(
                            {"frame": frame, "error": "get_joint_transform failed"}
                        )
                    else:
                        joint_record["samples"].append(
                            {
                                "frame": frame,
                                "position": _vec3_to_list(joint_pos),
                                "rotation_xyzw": _quat_to_list(joint_rot),
                            }
                        )

        if not timeline.is_stopped():
            timeline.stop()
            timeline.commit()
        if will_wait_until_complete:
            await rep.orchestrator.wait_until_complete_async()
        self._clear_recorder()

        results = []
        for key, record in records.items():
            summary = _summarize_samples(record.get("samples", []))
            result = {k: v for k, v in record.items() if k not in {"samples"}}
            result["key"] = key
            result.update(summary)
            results.append(result)
        results.sort(key=lambda item: item["xy_displacement"], reverse=True)

        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps({"probe_frames": probe_frames, "results": results}, indent=2), encoding="utf-8")
        carb.log_info(f"[AnimGraphProbe] wrote {output_json}")

    DataGeneration.run_async = run_async


def parse_wrapper_args(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--probe-output-json", required=True, type=Path)
    parser.add_argument("--probe-frames", default=90, type=int)
    parser.add_argument("--probe-sample-every", default=1, type=int)
    parser.add_argument(
        "--probe-joint",
        action="append",
        default=[],
        help="Joint name to sample. Can be passed multiple times.",
    )
    return parser.parse_known_args(argv)


def main() -> None:
    args, remaining = parse_wrapper_args(sys.argv[1:])
    scheduler = _load_official_scheduler()
    scheduler.APP_CONFIG = dict(
        scheduler.APP_CONFIG,
        width=640,
        height=360,
        multi_gpu=False,
        active_gpu=0,
        physics_gpu=0,
        max_gpu_count=1,
    )

    original_enable_extensions = scheduler.AgentSDG._enable_extensions

    def enable_extensions_and_patch(agent_sdg):
        original_enable_extensions(agent_sdg)
        _patch_probe_run_loop(
            output_json=args.probe_output_json,
            probe_frames=args.probe_frames,
            sample_every=max(1, args.probe_sample_every),
            joints=args.probe_joint or ["Hips", "Pelvis", "Spine", "L_Ankle", "R_Ankle"],
        )

    scheduler.AgentSDG._enable_extensions = enable_extensions_and_patch
    sys.argv = [str(OFFICIAL_SCHEDULER), *remaining]
    scheduler.main()


if __name__ == "__main__":
    main()
