#!/usr/bin/env python3
"""Create a bbox overlay MP4 preview for a generated episode."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tracking_sdg.preview import write_overlay_video


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--fps", type=int, default=15)
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--backend", choices=("auto", "ffmpeg", "opencv"), default="auto")
    args = parser.parse_args()

    output_path = write_overlay_video(
        episode_dir=args.episode_dir,
        output_path=args.output,
        fps=args.fps,
        max_frames=args.max_frames,
        backend=args.backend,
    )
    print(f"PREVIEW_OK {output_path}", flush=True)


if __name__ == "__main__":
    main()
