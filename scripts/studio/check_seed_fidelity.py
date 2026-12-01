#!/usr/bin/env python3
"""Fail closed when regenerated chunk seeds differ from the published prior run."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--shard", choices=("shard-01", "shard-02", "shard-03"), required=True)
    args = parser.parse_args()
    with args.csv.open(newline="", encoding="ascii") as stream:
        expected = {
            row["chunkId"]: int(row["chosenSeed"])
            for row in csv.DictReader(stream)
            if row["shard"] == args.shard[-2:]
        }
    manifest = json.loads(args.manifest.read_text(encoding="ascii"))
    actual = {
        chunk["chunkId"]: chunk.get("settings", {}).get("seed")
        for chunk in manifest.get("completedChunks", [])
    }
    if set(actual) != set(expected) or any(actual[key] != expected[key] for key in expected):
        print(f"SEED_FIDELITY_FAIL shard={args.shard} expected={len(expected)} actual={len(actual)}")
        return 2
    print(f"SEED_FIDELITY_PASS shard={args.shard} chunks={len(actual)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
