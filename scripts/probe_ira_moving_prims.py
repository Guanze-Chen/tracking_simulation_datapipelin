#!/usr/bin/env python3
"""Probe IRA character prims for per-frame world motion.

This wrapper keeps the official Agent SDG setup path, then replaces the
DataGeneration run loop with a short transform sampler. The goal is to find a
USD prim whose world transform follows the animated human.
"""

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
    spec = importlib.util.spec_from_file_location("isaacsim_agent_sdg_scheduler_probe", OFFICIAL_SCHEDULER)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load official scheduler from {OFFICIAL_SCHEDULER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _is_finite_vec3(value: Any) -> bool:
    return all(math.isfinite(float(value[index])) for index in range(3))


def _patch_probe_run_loop(output_json: Path, probe_frames: int, sample_every: int) -> None:
    import carb
    import omni.replicator.core as rep
    import omni.timeline
    import omni.usd
    from isaacsim.replicator.agent.core.data_generation.data_generation import DataGeneration
    from isaacsim.replicator.agent.core.stage_util import CharacterUtil

    keywords = (
        "character",
        "biped",
        "root",
        "pelvis",
        "hips",
        "skel",
        "body",
        "spine",
    )

    def is_candidate(prim, character_roots: list[str]) -> bool:
        path = str(prim.GetPath())
        lower_path = path.lower()
        if any(path == root or path.startswith(f"{root}/") for root in character_roots):
            return True
        return any(keyword in lower_path for keyword in keywords)

    def collect_candidates() -> list[Any]:
        stage = omni.usd.get_context().get_stage()
        roots = [str(prim.GetPath()) for prim in CharacterUtil.get_characters_root_in_stage()]
        candidates = []
        for prim in stage.Traverse():
            if not prim.IsValid():
                continue
            if is_candidate(prim, roots):
                candidates.append(prim)
        carb.log_info(f"[MovingPrimProbe] character roots: {roots}")
        carb.log_info(f"[MovingPrimProbe] candidate prim count: {len(candidates)}")
        return candidates

    def sample_prim(prim):
        matrix = omni.usd.get_world_transform_matrix(prim)
        translation = matrix.ExtractTranslation()
        if not _is_finite_vec3(translation):
            return None
        return [float(translation[0]), float(translation[1]), float(translation[2])]

    async def run_async(self, will_wait_until_complete):
        if self._init_recorder() == False:
            carb.log_error("[MovingPrimProbe] Init recorder failed.")
            self._clear_recorder()
            return

        timeline = omni.timeline.get_timeline_interface()
        candidates = collect_candidates()
        records: dict[str, dict[str, Any]] = {}

        for frame in range(probe_frames):
            await rep.orchestrator.step_async(pause_timeline=False, delta_time=1 / 30)
            if rep.orchestrator.get_is_stopped():
                break
            if frame % sample_every != 0:
                continue
            for prim in candidates:
                xyz = sample_prim(prim)
                if xyz is None:
                    continue
                path = str(prim.GetPath())
                record = records.setdefault(
                    path,
                    {
                        "path": path,
                        "type_name": prim.GetTypeName(),
                        "samples": [],
                    },
                )
                record["samples"].append({"frame": frame, "xyz": xyz})

        if not timeline.is_stopped():
            timeline.stop()
            timeline.commit()
        if will_wait_until_complete:
            await rep.orchestrator.wait_until_complete_async()
        self._clear_recorder()

        summary = []
        for record in records.values():
            samples = record["samples"]
            if len(samples) < 2:
                continue
            first = samples[0]["xyz"]
            last = samples[-1]["xyz"]
            dx = last[0] - first[0]
            dy = last[1] - first[1]
            dz = last[2] - first[2]
            max_step_xy = 0.0
            for left, right in zip(samples, samples[1:]):
                lx, ly, _ = left["xyz"]
                rx, ry, _ = right["xyz"]
                max_step_xy = max(max_step_xy, math.hypot(rx - lx, ry - ly))
            summary.append(
                {
                    "path": record["path"],
                    "type_name": record["type_name"],
                    "sample_count": len(samples),
                    "first_xyz": first,
                    "last_xyz": last,
                    "xy_displacement": math.hypot(dx, dy),
                    "z_displacement": abs(dz),
                    "max_step_xy": max_step_xy,
                    "samples": samples[:5] + samples[-5:] if len(samples) > 10 else samples,
                }
            )

        summary.sort(key=lambda item: item["xy_displacement"], reverse=True)
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps({"probe_frames": probe_frames, "candidates": summary}, indent=2), encoding="utf-8")
        carb.log_info(f"[MovingPrimProbe] wrote {output_json}")

    DataGeneration.run_async = run_async


def parse_wrapper_args(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--probe-output-json", required=True, type=Path)
    parser.add_argument("--probe-frames", default=90, type=int)
    parser.add_argument("--probe-sample-every", default=1, type=int)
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
        )

    scheduler.AgentSDG._enable_extensions = enable_extensions_and_patch
    sys.argv = [str(OFFICIAL_SCHEDULER), *remaining]
    scheduler.main()


if __name__ == "__main__":
    main()
