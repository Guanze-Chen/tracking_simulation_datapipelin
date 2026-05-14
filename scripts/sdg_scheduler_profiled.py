#!/usr/bin/env python3
"""Run the official Agent SDG scheduler with an explicit render size.

The Isaac Sim 4.5.0 workstation scheduler keeps SimulationApp width/height in
a module-level APP_CONFIG. This wrapper updates that config before delegating to
the official script, without modifying the Isaac Sim installation.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

OFFICIAL_SCHEDULER = Path("/data/cgz/isaacsim/tools/agent_sdg/sdg_scheduler.py")


def _load_official_scheduler():
    spec = importlib.util.spec_from_file_location("isaacsim_agent_sdg_scheduler", OFFICIAL_SCHEDULER)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load official scheduler from {OFFICIAL_SCHEDULER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _patch_preserve_command_files(scheduler) -> None:
    def preserve_existing_command_files(self):
        return None

    scheduler.AgentSDG._gen_random_commands = preserve_existing_command_files


def _patch_agent_render_product_resolution(width: int, height: int) -> None:
    import carb
    import omni.replicator.core as rep
    from isaacsim.core.utils import prims
    from isaacsim.replicator.agent.core.data_generation.data_generation import DataGeneration
    from isaacsim.replicator.agent.core.stage_util import RobotUtil

    def create_render_product_list(self):
        render_product_list = []
        for path in self._camera_path_list:
            render_product_list.append(rep.create.render_product(path, resolution=(width, height)))
        if self._write_robot_data:
            for camera in RobotUtil.get_n_robot_cameras(2):
                camera_path = prims.get_prim_path(camera)
                render_product_list.append(rep.create.render_product(camera_path, resolution=(width, height)))
        carb.log_info(f"Patched Agent SDG render product resolution to {width}x{height}")
        return render_product_list

    DataGeneration.create_render_product_list = create_render_product_list


def _parse_occluder_specs(values: list[str]) -> list[dict[str, object]]:
    specs: list[dict[str, object]] = []
    for value in values:
        spec = json.loads(value)
        if not isinstance(spec, dict):
            raise ValueError("occluder spec must be a JSON object")
        specs.append(_normalize_occluder_spec(spec))
    return specs


def _normalize_occluder_spec(spec: dict[str, object]) -> dict[str, object]:
    for key in ["name", "position", "scale", "color"]:
        if key not in spec:
            raise ValueError(f"occluder spec missing {key}")
    semantic_role = str(spec.get("semantic_role", "visual_occluder"))
    physical_default = semantic_role == "static_occluder"
    blocks_navigation = bool(spec.get("blocks_navigation", physical_default))
    return {
        "name": str(spec["name"]),
        "position": [float(value) for value in spec["position"]],
        "scale": [float(value) for value in spec["scale"]],
        "color": [float(value) for value in spec["color"]],
        "semantic_role": semantic_role,
        "collision": bool(spec.get("collision", physical_default)),
        "blocks_navigation": blocks_navigation,
        "footprint_margin": float(spec.get("footprint_margin", 0.35 if blocks_navigation else 0.0)),
    }


def _spawn_specs_from_command_file(command_file: Path) -> list[dict[str, object]]:
    specs: list[dict[str, object]] = []
    for raw_line in command_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 6 or parts[1] != "GoTo":
            continue
        coord_tokens = parts[2:-1]
        if len(coord_tokens) < 3 or len(coord_tokens) % 3 != 0:
            continue
        coords = [float(value) for value in coord_tokens]
        position = coords[:3]
        yaw_degrees = 0.0
        if len(coords) >= 6:
            dx = coords[3] - coords[0]
            dy = coords[4] - coords[1]
            if math.hypot(dx, dy) > 1e-6:
                yaw_degrees = math.degrees(math.atan2(dy, dx))
        specs.append(
            {
                "character_name": parts[0],
                "position": position,
                "yaw_degrees": yaw_degrees,
            }
        )
    return specs


def _patch_command_start_spawns(scheduler, command_file: Path | None) -> None:
    if command_file is None:
        return
    original_setup_sim = scheduler.AgentSDG._setup_sim

    async def setup_sim_with_command_start_spawns(self):
        await original_setup_sim(self)
        _apply_command_start_spawns(command_file)

    scheduler.AgentSDG._setup_sim = setup_sim_with_command_start_spawns


def _apply_command_start_spawns(command_file: Path) -> None:
    import carb
    import omni.anim.graph.core as ag
    from isaacsim.replicator.agent.core.stage_util import CharacterUtil
    from pxr import Gf

    spawn_specs = _spawn_specs_from_command_file(command_file)
    roots_by_name = {
        str(root.GetPath()).rsplit("/", 1)[-1]: root for root in CharacterUtil.get_characters_root_in_stage(count=32)
    }
    for spec in spawn_specs:
        character_name = str(spec["character_name"])
        root = roots_by_name.get(character_name)
        if root is None:
            carb.log_warn(f"Cannot apply command-start spawn; character not found: {character_name}")
            continue

        position = [float(value) for value in spec["position"]]
        yaw_degrees = float(spec["yaw_degrees"])
        yaw_radians = math.radians(yaw_degrees)
        translation = Gf.Vec3d(position[0], position[1], position[2])
        rotation = Gf.Rotation(Gf.Vec3d(0, 0, 1), yaw_degrees).GetQuat()

        translate_attr = root.GetAttribute("xformOp:translate")
        if translate_attr.IsValid():
            translate_attr.Set(translation)
        orient_attr = root.GetAttribute("xformOp:orient")
        if orient_attr.IsValid():
            current_orient = orient_attr.Get()
            if isinstance(current_orient, Gf.Quatf):
                imaginary = rotation.GetImaginary()
                orient_attr.Set(
                    Gf.Quatf(
                        float(rotation.GetReal()),
                        Gf.Vec3f(float(imaginary[0]), float(imaginary[1]), float(imaginary[2])),
                    )
                )
            else:
                orient_attr.Set(rotation)

        skelroot = CharacterUtil.get_character_skelroot_by_root(root)
        character = ag.get_character(str(skelroot.GetPath())) if skelroot is not None else None
        if character is not None:
            character.set_world_transform(
                carb.Float3(position[0], position[1], position[2]),
                carb.Float4(0.0, 0.0, math.sin(yaw_radians / 2.0), math.cos(yaw_radians / 2.0)),
            )


def _patch_occluder_injection(
    scheduler,
    occluder_specs: list[dict[str, object]],
    obstacle_report_path: Path | None = None,
) -> None:
    if not occluder_specs:
        return
    original_setup_sim = scheduler.AgentSDG._setup_sim

    async def setup_sim_with_occluders(self):
        await original_setup_sim(self)
        _create_occluder_prims(occluder_specs, obstacle_report_path)

    scheduler.AgentSDG._setup_sim = setup_sim_with_occluders


def _create_occluder_prims(
    occluder_specs: list[dict[str, object]],
    obstacle_report_path: Path | None = None,
) -> None:
    import omni.usd
    from pxr import Gf, UsdGeom, UsdPhysics

    stage = omni.usd.get_context().get_stage()
    UsdGeom.Xform.Define(stage, "/World/TrackingSDG")
    UsdGeom.Xform.Define(stage, "/World/TrackingSDG/Occluders")
    report_entries: list[dict[str, object]] = []
    for spec in occluder_specs:
        name = str(spec["name"])
        path = f"/World/TrackingSDG/Occluders/{name}"
        cube = UsdGeom.Cube.Define(stage, path)
        position = [float(value) for value in spec["position"]]
        scale = [float(value) for value in spec["scale"]]
        color = [float(value) for value in spec["color"]]
        cube.AddTranslateOp().Set(Gf.Vec3d(*position))
        cube.AddScaleOp().Set(Gf.Vec3f(*scale))
        cube.GetDisplayColorAttr().Set([Gf.Vec3f(*color)])
        collision_applied = False
        if bool(spec.get("collision", False)):
            UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
            collision_applied = True
        margin = float(spec.get("footprint_margin", 0.0))
        report_entries.append(
            {
                "name": name,
                "path": path,
                "semantic_role": str(spec.get("semantic_role", "visual_occluder")),
                "collision_requested": bool(spec.get("collision", False)),
                "collision_applied": collision_applied,
                "blocks_navigation": bool(spec.get("blocks_navigation", False)),
                "footprint_margin": margin,
                "footprint": {
                    "min_x": position[0] - scale[0] - margin,
                    "max_x": position[0] + scale[0] + margin,
                    "min_y": position[1] - scale[1] - margin,
                    "max_y": position[1] + scale[1] + margin,
                },
            }
        )
    if obstacle_report_path is not None:
        obstacle_report_path.parent.mkdir(parents=True, exist_ok=True)
        obstacle_report_path.write_text(json.dumps({"occluders": report_entries}, indent=2), encoding="utf-8")


def _patch_scripted_follow_camera(
    command_file: Path,
    follow_distance: float,
    camera_height: float,
    look_at_height: float,
    side_offset: float,
    target_forward_axis: str,
    follow_camera_mode: str,
    target_joint: str,
    follow_frame_lag: int,
    follow_lag_ramp_frames: int,
    stationary_lock_frames: int,
    stationary_movement_epsilon: float,
    max_forward_turn_degrees_per_frame: float,
) -> None:
    import carb
    import omni.anim.graph.core as ag
    import omni.replicator.core as rep
    import omni.timeline
    import omni.usd
    from isaacsim.replicator.agent.core.data_generation.data_generation import DataGeneration
    from isaacsim.replicator.agent.core.stage_util import CameraUtil, CharacterUtil
    from pxr import Gf

    from tracking_sdg.workstation_camera import (
        StationaryCameraLockState,
        ScriptedFollowCameraConfig,
        apply_stationary_camera_lock,
        camera_state_from_target_frame,
        camera_state_from_target,
        camera_state_for_frame,
        parse_axis_vector,
        parse_first_goto_command,
        select_lagged_target_frame,
        update_forward_from_motion,
    )

    command = parse_first_goto_command(command_file)
    local_forward = Gf.Vec3d(*parse_axis_vector(target_forward_axis))
    config = ScriptedFollowCameraConfig(
        follow_distance=follow_distance,
        camera_height=camera_height,
        look_at_height=look_at_height,
        side_offset=side_offset,
    )
    fallback_start = command.waypoints[0]
    fallback_end = command.waypoints[1] if len(command.waypoints) > 1 else (fallback_start[0] + 1.0, fallback_start[1], fallback_start[2])
    fallback_yaw = math.atan2(fallback_end[1] - fallback_start[1], fallback_end[0] - fallback_start[0])
    fallback_forward_xy = (math.cos(fallback_yaw), math.sin(fallback_yaw))
    last_joint_xy: tuple[float, float] | None = None
    joint_forward_xy: tuple[float, float] = fallback_forward_xy
    target_frame_history: list[tuple[tuple[float, float], tuple[float, float]]] = []
    stationary_lock_state = StationaryCameraLockState()
    character_trace_path = command_file.parent / "character_trace.jsonl"

    def write_character_trace(frame: int) -> None:
        trace_entries: list[dict[str, object]] = []
        for root in CharacterUtil.get_characters_root_in_stage(count=32):
            transform = omni.usd.get_world_transform_matrix(root)
            position = transform.ExtractTranslation()
            path = str(root.GetPath())
            entry: dict[str, object] = {
                "path": path,
                "name": path.rsplit("/", 1)[-1],
                "root_position": [float(position[0]), float(position[1]), float(position[2])],
            }
            skelroot = CharacterUtil.get_character_skelroot_by_root(root)
            character = ag.get_character(str(skelroot.GetPath())) if skelroot is not None else None
            if character is not None:
                joint_pos = carb.Float3(0.0, 0.0, 0.0)
                joint_rot = carb.Float4(0.0, 0.0, 0.0, 0.0)
                if character.get_joint_transform(target_joint, joint_pos, joint_rot):
                    entry["joint"] = target_joint
                    entry["joint_position"] = [float(joint_pos.x), float(joint_pos.y), float(joint_pos.z)]
            trace_entries.append(entry)
        with character_trace_path.open("a", encoding="utf-8") as trace_file:
            trace_file.write(json.dumps({"frame": frame, "characters": trace_entries}) + "\n")

    async def run_async(self, will_wait_until_complete):
        nonlocal last_joint_xy, joint_forward_xy, stationary_lock_state
        if self._init_recorder() == False:
            carb.log_error("Init recorder fails.")
            self._clear_recorder()
            return

        timeline = omni.timeline.get_timeline_interface()
        skip_frames = carb.settings.get_settings().get(
            "/persistent/exts/isaacsim.replicator.agent/skip_starting_frames"
        )
        total_frames = self._num_frames + skip_frames
        camera_prims = CameraUtil.get_cameras_in_stage()
        character_trace_path.write_text("", encoding="utf-8")
        for frame in range(total_frames):
            write_character_trace(frame)
            if camera_prims:
                characters = CharacterUtil.get_characters_root_in_stage(count=1)
                if follow_camera_mode == "target-root" and characters:
                    world_from_character = omni.usd.get_world_transform_matrix(characters[0])
                    target_pos = world_from_character.ExtractTranslation()
                    # IRA People asset conventions vary; keep the visual forward
                    # axis explicit instead of assuming a single local axis.
                    target_forward = world_from_character.TransformDir(local_forward)
                    target_xy = (float(target_pos[0]), float(target_pos[1]))
                    target_frame_history.append((target_xy, (float(target_forward[0]), float(target_forward[1]))))
                    lagged_target_xy, lagged_forward_xy = select_lagged_target_frame(
                        target_frame_history,
                        frame_lag=follow_frame_lag,
                        lag_ramp_frames=follow_lag_ramp_frames,
                    )
                    state = camera_state_from_target_frame(
                        lagged_target_xy,
                        forward_xy=lagged_forward_xy,
                        config=config,
                    )
                    state, stationary_lock_state = apply_stationary_camera_lock(
                        target_xy=target_xy,
                        camera_state=state,
                        lock_state=stationary_lock_state,
                        lock_frames=stationary_lock_frames,
                        movement_epsilon=stationary_movement_epsilon,
                    )
                elif follow_camera_mode == "target-joint" and characters:
                    skelroot = CharacterUtil.get_character_skelroot_by_root(characters[0])
                    character = ag.get_character(str(skelroot.GetPath())) if skelroot is not None else None
                    if character is None:
                        state = camera_state_for_frame(command.waypoints, frame=frame, total_frames=total_frames, config=config)
                    else:
                        joint_pos = carb.Float3(0.0, 0.0, 0.0)
                        joint_rot = carb.Float4(0.0, 0.0, 0.0, 0.0)
                        if character.get_joint_transform(target_joint, joint_pos, joint_rot):
                            target_xy = (float(joint_pos.x), float(joint_pos.y))
                            if last_joint_xy is not None:
                                joint_forward_xy = update_forward_from_motion(
                                    previous_forward_xy=joint_forward_xy,
                                    previous_target_xy=last_joint_xy,
                                    current_target_xy=target_xy,
                                    movement_epsilon=stationary_movement_epsilon,
                                    max_turn_degrees=max_forward_turn_degrees_per_frame,
                                )
                            last_joint_xy = target_xy
                            target_frame_history.append((target_xy, joint_forward_xy))
                            lagged_target_xy, lagged_forward_xy = select_lagged_target_frame(
                                target_frame_history,
                                frame_lag=follow_frame_lag,
                                lag_ramp_frames=follow_lag_ramp_frames,
                            )
                            state = camera_state_from_target_frame(
                                lagged_target_xy,
                                forward_xy=lagged_forward_xy,
                                config=config,
                            )
                            state, stationary_lock_state = apply_stationary_camera_lock(
                                target_xy=target_xy,
                                camera_state=state,
                                lock_state=stationary_lock_state,
                                lock_frames=stationary_lock_frames,
                                movement_epsilon=stationary_movement_epsilon,
                            )
                        else:
                            lagged_frame = max(0, frame - follow_frame_lag)
                            state = camera_state_for_frame(command.waypoints, frame=lagged_frame, total_frames=total_frames, config=config)
                else:
                    lagged_frame = max(0, frame - follow_frame_lag)
                    state = camera_state_for_frame(command.waypoints, frame=lagged_frame, total_frames=total_frames, config=config)
                self._place_scripted_camera(camera_prims[0], state)
            await rep.orchestrator.step_async(pause_timeline=False, delta_time=1 / 30)
            if rep.orchestrator.get_is_stopped():
                break

        if not timeline.is_stopped():
            timeline.stop()
            timeline.commit()
        if will_wait_until_complete:
            await rep.orchestrator.wait_until_complete_async()
        self._clear_recorder()

    def _place_scripted_camera(self, camera_prim, camera_dict):
        from isaacsim.core.utils.rotations import euler_to_rot_matrix
        from isaacsim.core.utils.rotations import lookat_to_quatf
        from isaacsim.replicator.agent.core.stage_util import CameraUtil
        from pxr import Gf
        import numpy as np

        ov_focal_length = camera_dict["focal_length"] * 0.0109140625
        ov_pos = Gf.Vec3d(camera_dict["x"], camera_dict["y"], camera_dict["height"])
        if "look_at_x" in camera_dict:
            look_at = Gf.Vec3d(camera_dict["look_at_x"], camera_dict["look_at_y"], camera_dict["look_at_height"])
            ov_rot = Gf.Quatd(lookat_to_quatf(look_at, ov_pos, Gf.Vec3d(0, 0, 1)))
            CameraUtil.set_camera(camera_prim, ov_pos, ov_rot, ov_focal_length)
            return

        yaw = camera_dict["yaw"]
        pitch = camera_dict["pitch"]
        np_mat_yaw = euler_to_rot_matrix(np.array([0, yaw, 0]), degrees=True, extrinsic=False)
        np_mat_pitch = euler_to_rot_matrix(np.array([-pitch, 0, 0]), degrees=True, extrinsic=False)
        np_mat_default = euler_to_rot_matrix(np.array([90, -90, 0]), degrees=True, extrinsic=False)
        rot_matrix = (
            Gf.Matrix3d(np_mat_pitch.T.tolist())
            * Gf.Matrix3d(np_mat_yaw.T.tolist())
            * Gf.Matrix3d(np_mat_default.T.tolist())
        )
        ov_rot = rot_matrix.ExtractRotation().GetQuat()
        CameraUtil.set_camera(camera_prim, ov_pos, ov_rot, ov_focal_length)

    DataGeneration._place_scripted_camera = _place_scripted_camera
    DataGeneration.run_async = run_async
    carb.log_info(
        f"Patched Agent SDG scripted follow camera from {command_file} "
        f"distance={follow_distance} height={camera_height} side_offset={side_offset} "
        f"target_forward_axis={target_forward_axis} follow_camera_mode={follow_camera_mode} "
        f"target_joint={target_joint} follow_frame_lag={follow_frame_lag} "
        f"follow_lag_ramp_frames={follow_lag_ramp_frames} "
        f"stationary_lock_frames={stationary_lock_frames} "
        f"stationary_movement_epsilon={stationary_movement_epsilon} "
        f"max_forward_turn_degrees_per_frame={max_forward_turn_degrees_per_frame}"
    )


def parse_wrapper_args(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--follow-camera", action="store_true")
    parser.add_argument("--follow-command-file", type=Path, default=None)
    parser.add_argument("--follow-distance", type=float, default=1.6)
    parser.add_argument("--camera-height", type=float, default=0.45)
    parser.add_argument("--look-at-height", type=float, default=1.2)
    parser.add_argument("--side-offset", type=float, default=0.0)
    parser.add_argument("--target-forward-axis", default="-Y", choices=["+X", "-X", "+Y", "-Y", "X", "Y"])
    parser.add_argument("--follow-camera-mode", default="waypoint", choices=["waypoint", "target-root", "target-joint"])
    parser.add_argument("--target-joint", default="Pelvis")
    parser.add_argument("--preserve-command-file", action="store_true")
    parser.add_argument("--follow-frame-lag", type=int, default=0)
    parser.add_argument("--follow-lag-ramp-frames", type=int, default=0)
    parser.add_argument("--stationary-lock-frames", type=int, default=0)
    parser.add_argument("--stationary-movement-epsilon", type=float, default=0.0)
    parser.add_argument("--max-forward-turn-degrees-per-frame", type=float, default=180.0)
    parser.add_argument("--occluder-spec", dest="occluder_specs", action="append", default=[])
    parser.add_argument("--obstacle-report-path", type=Path, default=None)
    parser.add_argument("--spawn-from-command-start", action="store_true")
    parser.add_argument("--spawn-command-file", type=Path, default=None)
    return parser.parse_known_args(argv)


def main() -> None:
    args, remaining = parse_wrapper_args(sys.argv[1:])
    if args.follow_frame_lag < 0:
        raise ValueError("--follow-frame-lag must be non-negative")
    if args.follow_lag_ramp_frames < 0:
        raise ValueError("--follow-lag-ramp-frames must be non-negative")
    if args.stationary_lock_frames < 0:
        raise ValueError("--stationary-lock-frames must be non-negative")
    if args.stationary_movement_epsilon < 0.0:
        raise ValueError("--stationary-movement-epsilon must be non-negative")
    if args.max_forward_turn_degrees_per_frame < 0.0:
        raise ValueError("--max-forward-turn-degrees-per-frame must be non-negative")
    if args.spawn_from_command_start and args.spawn_command_file is None:
        raise ValueError("--spawn-command-file is required when --spawn-from-command-start is set")
    scheduler = _load_official_scheduler()
    occluder_specs = _parse_occluder_specs(args.occluder_specs)
    scheduler.APP_CONFIG = dict(
        scheduler.APP_CONFIG,
        width=args.width,
        height=args.height,
        multi_gpu=False,
        active_gpu=0,
        physics_gpu=0,
        max_gpu_count=1,
    )
    if args.preserve_command_file:
        _patch_preserve_command_files(scheduler)
    _patch_occluder_injection(scheduler, occluder_specs, args.obstacle_report_path)
    if args.spawn_from_command_start:
        _patch_command_start_spawns(scheduler, args.spawn_command_file)

    original_enable_extensions = scheduler.AgentSDG._enable_extensions

    def enable_extensions_and_patch(agent_sdg):
        original_enable_extensions(agent_sdg)
        _patch_agent_render_product_resolution(args.width, args.height)
        if args.follow_camera:
            if args.follow_command_file is None:
                raise ValueError("--follow-command-file is required when --follow-camera is set")
            _patch_scripted_follow_camera(
                command_file=args.follow_command_file,
                follow_distance=args.follow_distance,
                camera_height=args.camera_height,
                look_at_height=args.look_at_height,
                side_offset=args.side_offset,
                target_forward_axis=args.target_forward_axis,
                follow_camera_mode=args.follow_camera_mode,
                target_joint=args.target_joint,
                follow_frame_lag=args.follow_frame_lag,
                follow_lag_ramp_frames=args.follow_lag_ramp_frames,
                stationary_lock_frames=args.stationary_lock_frames,
                stationary_movement_epsilon=args.stationary_movement_epsilon,
                max_forward_turn_degrees_per_frame=args.max_forward_turn_degrees_per_frame,
            )

    scheduler.AgentSDG._enable_extensions = enable_extensions_and_patch
    sys.argv = [str(OFFICIAL_SCHEDULER), *remaining]
    scheduler.main()


if __name__ == "__main__":
    main()
