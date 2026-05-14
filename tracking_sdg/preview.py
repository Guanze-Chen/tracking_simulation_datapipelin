"""Preview rendering helpers for generated tracking episodes."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROLE_COLORS = {
    "target": (255, 48, 32),
    "hard_negative": (255, 190, 32),
    "distractor": (64, 132, 255),
}


def load_frame_labels(episode_dir: Path | str) -> list[dict[str, Any]]:
    path = Path(episode_dir) / "annotations" / "frame_labels.jsonl"
    with path.open("r", encoding="utf-8") as file:
        labels = [json.loads(line) for line in file if line.strip()]
    return sorted(labels, key=lambda item: int(item["frame_id"]))


def draw_frame_overlay(image: Image.Image, frame_label: dict[str, Any]) -> Image.Image:
    output = image.convert("RGB").copy()
    draw = ImageDraw.Draw(output)
    font = ImageFont.load_default()

    header = f"frame={frame_label.get('frame_id')} event={frame_label.get('event_type', '')}"
    draw.rectangle((4, 4, 4 + len(header) * 7, 20), fill=(0, 0, 0))
    draw.text((8, 7), header, fill=(255, 255, 255), font=font)

    for person in frame_label.get("persons", []):
        if not person.get("in_view") or person.get("bbox_2d") is None:
            continue
        x_min, y_min, x_max, y_max = [int(round(float(value))) for value in person["bbox_2d"]]
        role = person.get("role", "person")
        color = ROLE_COLORS.get(role, (255, 255, 255))
        width = 3 if person.get("is_target") else 2

        text = f"{person.get('person_id', '')} {role}"
        text_x = max(0, x_min)
        text_y = max(0, y_min - 14)
        text_w = min(output.width - 1, text_x + max(1, len(text)) * 7)
        draw.rectangle((text_x, text_y, text_w, text_y + 12), fill=(0, 0, 0))
        draw.text((text_x + 2, text_y + 1), text, fill=color, font=font)

        for offset in range(width):
            draw.rectangle((x_min - offset, y_min - offset, x_max + offset, y_max + offset), outline=color)

    return output


def build_ffmpeg_command(
    output_path: Path | str,
    width: int,
    height: int,
    fps: int,
    encoder: str = "libx264",
) -> list[str]:
    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        encoder,
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        str(output_path),
    ]


def _render_overlay_frames(episode_path: Path, labels: list[dict[str, Any]]) -> list[np.ndarray]:
    frames = []
    for label in labels:
        frame_path = episode_path / "rgb" / f"{int(label['frame_id']):06d}.png"
        image = Image.open(frame_path).convert("RGB")
        overlay = draw_frame_overlay(image, label)
        frames.append(np.asarray(overlay))
    return frames


def _write_overlay_video_ffmpeg(
    episode_path: Path,
    output: Path,
    labels: list[dict[str, Any]],
    fps: int,
    encoder: str = "libx264",
) -> None:
    frames = _render_overlay_frames(episode_path, labels)
    if not frames:
        raise ValueError(f"no frames to write for {episode_path}")

    height, width = frames[0].shape[:2]
    command = build_ffmpeg_command(output_path=output, width=width, height=height, fps=fps, encoder=encoder)
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert process.stdin is not None
        for frame in frames:
            process.stdin.write(np.ascontiguousarray(frame).tobytes())
        process.stdin.close()
        stderr = process.stderr.read().decode("utf-8", errors="replace") if process.stderr else ""
        return_code = process.wait()
    finally:
        if process.poll() is None:
            process.kill()

    if return_code != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {return_code}: {stderr}")


def _write_overlay_video_opencv(episode_path: Path, output: Path, labels: list[dict[str, Any]], fps: int) -> None:
    frames = _render_overlay_frames(episode_path, labels)
    if not frames:
        raise ValueError(f"no frames to write for {episode_path}")

    height, width = frames[0].shape[:2]
    writer = cv2.VideoWriter(
        str(output),
        cv2.VideoWriter_fourcc(*"mp4v"),
        float(fps),
        (width, height),
    )
    if not writer.isOpened():
        raise RuntimeError(f"failed to open video writer for {output}")

    try:
        for frame_rgb in frames:
            frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
            writer.write(frame_bgr)
    finally:
        writer.release()


def write_overlay_video(
    episode_dir: Path | str,
    output_path: Path | str | None = None,
    fps: int = 15,
    max_frames: int | None = None,
    backend: str = "auto",
) -> Path:
    episode_path = Path(episode_dir)
    labels = load_frame_labels(episode_path)
    if max_frames is not None:
        labels = labels[:max_frames]
    if not labels:
        raise ValueError(f"no frame labels found in {episode_path}")

    output = Path(output_path) if output_path is not None else episode_path / "preview" / "overlay.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)

    if backend not in {"auto", "ffmpeg", "opencv"}:
        raise ValueError(f"unknown preview backend: {backend}")

    if backend in {"auto", "ffmpeg"} and shutil.which("ffmpeg"):
        _write_overlay_video_ffmpeg(episode_path, output, labels, fps=fps)
        return output
    if backend == "ffmpeg":
        raise RuntimeError("ffmpeg backend requested but ffmpeg was not found")

    _write_overlay_video_opencv(episode_path, output, labels, fps=fps)

    return output
