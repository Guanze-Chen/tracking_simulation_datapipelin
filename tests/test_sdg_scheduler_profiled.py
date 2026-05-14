import importlib.util
from pathlib import Path
from types import SimpleNamespace


def load_profiled_scheduler_module():
    module_path = Path(__file__).resolve().parents[1] / "scripts" / "sdg_scheduler_profiled.py"
    spec = importlib.util.spec_from_file_location("sdg_scheduler_profiled_under_test", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_parse_wrapper_args_accepts_preserve_command_file():
    module = load_profiled_scheduler_module()

    args, remaining = module.parse_wrapper_args(
        [
            "--preserve-command-file",
            "--follow-frame-lag",
            "90",
            "--follow-lag-ramp-frames",
            "180",
            "--stationary-lock-frames",
            "60",
            "--stationary-movement-epsilon",
            "0.01",
            "--max-forward-turn-degrees-per-frame",
            "2.0",
            "--width",
            "640",
            "-c",
            "/tmp/config.yaml",
        ]
    )

    assert args.preserve_command_file is True
    assert args.follow_frame_lag == 90
    assert args.follow_lag_ramp_frames == 180
    assert args.stationary_lock_frames == 60
    assert args.stationary_movement_epsilon == 0.01
    assert args.max_forward_turn_degrees_per_frame == 2.0
    assert remaining == ["-c", "/tmp/config.yaml"]


def test_patch_preserve_command_files_disables_random_command_generation():
    module = load_profiled_scheduler_module()

    class AgentSDG:
        def __init__(self):
            self.random_commands_generated = False

        def _gen_random_commands(self):
            self.random_commands_generated = True

    scheduler = SimpleNamespace(AgentSDG=AgentSDG)

    module._patch_preserve_command_files(scheduler)
    agent_sdg = scheduler.AgentSDG()
    agent_sdg._gen_random_commands()

    assert agent_sdg.random_commands_generated is False


def test_parse_wrapper_args_accepts_occluder_specs():
    module = load_profiled_scheduler_module()

    args, remaining = module.parse_wrapper_args(
        [
            "--occluder-spec",
            '{"name":"panel_001","position":[1.5,-0.35,0.9],"scale":[0.08,1.0,1.8],"color":[0.08,0.08,0.08]}',
            "-c",
            "/tmp/config.yaml",
        ]
    )

    assert args.occluder_specs == [
        '{"name":"panel_001","position":[1.5,-0.35,0.9],"scale":[0.08,1.0,1.8],"color":[0.08,0.08,0.08]}'
    ]
    assert remaining == ["-c", "/tmp/config.yaml"]


def test_parse_wrapper_args_accepts_command_start_spawn():
    module = load_profiled_scheduler_module()

    args, remaining = module.parse_wrapper_args(
        [
            "--spawn-from-command-start",
            "--spawn-command-file",
            "/tmp/people_command.txt",
            "-c",
            "/tmp/config.yaml",
        ]
    )

    assert args.spawn_from_command_start is True
    assert args.spawn_command_file == Path("/tmp/people_command.txt")
    assert remaining == ["-c", "/tmp/config.yaml"]


def test_spawn_specs_from_command_file_use_first_waypoint(tmp_path: Path):
    module = load_profiled_scheduler_module()
    command_path = tmp_path / "people_command.txt"
    command_path.write_text(
        "\n".join(
            [
                "Character GoTo 0.000 0.000 0.000 3.000 0.000 0.000 _",
                "Character_01 GoTo 0.300 -1.000 0.000 0.300 1.000 0.000 _",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    specs = module._spawn_specs_from_command_file(command_path)

    assert specs == [
        {"character_name": "Character", "position": [0.0, 0.0, 0.0], "yaw_degrees": 0.0},
        {"character_name": "Character_01", "position": [0.3, -1.0, 0.0], "yaw_degrees": 90.0},
    ]


def test_parse_occluder_specs_validates_required_fields():
    module = load_profiled_scheduler_module()

    specs = module._parse_occluder_specs(
        ['{"name":"panel_001","position":[1,2,3],"scale":[0.1,0.2,0.3],"color":[0.4,0.5,0.6]}']
    )

    assert specs == [
        {
            "name": "panel_001",
            "position": [1.0, 2.0, 3.0],
            "scale": [0.1, 0.2, 0.3],
            "color": [0.4, 0.5, 0.6],
            "semantic_role": "visual_occluder",
            "collision": False,
            "blocks_navigation": False,
            "footprint_margin": 0.0,
        }
    ]


def test_parse_wrapper_args_accepts_obstacle_report_path():
    module = load_profiled_scheduler_module()

    args, remaining = module.parse_wrapper_args(
        [
            "--obstacle-report-path",
            "/tmp/episode/obstacle_report.json",
            "-c",
            "/tmp/config.yaml",
        ]
    )

    assert args.obstacle_report_path == Path("/tmp/episode/obstacle_report.json")
    assert remaining == ["-c", "/tmp/config.yaml"]


def test_normalize_occluder_spec_defaults_static_occluder_physical_fields():
    module = load_profiled_scheduler_module()

    spec = module._normalize_occluder_spec(
        {
            "name": "column_001",
            "position": [1.5, 0.0, 0.8],
            "scale": [0.18, 0.18, 0.8],
            "color": [0.08, 0.08, 0.08],
            "semantic_role": "static_occluder",
        }
    )

    assert spec["semantic_role"] == "static_occluder"
    assert spec["collision"] is True
    assert spec["blocks_navigation"] is True
    assert spec["footprint_margin"] == 0.35
