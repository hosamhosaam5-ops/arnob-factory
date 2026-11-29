#!/usr/bin/env python3
"""Estimate per-segment duration from the pinned eight-segment Alif calibration."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TOKEN_RE = re.compile(r"[\u0621-\u06D3]+")
SAFE_ID_RE = re.compile(r"[a-zA-Z0-9._-]{1,100}\Z")


def safe_id(value: Any) -> str:
    candidate = str(value)
    return candidate if SAFE_ID_RE.fullmatch(candidate) else "unknown"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def fit_ols(samples: list[dict[str, Any]]) -> tuple[float, float]:
    if len(samples) < 2:
        raise ValueError("insufficient calibration samples")
    xs = [float(item["wordCount"]) for item in samples]
    ys = [float(item["measuredDurationSeconds"]) for item in samples]
    x_mean = sum(xs) / len(xs)
    y_mean = sum(ys) / len(ys)
    denominator = sum((x - x_mean) ** 2 for x in xs)
    if denominator == 0:
        raise ValueError("degenerate calibration sample")
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys)) / denominator
    intercept = y_mean - slope * x_mean
    return intercept, slope


def evaluate(samples: list[dict[str, Any]], intercept: float, slope: float) -> dict[str, Any]:
    rows = []
    absolute_errors = []
    percentage_errors = []
    for item in samples:
        estimate = intercept + slope * float(item["wordCount"])
        actual = float(item["measuredDurationSeconds"])
        error = abs(estimate - actual)
        absolute_errors.append(error)
        if actual > 0:
            percentage_errors.append(error / actual * 100.0)
        rows.append({
            "segment_id": safe_id(item.get("segmentId")),
            "word_count": int(item["wordCount"]),
            "actual_seconds": actual,
            "estimated_seconds": estimate,
            "absolute_error_seconds": error,
            "absolute_error_percent": error / actual * 100.0 if actual > 0 else None,
        })
    count = len(rows)
    return {
        "sample_count": count,
        "mae_seconds": sum(absolute_errors) / count if count else None,
        "mape_percent": sum(percentage_errors) / len(percentage_errors) if percentage_errors else None,
        "segments": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Estimate ARNOB spoken segment duration.")
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument(
        "--calibration",
        type=Path,
        default=ROOT / "studio" / "calibration" / "alif-duration.json",
    )
    args = parser.parse_args(argv)
    try:
        calibration = read_json(args.calibration)
        script = read_json(args.script)
        training = calibration["trainingSamples"]
        intercept, slope = fit_ols(training)
        training_metrics = evaluate(training, intercept, slope)
        pilot_metrics = evaluate(calibration.get("pilotHoldout", {}).get("samples", []), intercept, slope)
        script_segments = []
        for segment in script.get("segments", []):
            words = len(TOKEN_RE.findall(str(segment.get("rawText", ""))))
            estimate = intercept + slope * words
            script_segments.append({
                "segment_id": safe_id(segment.get("segmentId")),
                "word_count": words,
                "estimated_seconds": estimate,
            })
        script_total = sum(item["estimated_seconds"] for item in script_segments)
        script_id = safe_id(script.get("episodeId"))
        print(
            f"DURATION_CALIBRATION samples={training_metrics['sample_count']} "
            f"mae_seconds={training_metrics['mae_seconds']:.6f} "
            f"mape_percent={training_metrics['mape_percent']:.4f} "
            f"intercept_seconds={intercept:.8f} seconds_per_word={slope:.8f}"
        )
        if pilot_metrics["sample_count"]:
            print(
                f"DURATION_PILOT_HOLDOUT samples={pilot_metrics['sample_count']} "
                f"mae_seconds={pilot_metrics['mae_seconds']:.6f} "
                f"mape_percent={pilot_metrics['mape_percent']:.4f}"
            )
        print(
            f"DURATION_ESTIMATE_PASS script_id={script_id} segments={len(script_segments)} "
            f"estimated_total_seconds={script_total:.6f}"
        )
        for item in script_segments:
            print(
                f"segment_id={item['segment_id']} words={item['word_count']} "
                f"estimated_seconds={item['estimated_seconds']:.6f}"
            )
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
        print("DURATION_ESTIMATOR_FAIL code=E001", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
