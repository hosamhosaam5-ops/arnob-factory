#!/usr/bin/env python3
"""Measure internal silence, duration and signal integrity for one SILMA seed."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from typing import Any

from duration_estimator import (
    calibrated_duration_bounds,
    fit_calibration,
    load_calibration_samples,
    normalized_character_count,
)


def calibrated_duration_prediction(source_text: str) -> dict[str, Any]:
    model = fit_calibration(load_calibration_samples(ROOT))["selected_model"]
    character_count = normalized_character_count(source_text)
    expected = (
        float(model["intercept_seconds"])
        + float(model["slope_seconds_per_unit"]) * character_count
    )
    bounds = calibrated_duration_bounds(expected, float(model["residual_sigma_seconds"]))
    return {
        **bounds,
        "expected_seconds": expected,
        "normalized_characters": character_count,
        "sample_count": model["sample_count"],
        "model": model["feature"],
        "intercept_seconds": model["intercept_seconds"],
        "slope_seconds_per_character": model["slope_seconds_per_unit"],
        "residual_rmse_seconds": model["rmse_seconds"],
        "residual_sigma_seconds": model["residual_sigma_seconds"],
    }

DEFAULT_MAXIMUM_INTERNAL_SILENCE_SECONDS = 0.45
DEFAULT_DURATION_TOLERANCE_SECONDS = 0.30
MINIMUM_SECONDS_PER_LETTER = 0.04
MAXIMUM_SECONDS_PER_LETTER = 0.12
MINIMUM_PEAK_AMPLITUDE_EXCLUSIVE = 0.01
MAXIMUM_PEAK_AMPLITUDE_EXCLUSIVE = 0.95
MINIMUM_RMS_AMPLITUDE_EXCLUSIVE = 0.01


def parse_internal_silences(log: str, duration: float) -> list[dict[str, float]]:
    starts = [
        float(value)
        for value in re.findall(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)", log)
    ]
    ends = [
        (float(end), float(gap))
        for end, gap in re.findall(
            r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)\s*\|\s*silence_duration:\s*([0-9]+(?:\.[0-9]+)?)",
            log,
        )
    ]
    intervals = []
    for start, (end, gap) in zip(starts, ends):
        if start > 0.02 and end < duration - 0.02:
            intervals.append(
                {"startSeconds": start, "endSeconds": end, "durationSeconds": gap}
            )
    return intervals


def duration_window(
    source_text: str,
    successful_durations: list[float] | None,
    tolerance: float,
) -> tuple[float, float, float | None]:
    """Use the successful same-text mean, or a bounded Arabic-text length estimate."""
    successful = [
        float(value) for value in (successful_durations or [])
        if isinstance(value, (int, float)) and value > 0
    ]
    if successful:
        mean = sum(successful) / len(successful)
        return max(0.1, mean - tolerance), mean + tolerance, mean

    prediction = calibrated_duration_prediction(source_text)
    return (
        prediction["minimum_seconds"],
        prediction["maximum_seconds"],
        prediction["expected_seconds"],
    )


def analyze_candidate(
    mp3_path: Path,
    wav_path: Path,
    manifest_path: Path,
    chunk_id: str,
    expected_duration: float | None = 2.54,
    duration_tolerance: float = DEFAULT_DURATION_TOLERANCE_SECONDS,
    maximum_internal_silence: float = DEFAULT_MAXIMUM_INTERNAL_SILENCE_SECONDS,
    source_text: str = "",
    successful_durations: list[float] | None = None,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    matches = [
        item for item in manifest.get("completedChunks", [])
        if item.get("chunkId") == chunk_id
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one candidate chunk {chunk_id!r}")
    item = matches[0]

    for key, path in (("mp3", mp3_path), ("wav", wav_path)):
        metadata = item.get(key, {})
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Missing candidate {key.upper()}: {path}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != metadata.get("sha256"):
            raise ValueError(f"Candidate {key.upper()} SHA-256 mismatch")

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(mp3_path),
        ],
        capture_output=True, text=True, check=True,
    )
    duration = float(probe.stdout.strip())
    detected = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(mp3_path),
            "-af", "silencedetect=noise=-50dB:d=0.02", "-f", "null", "-",
        ],
        capture_output=True, text=True, check=False,
    )
    if detected.returncode != 0:
        raise RuntimeError(f"silencedetect failed: {detected.stderr.strip()}")
    intervals = parse_internal_silences(detected.stderr, duration)
    longest = max((item["durationSeconds"] for item in intervals), default=0.0)
    wav_metadata = item["wav"]
    peak = float(wav_metadata.get("peakAmplitude", 0.0))
    rms = float(wav_metadata.get("rmsAmplitude", 0.0))

    tolerance_used = duration_tolerance
    calibration = None
    if successful_durations:
        mean = sum(successful_durations) / len(successful_durations)
        minimum_duration = max(0.1, mean - duration_tolerance)
        maximum_duration = mean + duration_tolerance
        expected_value = mean
        duration_policy = "mean-of-successful-same-text-attempts"
    elif expected_duration is not None:
        minimum_duration = max(0.1, expected_duration - duration_tolerance)
        maximum_duration = expected_duration + duration_tolerance
        expected_value = expected_duration
        duration_policy = "configured-expected-duration"
    else:
        calibration = calibrated_duration_prediction(source_text)
        minimum_duration = calibration["minimum_seconds"]
        maximum_duration = calibration["maximum_seconds"]
        expected_value = calibration["expected_seconds"]
        tolerance_used = calibration["tolerance_seconds"]
        duration_policy = "calibrated-character-regression-residual-band"

    passes_duration = minimum_duration <= duration <= maximum_duration
    passes_silence = longest < maximum_internal_silence
    passes_peak = MINIMUM_PEAK_AMPLITUDE_EXCLUSIVE < peak < MAXIMUM_PEAK_AMPLITUDE_EXCLUSIVE
    passes_rms = rms > MINIMUM_RMS_AMPLITUDE_EXCLUSIVE
    passes_signal = passes_peak and passes_rms
    passed = passes_duration and passes_silence and passes_signal
    return {
        "status": "pass" if passed else "fail",
        "pass": passed,
        "chunkId": chunk_id,
        "seed": item.get("settings", {}).get("seed"),
        "durationSeconds": round(duration, 6),
        "expectedDurationSeconds": expected_value,
        "durationMinimumSeconds": round(minimum_duration, 6),
        "durationMaximumSeconds": round(maximum_duration, 6),
        "durationPolicy": duration_policy,
        "durationToleranceSeconds": round(tolerance_used, 6),
        "durationCalibration": calibration,
        "longestInternalSilenceSeconds": round(longest, 6),
        "internalSilences": intervals,
        "peakAmplitude": peak,
        "peakLimitExclusive": 0.95,
        "rmsAmplitude": rms,
        "rmsMinimumExclusive": 0.01,
        "passesDuration": passes_duration,
        "passesInternalSilence": passes_silence,
        "passesPeakAmplitude": passes_peak,
        "passesRms": passes_rms,
        "passesSignalIntegrityProxy": passes_signal,
        "pronunciationReview": "Not independently assessed by ASR or human listening",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mp3", required=True)
    parser.add_argument("--wav", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--chunk-id", required=True)
    parser.add_argument("--expected-duration", type=float)
    parser.add_argument("--duration-tolerance", type=float, default=DEFAULT_DURATION_TOLERANCE_SECONDS)
    parser.add_argument("--maximum-internal-silence", type=float, default=DEFAULT_MAXIMUM_INTERNAL_SILENCE_SECONDS)
    parser.add_argument("--source-text", default="")
    parser.add_argument("--successful-duration", type=float, action="append", default=[])
    args = parser.parse_args()
    result = analyze_candidate(
        Path(args.mp3),
        Path(args.wav),
        Path(args.manifest),
        args.chunk_id,
        args.expected_duration,
        args.duration_tolerance,
        args.maximum_internal_silence,
        args.source_text,
        args.successful_duration,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
