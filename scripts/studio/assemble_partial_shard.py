#!/usr/bin/env python3
"""Assemble a verified partial shard from preserved audio plus exactly the missing chunks."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))



def main() -> int:
    from studio.partial_resume import PartialResumeError, assemble_partial_shard
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--generated-dir", type=Path, required=True)
    parser.add_argument("--full-manifest", type=Path, required=True)
    parser.add_argument("--resume-plan", type=Path, required=True)
    parser.add_argument("--shard", choices=("shard-01", "shard-02", "shard-03"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output_dir.exists() and any(args.output_dir.iterdir()):
            raise PartialResumeError("ASSEMBLY_OUTPUT_NOT_EMPTY")
        result = assemble_partial_shard(
            args.source_dir,
            args.generated_dir,
            json.loads(args.full_manifest.read_text(encoding="ascii")),
            json.loads(args.resume_plan.read_text(encoding="ascii")),
            args.shard,
            args.output_dir,
        )
        print(
            f"PARTIAL_SHARD_ASSEMBLY_PASS shard={args.shard} "
            f"segments={len(result['completedChunks'])} "
            f"preserved={len(result.get('resumedChunkIds', []))} "
            f"generated={len(result.get('generatedChunkIds', []))}"
        )
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, PartialResumeError) as exc:
        code = str(exc) or type(exc).__name__
        print(f"PARTIAL_SHARD_ASSEMBLY_REJECT code={code}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
