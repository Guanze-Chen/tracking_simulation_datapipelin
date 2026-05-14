"""Conversion helpers for Replicator 2D boxes and YOLO labels."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class BoxXYXY:
    x_min: float
    y_min: float
    x_max: float
    y_max: float


def clip_box(box: BoxXYXY, width: int, height: int) -> BoxXYXY | None:
    x_min = max(0.0, min(float(width), box.x_min))
    y_min = max(0.0, min(float(height), box.y_min))
    x_max = max(0.0, min(float(width), box.x_max))
    y_max = max(0.0, min(float(height), box.y_max))
    if x_max <= x_min or y_max <= y_min:
        return None
    return BoxXYXY(x_min=x_min, y_min=y_min, x_max=x_max, y_max=y_max)


def to_yolo_line(class_id: int, box: BoxXYXY, width: int, height: int) -> str:
    clipped = clip_box(box, width, height)
    if clipped is None:
        raise ValueError("box has no visible area after clipping")
    cx = ((clipped.x_min + clipped.x_max) * 0.5) / width
    cy = ((clipped.y_min + clipped.y_max) * 0.5) / height
    bw = (clipped.x_max - clipped.x_min) / width
    bh = (clipped.y_max - clipped.y_min) / height
    return f"{class_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}"


def boxes_from_replicator_array(array: np.ndarray) -> list[BoxXYXY]:
    """Extract xyxy boxes from common Replicator bbox array formats."""
    if array.size == 0:
        return []

    if array.dtype.names:
        names = set(array.dtype.names)
        if {"x_min", "y_min", "x_max", "y_max"}.issubset(names):
            return [
                BoxXYXY(float(row["x_min"]), float(row["y_min"]), float(row["x_max"]), float(row["y_max"]))
                for row in array
            ]
        if {"x_min", "y_min", "width", "height"}.issubset(names):
            return [
                BoxXYXY(
                    float(row["x_min"]),
                    float(row["y_min"]),
                    float(row["x_min"] + row["width"]),
                    float(row["y_min"] + row["height"]),
                )
                for row in array
            ]

    numeric = np.asarray(array)
    if numeric.ndim == 1:
        numeric = numeric.reshape(1, -1)
    if numeric.shape[1] < 4:
        raise ValueError(f"bbox array must have at least 4 columns, got shape {numeric.shape}")
    return [BoxXYXY(float(row[0]), float(row[1]), float(row[2]), float(row[3])) for row in numeric]


def write_yolo_labels(path: Path, boxes: Iterable[BoxXYXY], width: int, height: int, class_id: int = 0) -> int:
    lines: list[str] = []
    for box in boxes:
        clipped = clip_box(box, width, height)
        if clipped is not None:
            lines.append(to_yolo_line(class_id, clipped, width, height))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return len(lines)

