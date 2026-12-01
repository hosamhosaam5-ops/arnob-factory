#!/usr/bin/env python3
"""Require identical selected seeds; compare old/new media hashes as information only."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--shard", choices=("shard-01", "shard-02", "shard-03"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    with args.csv.open(newline="", encoding="ascii") as stream:
        expected = {
            row["chunkId"]: row
            for row in csv.DictReader(stream)
            if row["shard"] == args.shard[-2:]
        }
    manifest = json.loads(args.manifest.read_text(encoding="ascii"))
    chunks = manifest.get("completedChunks", [])
    actual = {chunk.get("chunkId"): chunk for chunk in chunks}
    if len(expected) != 8 or len(actual) != 8 or set(actual) != set(expected):
        print(f"SEED_FIDELITY_FAIL shard={args.shard} expected={len(expected)} actual={len(actual)}")
        return 2
    rows: list[dict[str, Any]] = []
    seed_errors = []
    media_matches = 0
    media_differences = 0
    for chunk_id, old in expected.items():
        chunk = actual[chunk_id]
        old_seed = int(old["chosenSeed"])
        new_seed = chunk.get("settings", {}).get("seed")
        if new_seed != old_seed:
            seed_errors.append(chunk_id)
        record: dict[str, Any] = {
            "chunkId": chunk_id,
            "oldSeed": old_seed,
            "newSeed": new_seed,
            "sameSeed": new_seed == old_seed,
        }
        for media_key, csv_key in (("wav", "wavSha256"), ("mp3", "mp3Sha256")):
            metadata = chunk.get(media_key, {})
            relative = Path(metadata.get("path", ""))
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("UNSAFE_MEDIA_PATH")
            media_path = args.manifest.parent / relative
            new_hash = sha256(media_path) if media_path.is_file() else None
            old_hash = old[csv_key]
            same = new_hash == old_hash and new_hash == metadata.get("sha256")
            record[f"old{media_key.upper()}Sha256"] = old_hash
            record[f"new{media_key.upper()}Sha256"] = new_hash
            record[f"{media_key.upper()}Sha256MatchesOld"] = same
            if same:
                media_matches += 1
            else:
                media_differences += 1
        rows.append(record)
    report = {
        "schemaVersion": 1,
        "shard": args.shard,
        "chunkCount": len(rows),
        "allSeedsMatched": not seed_errors,
        "seedMismatchChunkIds": seed_errors,
        "mediaFingerprintComparison": {
            "purpose": "informational-only",
            "filesCompared": media_matches + media_differences,
            "matchedOldSha256": media_matches,
            "differentOrUnavailableSha256": media_differences,
        },
        "chunks": rows,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
    )
    print(
        f"SEED_FIDELITY_{'PASS' if not seed_errors else 'FAIL'} "
        f"shard={args.shard} chunks={len(rows)} "
        f"media_sha_match={media_matches} media_sha_diff={media_differences}"
    )
    return 0 if not seed_errors else 2


if __file__.endswith("check_seed_fidelity.py") and __name__ == "__main__":
    raise SystemExit(main())
