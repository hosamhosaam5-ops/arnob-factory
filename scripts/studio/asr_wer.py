#!/usr/bin/env python3
"""Advisory WER calculation; transcripts stay in runner-private files and never enter logs."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import unicodedata
from pathlib import Path


def normalize_arabic(value: str) -> list[str]:
    value = unicodedata.normalize("NFC", value)
    value = re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]", "", value)
    value = value.replace("\u0640", "")
    value = "".join(" " if unicodedata.category(char).startswith("P") else char for char in value)
    return " ".join(value.split()).split()


def edit_distance(reference: list[str], hypothesis: list[str]) -> int:
    previous = list(range(len(hypothesis) + 1))
    for index, token in enumerate(reference, start=1):
        current = [index]
        for column, word in enumerate(hypothesis, start=1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (token != word),
            ))
        previous = current
    return previous[-1]


def run_wer(manifest_path: Path, audio_root: Path, whisper_cli: Path, model_path: Path, private_dir: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    chunks = manifest.get("completedChunks", [])
    if manifest.get("status") != "complete" or not chunks:
        raise ValueError("MANIFEST_INVALID")
    private_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    total_ref = 0
    total_edits = 0
    for index, chunk in enumerate(chunks, start=1):
        audio = audio_root / chunk["wav"]["path"]
        if not audio.is_file():
            raise ValueError("AUDIO_MISSING")
        output_base = private_dir / f"hypothesis-{index:02d}"
        transcript_path = output_base.with_suffix(".txt")
        stdout_path = output_base.with_suffix(".stdout")
        stderr_path = output_base.with_suffix(".stderr")
        with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            subprocess.run(
                [
                    str(whisper_cli), "--model", str(model_path), "--file", str(audio),
                    "--language", "ar", "--threads", "2", "--no-gpu", "--no-prints",
                    "--no-timestamps", "--output-txt", "--output-file", str(output_base),
                    "--no-fallback", "--suppress-nst",
                ],
                stdout=stdout,
                stderr=stderr,
                check=True,
                timeout=240,
            )
        hypothesis = transcript_path.read_text(encoding="utf-8").strip()
        reference_tokens = normalize_arabic(str(chunk["text"]))
        hypothesis_tokens = normalize_arabic(hypothesis)
        edits = edit_distance(reference_tokens, hypothesis_tokens)
        total_ref += len(reference_tokens)
        total_edits += edits
        rows.append({
            "chunkId": chunk["chunkId"],
            "referenceWords": len(reference_tokens),
            "hypothesisWords": len(hypothesis_tokens),
            "editDistance": edits,
            "wer": round(edits / max(1, len(reference_tokens)), 6),
        })
    return {
        "schemaVersion": 1,
        "status": "advisory",
        "segmentCount": len(rows),
        "referenceWordCount": total_ref,
        "editDistance": total_edits,
        "aggregateWer": round(total_edits / max(1, total_ref), 6),
        "segments": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--audio-root", type=Path, required=True)
    parser.add_argument("--whisper-cli", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = run_wer(
            args.manifest, args.audio_root, args.whisper_cli, args.model, args.private_dir
        )
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )
        print(
            f"ASR_WER_ADVISORY segments={report['segmentCount']} "
            f"ref_words={report['referenceWordCount']} "
            f"edits={report['editDistance']} wer={report['aggregateWer']:.6f}"
        )
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, subprocess.SubprocessError):
        print("ASR_WER_ADVISORY_UNAVAILABLE code=A900")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
