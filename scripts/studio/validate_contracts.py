#!/usr/bin/env python3
"""Validate ARNOB STUDIO JSON contracts without side effects."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas" / "studio"
CONTRACT_TYPES = (
    "episode-request",
    "research-brief",
    "script",
    "shot-list",
    "audio-plan",
    "publish-package",
)


def schema_path(contract_type: str) -> Path:
    if contract_type not in CONTRACT_TYPES:
        raise ValueError(f"unknown contract type: {contract_type}")
    return SCHEMA_DIR / f"{contract_type}.schema.json"


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON: {exc}") from exc


def json_pointer(parts: Any) -> str:
    values = [str(part).replace("~", "~0").replace("/", "~1") for part in parts]
    return "/" + "/".join(values) if values else "/"


def semantic_errors(contract_type: str, data: dict[str, Any]) -> list[str]:
    errors: list[str] = []

    if contract_type == "episode-request":
        if (
            data.get("series") == "short-comedy"
            and data.get("contentType") != "comedy"
        ):
            errors.append(
                "/contentType: short-comedy series requires comedy contentType"
            )

    elif contract_type == "research-brief":
        source_ids = [item["id"] for item in data["sources"]]
        if len(source_ids) != len(set(source_ids)):
            errors.append("/sources: source ids must be unique")
        known_sources = set(source_ids)
        for index, fact in enumerate(data["facts"]):
            for source_id in fact["sourceIds"]:
                if source_id not in known_sources:
                    errors.append(
                        f"/facts/{index}/sourceIds: unknown source id {source_id!r}"
                    )
        for index, word in enumerate(data["vocabulary"]):
            for source_id in word["sourceIds"]:
                if source_id not in known_sources:
                    errors.append(
                        f"/vocabulary/{index}/sourceIds: unknown source id {source_id!r}"
                    )

    elif contract_type == "script":
        segments = data["segments"]
        ids = [item["segmentId"] for item in segments]
        orders = [item["order"] for item in segments]
        if len(ids) != len(set(ids)):
            errors.append("/segments: segment ids must be unique")
        if len(orders) != len(set(orders)):
            errors.append("/segments: segment order values must be unique")
        if sorted(orders) != list(range(1, len(orders) + 1)):
            errors.append("/segments: order must be contiguous and start at 1")
        render_pause = data.get("renderPauseSeconds")
        if render_pause is None:
            total_duration = sum(
                item["durationSeconds"] + item["pauseAfterSeconds"]
                for item in segments
            )
        else:
            total_duration = sum(item["durationSeconds"] for item in segments)
            total_duration += render_pause * max(0, len(segments) - 1)
        target_duration = data["targetDurationSeconds"]
        if abs(total_duration - target_duration) > 0.25:
            errors.append(
                f"/segments: duration total {total_duration:.3f}s differs from "
                f"target {target_duration}s by more than 0.25s"
            )

    elif contract_type == "shot-list":
        shots = data["shots"]
        shot_ids = [item["shotId"] for item in shots]
        segment_ids = [item["segmentId"] for item in shots]
        if len(shot_ids) != len(set(shot_ids)):
            errors.append("/shots: shot ids must be unique")
        if len(segment_ids) != len(set(segment_ids)):
            errors.append("/shots: one shot per segment is required in v1")

    elif contract_type == "audio-plan":
        chunk_ids = [item["chunkId"] for item in data["segments"]]
        if len(chunk_ids) != len(set(chunk_ids)):
            errors.append("/segments: chunk ids must be unique")

    elif contract_type == "publish-package":
        duration = data["video"]["durationSeconds"]
        audio_duration = data["audioMix"]["durationSeconds"]
        audio_video_diff = abs(duration - audio_duration)
        if audio_video_diff > 0.15:
            errors.append(
                f"/audioMix/durationSeconds: audio/video duration difference {audio_video_diff:.6f}s exceeds 0.150000s"
            )
        starts = [item["startSeconds"] for item in data["chapters"]]
        if starts and starts[0] != 0:
            errors.append("/chapters/0/startSeconds: first chapter must start at 0")
        if starts != sorted(starts):
            errors.append("/chapters: chapter startSeconds must be ascending")
        if any(start >= duration for start in starts):
            errors.append("/chapters: every chapter must start before video end")

    return errors


def validate_document(contract_type: str, data: Any) -> list[str]:
    """Return deterministic schema and semantic errors; empty means valid."""
    schema = load_json(schema_path(contract_type))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    failures = sorted(
        validator.iter_errors(data),
        key=lambda error: (
            tuple(str(part) for part in error.absolute_path),
            error.message,
        ),
    )
    errors = [
        f"{json_pointer(error.absolute_path)}: {error.message}"
        for error in failures
    ]
    if not failures and isinstance(data, dict):
        errors.extend(semantic_errors(contract_type, data))
    return sorted(set(errors))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate one ARNOB STUDIO JSON contract."
    )
    parser.add_argument("--type", required=True, choices=CONTRACT_TYPES)
    parser.add_argument("--file", required=True, type=Path)
    args = parser.parse_args(argv)

    try:
        data = load_json(args.file)
        errors = validate_document(args.type, data)
    except (OSError, ValueError) as exc:
        print(f"REJECTED {args.file}: {exc}", file=sys.stderr)
        return 2

    if errors:
        for error in errors:
            print(f"REJECTED {args.file}{error}", file=sys.stderr)
        return 2

    print(f"VALID {args.type}: {args.file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
