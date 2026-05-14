#!/usr/bin/env python3
"""
Standalone NavMesh bake probe for Isaac Sim 4.5.0 pip/conda.

Purpose:
  Isolate whether NavMesh baking itself works in the same runtime, without IRA/People.

Usage:
  conda activate isaaclab
  export OMNI_KIT_ACCEPT_EULA=YES

  python navmesh_bake_probe.py \
    -c /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/config.yaml \
    --height 1.8 --radius 0.35 --step 0.3 --slope 45 \
    --no_headless

If this succeeds but IRA still fails, the remaining issue is inside
isaacsim.replicator.agent.core.simulation setup logic rather than the USD/NavMesh itself.
"""

import argparse
import sys
import time
from pathlib import Path

import yaml

from isaacsim import SimulationApp


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("-c", "--config", required=True, help="IRA config.yaml containing scene.asset_path")
    p.add_argument("--height", type=float, default=1.8)
    p.add_argument("--radius", type=float, default=0.35)
    p.add_argument("--step", type=float, default=0.3)
    p.add_argument("--slope", type=float, default=45.0)
    p.add_argument("--no_headless", action="store_true", default=False)
    p.add_argument("--clean_user_config", action="store_true", default=False)
    return p.parse_args()


def enable_ext_exact_version(ext_manager, name, version="106.4.0"):
    candidates = [
        f"{name}-{version}",
        f"{name}-{version}+106.4.0.lx64.r.cp310",
        f"{name}-{version}+{version}.lx64.r.cp310",
    ]

    for ext_id in candidates:
        try:
            ext_manager.set_extension_enabled_immediate(ext_id, True)
            print(f"[ExtPin] requested exact: {ext_id}")
            return True
        except Exception as e:
            print(f"[ExtPin] direct exact failed: {ext_id}: {e}")

    try:
        for ext in ext_manager.get_extensions():
            pkg = ext.get("package", {}) if isinstance(ext, dict) else {}
            ext_name = ext.get("name") or pkg.get("name")
            ext_ver = str(ext.get("version") or pkg.get("version") or "")
            ext_id = ext.get("id") or ext.get("ext_id")
            if ext_name == name and ext_ver.startswith(version) and ext_id:
                ext_manager.set_extension_enabled_immediate(ext_id, True)
                print(f"[ExtPin] requested discovered exact: {ext_id} ({ext_name} {ext_ver})")
                return True
    except Exception as e:
        print(f"[ExtPin] discovery failed for {name} {version}: {e}")

    print(f"[ExtPin] WARNING: could not pin {name}=={version}")
    return False


def main():
    args = parse_args()

    cfg_path = Path(args.config).expanduser().resolve()
    cfg = yaml.safe_load(cfg_path.read_text())
    scene_path = Path(cfg["isaacsim.replicator.agent"]["scene"]["asset_path"]).expanduser().resolve()

    print(f"[Config] {cfg_path}")
    print(f"[Scene]  {scene_path}")
    print(f"[Exists] {scene_path.exists()}")
    if not scene_path.exists():
        return 2

    app_cfg = {
        "headless": not args.no_headless,
        "renderer": "RaytracedLighting",
    }
    if args.clean_user_config:
        app_cfg["extra_args"] = [
            "--/app/settings/loadUserConfig=false",
            "--/app/settings/persistent=false",
        ]

    sim_app = SimulationApp(app_cfg)

    try:
        import carb
        import omni.kit.app
        import omni.usd
        from pxr import UsdGeom

        ext_manager = omni.kit.app.get_app().get_extension_manager()

        # For Isaac Sim 4.5.0 IRA-compatible nav stack.
        enable_ext_exact_version(ext_manager, "omni.anim.navigation.schema", "106.4.0")
        enable_ext_exact_version(ext_manager, "omni.anim.navigation.core", "106.4.0")
        enable_ext_exact_version(ext_manager, "omni.anim.navigation.recast", "106.4.0")

        for _ in range(10):
            sim_app.update()

        import omni.anim.navigation.core as nav
        from omni.anim.navigation.core import NavMeshSettings

        settings = carb.settings.get_settings()
        settings.set(NavMeshSettings.AGENT_HEIGHT_SETTING_PATH, args.height)
        settings.set(NavMeshSettings.AGENT_RADIUS_SETTING_PATH, args.radius)
        settings.set(NavMeshSettings.AGENT_MAX_STEP_HEIGHT_SETTING_PATH, args.step)
        settings.set(NavMeshSettings.AGENT_MAX_FLOOR_SLOPE_SETTING_PATH, args.slope)

        print("[NavMeshSettings]")
        print(f"  height={args.height}, radius={args.radius}, step={args.step}, slope={args.slope}")
        print(f"  {NavMeshSettings.AGENT_HEIGHT_SETTING_PATH}={settings.get(NavMeshSettings.AGENT_HEIGHT_SETTING_PATH)}")
        print(f"  {NavMeshSettings.AGENT_RADIUS_SETTING_PATH}={settings.get(NavMeshSettings.AGENT_RADIUS_SETTING_PATH)}")
        print(f"  {NavMeshSettings.AGENT_MAX_STEP_HEIGHT_SETTING_PATH}={settings.get(NavMeshSettings.AGENT_MAX_STEP_HEIGHT_SETTING_PATH)}")
        print(f"  {NavMeshSettings.AGENT_MAX_FLOOR_SLOPE_SETTING_PATH}={settings.get(NavMeshSettings.AGENT_MAX_FLOOR_SLOPE_SETTING_PATH)}")

        ctx = omni.usd.get_context()
        print("[OpenStage] opening...")
        ok = ctx.open_stage(str(scene_path))
        print(f"[OpenStage] ok={ok}")
        for _ in range(60):
            sim_app.update()

        stage = ctx.get_stage()
        print(f"[Stage] defaultPrim={stage.GetDefaultPrim().GetPath() if stage and stage.GetDefaultPrim() else 'None'}")
        try:
            print(f"[Stage] upAxis={UsdGeom.GetStageUpAxis(stage)} metersPerUnit={UsdGeom.GetStageMetersPerUnit(stage)}")
        except Exception as e:
            print(f"[Stage] axis/meters failed: {e}")

        hits = []
        for prim in stage.Traverse():
            p = str(prim.GetPath())
            t = prim.GetTypeName()
            if "NavMesh" in p or "NavMesh" in t or "navmesh" in p.lower() or "navigation" in t.lower():
                hits.append((p, t))
        print(f"[NavMesh-related prims] count={len(hits)}")
        for p, t in hits:
            print(f"  {p}  type={t}")

        inav = nav.acquire_interface()
        try:
            print(f"[Navigation] cache_dir={inav.get_cache_dir()}")
        except Exception as e:
            print(f"[Navigation] get_cache_dir failed: {e}")

        try:
            inav.clear_cache_dir()
            print("[Navigation] clear_cache_dir ok")
        except Exception as e:
            print(f"[Navigation] clear_cache_dir failed: {e}")

        print("[Navigation] start_navmesh_baking_and_wait...")
        t0 = time.time()
        result = inav.start_navmesh_baking_and_wait()
        print(f"[Navigation] bake_result={result} elapsed={time.time()-t0:.2f}s")

        navmesh = inav.get_navmesh()
        print(f"[Navigation] get_navmesh={navmesh}")

        if navmesh is None:
            print("[RESULT] FAIL: baking returned no NavMesh")
            return 1

        # Print a few diagnostic properties if available.
        for name in [
            "get_agent_min_height",
            "get_agent_min_radius",
            "get_agent_max_radius",
            "get_agent_max_step_height",
            "get_agent_max_slope",
            "get_area_count",
        ]:
            try:
                print(f"[NavMesh] {name}={getattr(navmesh, name)()}")
            except Exception as e:
                print(f"[NavMesh] {name} failed: {e}")

        print("[RESULT] OK: standalone NavMesh baking succeeded")
        return 0

    finally:
        sim_app.close()


if __name__ == "__main__":
    raise SystemExit(main())
