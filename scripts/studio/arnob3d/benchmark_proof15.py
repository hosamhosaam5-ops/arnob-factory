#!/usr/bin/env python3
"""Build the Proof 1.5 render-benchmark table (Markdown + JSON).

Reads one result directory per benchmark setting.  Each directory holds
either a single ``render-timings.json`` (written by zaatar_blender.py)
or one ``render-timings.json`` per rendered still in subdirectories
(``frame-XXXX/render-timings.json``), which are merged.  Settings are
defined by the caller (the workflow), e.g.::

    benchmark_proof15.py \
        --setting s16-r100-b12=proof15-out/benchmark/s16-r100-b12 \
        --setting s8-r100-b6=proof15-out/benchmark/s8-r100-b6 \
        --out-md proof15-out/benchmark.md \
        --out-json proof15-out/benchmark.json

Samples / resolution / bounces are taken from render-timings.json when
present (``samples``, ``resolutionPercent``, ``bounces``) and otherwise
parsed from the setting label (``s<samples>-r<resolution>-b<bounces>``).
The first setting is the baseline for the relative-speed column, and
the full-clip estimate extrapolates the mean to a 5 s clip at 24 fps
(120 frames).
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

CLIP_FRAMES = 120  # 5.0 s at 24 fps
LABEL_RE = re.compile(r"s(?P<samples>\d+)-r(?P<resolution>\d+)-b(?P<bounces>\d+)")


def load_timings(directory: Path) -> list[dict]:
    """Merge every render-timings.json in a setting directory."""
    candidates = [directory / "render-timings.json"]
    candidates += sorted(directory.glob("*/render-timings.json"))
    reports = []
    for path in candidates:
        if path.is_file():
            reports.append(json.loads(path.read_text(encoding="utf-8")))
    if not reports:
        raise FileNotFoundError(f"no render-timings.json under {directory}")
    return reports


def summarise(label: str, directory: Path) -> dict:
    reports = load_timings(directory)
    timings = [entry for report in reports for entry in report.get("timings", [])]
    if not timings:
        raise ValueError(f"no frame timings under {directory}")
    seconds = [float(entry["seconds"]) for entry in timings]
    first = reports[0]
    label_match = LABEL_RE.search(label)

    def setting_value(key: str, label_key: str):
        if first.get(key) is not None:
            return first[key]
        return int(label_match.group(label_key)) if label_match else None

    mean = statistics.fmean(seconds)
    return {
        "setting": label,
        "samples": setting_value("samples", "samples"),
        "resolutionPercent": setting_value("resolutionPercent", "resolution"),
        "bounces": setting_value("bounces", "bounces"),
        "blenderVersion": first.get("blenderVersion"),
        "framesRendered": len(seconds),
        "frames": [entry.get("frame") for entry in timings],
        "meanSecondsPerFrame": round(mean, 3),
        "medianSecondsPerFrame": round(statistics.median(seconds), 3),
        "minSecondsPerFrame": round(min(seconds), 3),
        "maxSecondsPerFrame": round(max(seconds), 3),
        "totalRenderSeconds": round(sum(seconds), 3),
        "estimatedClipSeconds120Frames": round(mean * CLIP_FRAMES, 1),
        "timings": timings,
    }


def render_markdown(rows: list[dict]) -> str:
    baseline = rows[0]["meanSecondsPerFrame"]
    lines = [
        "# ARNOB 3D Proof 1.5 render benchmark",
        "",
        "Close-up stills (frames 30, 45, 60, 75 at 24 fps; frame 60 is the",
        "close-up reference), Blender 4.2.9 Cycles CPU, 1280x720 base.",
        "Relative speed is versus the first (baseline) setting; the clip",
        "estimate extrapolates the mean to 120 frames (5 s at 24 fps).",
        "",
        "| Setting | Samples | Resolution % | Bounces | Frames | Mean s/frame | Median s/frame | Min-Max s/frame | Est. 120-frame clip | Relative speed |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |",
    ]
    for row in rows:
        relative = baseline / row["meanSecondsPerFrame"] if row["meanSecondsPerFrame"] else 0.0
        lines.append(
            "| {setting} | {samples} | {resolutionPercent} | {bounces} | {framesRendered} "
            "| {meanSecondsPerFrame:.3f} | {medianSecondsPerFrame:.3f} "
            "| {minSecondsPerFrame:.3f}-{maxSecondsPerFrame:.3f} "
            "| {estimatedClipSeconds120Frames:.1f} s ({minutes:.1f} min) | {relative:.2f}x |".format(
                minutes=row["estimatedClipSeconds120Frames"] / 60.0,
                relative=relative,
                **row,
            )
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--setting",
        action="append",
        required=True,
        metavar="LABEL=DIR",
        help="benchmark setting label and its result directory (repeatable)",
    )
    parser.add_argument("--out-md", required=True)
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    rows = []
    for spec in args.setting:
        label, separator, directory = spec.partition("=")
        if not separator or not label or not directory:
            print("PROOF15_BENCHMARK_FAIL bad_setting_spec", flush=True)
            return 2
        try:
            rows.append(summarise(label, Path(directory)))
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            print(f"PROOF15_BENCHMARK_FAIL setting={label}", flush=True)
            return 2

    baseline = rows[0]["meanSecondsPerFrame"]
    for row in rows:
        row["relativeSpeedVsBaseline"] = (
            round(baseline / row["meanSecondsPerFrame"], 3)
            if row["meanSecondsPerFrame"]
            else None
        )

    report = {
        "schemaVersion": 1,
        "proof": "arnob-3d-proof15",
        "clipFrames": CLIP_FRAMES,
        "baselineSetting": rows[0]["setting"],
        "settings": rows,
    }
    out_md = Path(args.out_md)
    out_json = Path(args.out_json)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render_markdown(rows), encoding="utf-8")
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        "PROOF15_BENCHMARK_OK settings=%d baseline=%s mean_s=%.3f"
        % (len(rows), rows[0]["setting"], baseline),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
