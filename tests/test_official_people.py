from pathlib import Path

from tracking_sdg.official_people import (
    PeopleGoToCommand,
    format_goto_command,
    write_command_file,
)


def test_format_goto_command_supports_multiple_waypoints_and_final_yaw():
    command = PeopleGoToCommand(
        character_name="Character",
        waypoints=[(-1.0, 0.0, 0.0), (2.5, 1.25, 0.0)],
        final_yaw_deg=90.0,
    )

    assert format_goto_command(command) == "Character GoTo -1.000 0.000 0.000 2.500 1.250 0.000 90.000"


def test_write_command_file_adds_trailing_newline(tmp_path: Path):
    path = tmp_path / "cmd.txt"
    command = PeopleGoToCommand(character_name="Character", waypoints=[(1.0, 0.0, 0.0)], final_yaw_deg=None)

    write_command_file(path, [command])

    assert path.read_text(encoding="utf-8") == "Character GoTo 1.000 0.000 0.000 _\n"
