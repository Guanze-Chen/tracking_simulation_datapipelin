import json
from pathlib import Path

import numpy as np
from PIL import Image

from tracking_sdg.preview import build_ffmpeg_command, draw_frame_overlay, write_overlay_video


def _write_fixture_episode(root: Path) -> Path:
    episode_dir = root / "ep_preview"
    (episode_dir / "rgb").mkdir(parents=True)
    (episode_dir / "annotations").mkdir(parents=True)

    labels = []
    for frame_id in range(2):
        Image.fromarray(np.zeros((48, 64, 3), dtype=np.uint8)).save(episode_dir / "rgb" / f"{frame_id:06d}.png")
        labels.append(
            {
                "episode_id": "ep_preview",
                "frame_id": frame_id,
                "timestamp": frame_id / 15.0,
                "event_type": "crossing",
                "target_visible": True,
                "persons": [
                    {
                        "person_id": "person_000",
                        "role": "target",
                        "bbox_2d": [10.0, 12.0, 30.0, 36.0],
                        "in_view": True,
                        "is_target": True,
                    }
                ],
            }
        )

    (episode_dir / "annotations" / "frame_labels.jsonl").write_text(
        "".join(json.dumps(label) + "\n" for label in labels),
        encoding="utf-8",
    )
    (episode_dir / "metadata.json").write_text(
        json.dumps({"episode_id": "ep_preview", "width": 64, "height": 48, "frame_count": 2}),
        encoding="utf-8",
    )
    return episode_dir


def test_draw_frame_overlay_marks_bbox_pixels():
    image = Image.fromarray(np.zeros((48, 64, 3), dtype=np.uint8))
    label = {
        "frame_id": 0,
        "persons": [
            {
                "person_id": "person_000",
                "role": "target",
                "bbox_2d": [10.0, 12.0, 30.0, 36.0],
                "in_view": True,
                "is_target": True,
            }
        ],
    }

    overlaid = np.asarray(draw_frame_overlay(image, label))

    assert overlaid[12, 10].sum() > 0


def test_write_overlay_video_creates_mp4(tmp_path: Path):
    episode_dir = _write_fixture_episode(tmp_path)

    output_path = write_overlay_video(episode_dir, fps=15)

    assert output_path == episode_dir / "preview" / "overlay.mp4"
    assert output_path.exists()
    assert output_path.stat().st_size > 0


def test_build_ffmpeg_command_uses_libx264_and_yuv420p(tmp_path: Path):
    output_path = tmp_path / "overlay.mp4"

    command = build_ffmpeg_command(output_path=output_path, width=1280, height=720, fps=30)

    assert command[:2] == ["ffmpeg", "-y"]
    assert "-c:v" in command
    assert "libx264" in command
    assert "-pix_fmt" in command
    assert "yuv420p" in command
    assert str(output_path) == command[-1]
