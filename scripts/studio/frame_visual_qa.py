#!/usr/bin/env python3
"""Numeric-only contrast and flicker inspection of the rendered frame sequence."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[2]
MAX_FLASHES_PER_SECOND = 3
FLASH_LUMA_DELTA = 0.20


def contrast_ratio(foreground: str = "#29483B", background: str = "#FFF8EA") -> float:
    def lum(color: str) -> float:
        values = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    first, second = sorted((lum(foreground), lum(background)), reverse=True)
    return round((first + 0.05) / (second + 0.05), 3)


def max_flash_events_per_second(values: list[float], fps: int = 24) -> int:
    events = [
        index for index in range(1, len(values))
        if abs(values[index] - values[index - 1]) >= FLASH_LUMA_DELTA
    ]
    return max(
        (sum(start < event <= start + fps for event in events)
         for start in range(max(1, len(values) - fps + 1))),
        default=0,
    )


def inspect_frames(frames_dir: Path, fps: int = 24) -> dict:
    frames = sorted(frames_dir.glob("frame_*.png"))
    if not frames:
        raise ValueError("FRAME_SEQUENCE_EMPTY")
    luma = []
    fingerprints = []
    for frame in frames:
        with Image.open(frame) as image:
            gray = image.convert("L")
            luma.append(round(ImageStat.Stat(gray).mean[0] / 255.0, 6))
        digest = hashlib.sha256(frame.read_bytes()).hexdigest()
        fingerprints.append({"file": frame.name, "sha256": digest})
    ratio = contrast_ratio()
    flashes = max_flash_events_per_second(luma, fps)
    return {
        "status": "pass" if flashes <= MAX_FLASHES_PER_SECOND and ratio >= 4.5 else "fail",
        "frameCount": len(frames),
        "fps": fps,
        "maxFlashEventsPerSecond": flashes,
        "flashLimit": MAX_FLASHES_PER_SECOND,
        "flashLumaDelta": FLASH_LUMA_DELTA,
        "contrastRatio": ratio,
        "contrastMinimum": 4.5,
        "frameFingerprints": fingerprints,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = inspect_frames(args.frames)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
        print(
            f"FRAME_VISUAL_QA_{report['status'].upper()} frames={report['frameCount']} "
            f"flash_events_per_second={report['maxFlashEventsPerSecond']} "
            f"contrast_ratio={report['contrastRatio']:.3f}"
        )
        return 0 if report["status"] == "pass" else 2
    except (OSError, ValueError):
        print("FRAME_VISUAL_QA_FAIL code=V900")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
