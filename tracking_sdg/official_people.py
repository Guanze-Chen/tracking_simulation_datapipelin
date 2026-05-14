from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


Waypoint3D = tuple[float, float, float]


@dataclass(frozen=True)
class PeopleGoToCommand:
    character_name: str
    waypoints: Sequence[Waypoint3D]
    final_yaw_deg: float | None = None


def _format_float(value: float) -> str:
    return f"{float(value):.3f}"


def format_goto_command(command: PeopleGoToCommand) -> str:
    if not command.character_name:
        raise ValueError("character_name is required")
    if not command.waypoints:
        raise ValueError("at least one waypoint is required")

    values: list[str] = [command.character_name, "GoTo"]
    for waypoint in command.waypoints:
        if len(waypoint) != 3:
            raise ValueError("each waypoint must contain x, y, z")
        values.extend(_format_float(value) for value in waypoint)
    values.append("_" if command.final_yaw_deg is None else _format_float(command.final_yaw_deg))
    return " ".join(values)


def write_command_file(path: Path | str, commands: Iterable[PeopleGoToCommand]) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    lines = [format_goto_command(command) for command in commands]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output
