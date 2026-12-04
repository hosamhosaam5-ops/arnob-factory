from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def build_shard_matrix(
    chunk_ids: list[str], shard_count: int = 3
) -> list[dict[str, Any]]:
    if shard_count != 3:
        raise ValueError("SHARD_COUNT_INVALID")
    if len(chunk_ids) < shard_count or len(chunk_ids) > 48:
        raise ValueError("CHUNK_COUNT_INVALID")
    expected = [f"chunk-{index:02d}" for index in range(1, len(chunk_ids) + 1)]
    if chunk_ids != expected or len(set(chunk_ids)) != len(chunk_ids):
        raise ValueError("CHUNK_IDS_NOT_CONTIGUOUS_OR_UNIQUE")
    base, remainder = divmod(len(chunk_ids), shard_count)
    matrix = []
    start = 0
    for index in range(shard_count):
        size = base + (1 if index < remainder else 0)
        selected = chunk_ids[start:start + size]
        matrix.append({
            "shard": f"shard-{index + 1:02d}",
            "ids": selected,
            "count": size,
        })
        start += size
    if start != len(chunk_ids) or sum(item["count"] for item in matrix) != len(chunk_ids):
        raise ValueError("SHARD_DISTRIBUTION_INVALID")
    return matrix


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.manifest.read_text(encoding="ascii"))
        chunks = data.get("chunks", [])
        ids = [str(item.get("chunkId") or "") for item in chunks]
        matrix = build_shard_matrix(ids)
        payload = {"include": matrix}
        encoded = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(encoded + "\\n", encoding="ascii")
        print(f"SHARD_MATRIX_PASS segments={len(ids)} shards=3 sizes=" + ",".join(str(x["count"]) for x in matrix))
        print(encoded)
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        print("SHARD_MATRIX_REJECT code=SM900")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
