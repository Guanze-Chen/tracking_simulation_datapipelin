#!/usr/bin/env python3
"""Export accepted baseline QA summaries."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tracking_sdg.baseline_registry import BaselineRegistryError, summarize_registry, write_summary_json


def _event_text(events: list[dict]) -> str:
    chunks = []
    for event in events:
        start, end = event["frame_range"]
        chunks.append(f"{event['type']}[{start},{end}]")
    return ";".join(chunks)


def _print_table(summaries: list[dict]) -> None:
    print("id\tscenario_type\tqa\tframes\ttarget_visible_ratio\tevents\tpreview")
    for item in summaries:
        qa = item["qa"]
        status = "PASS" if qa["event_success_flag"] else "FAIL"
        print(
            "\t".join(
                [
                    str(item["id"]),
                    str(item["scenario_type"]),
                    status,
                    str(qa["frame_count"]),
                    f"{float(qa['target_visible_ratio']):.6f}",
                    _event_text(item["events"]),
                    str(item["paths"]["preview_path"]),
                ]
            )
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=PROJECT_ROOT / "configs_l2c" / "accepted_baselines.yaml")
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    try:
        summaries = summarize_registry(args.registry, project_root=args.project_root)
    except BaselineRegistryError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    _print_table(summaries)
    if args.output_json is not None:
        write_summary_json(args.output_json, summaries)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
