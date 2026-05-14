#!/usr/bin/env python3
"""Convert Workstation IRA output into the Tracking SDG episode/YOLO layout."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tracking_sdg.ira_output import convert_ira_output_to_episode
from tracking_sdg.preview import write_overlay_video


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--writer-dir", required=True, type=Path, help="IRA output root or camera writer directory.")
    parser.add_argument("--episode-dir", required=True, type=Path, help="Output episode directory.")
    parser.add_argument("--fps", default=30, type=int)
    parser.add_argument("--width", default=None, type=int)
    parser.add_argument("--height", default=None, type=int)
    parser.add_argument("--class-id", default=0, type=int)
    parser.add_argument("--write-preview", action="store_true", help="Write preview/overlay.mp4 after conversion.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    metadata = convert_ira_output_to_episode(
        writer_dir=args.writer_dir,
        episode_dir=args.episode_dir,
        fps=args.fps,
        width=args.width,
        height=args.height,
        class_id=args.class_id,
    )
    if args.write_preview:
        preview_path = write_overlay_video(args.episode_dir, fps=args.fps)
        metadata["preview_path"] = str(preview_path)
        (args.episode_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
