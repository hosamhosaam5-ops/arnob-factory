from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORD = re.compile(r"[\u0621-\u064A\u066E-\u06D3]+")
COHORTS = {"alif-v1-post-trim", "pilot-source"}


def load_samples(root: Path, cohort: str) -> list[dict]:
    if cohort not in COHORTS:
        raise ValueError("unknown cohort")
    if cohort == "alif-v1-post-trim":
        episode = json.loads((root / "assets/episodes/letter-alif.json").read_text(encoding="utf-8"))
        audit = (root / "docs/studio/ALIF-V1-AUDIT.md").read_text(encoding="utf-8")
        durations = []
        for line in audit.splitlines():
            if re.match(r"^\|\s*\d{2}\s*\|", line):
                cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
                if len(cells) >= 3:
                    durations.append(float(cells[2]))
        scenes = episode.get("scenes", [])
        if len(scenes) != 8 or len(durations) != 8:
            raise ValueError("invalid ALIF cohort")
        return [{"segment_id": f"alif-{i:02d}", "words": len(WORD.findall(re.sub(r"[\u064B-\u065F\u0670\u0640]", "", scene["narrationText"]))), "actual_seconds": durations[i-1]} for i, scene in enumerate(scenes, 1)]
    manifest = json.loads((root / "assets/audio/manifest.json").read_text(encoding="utf-8"))
    chunks = manifest.get("completedChunks", [])
    if manifest.get("episodeId") != "episode-pilot-1" or len(chunks) != 8:
        raise ValueError("invalid pilot cohort")
    return [{"segment_id": c["chunkId"], "words": int(c["wordCount"]), "actual_seconds": float(c["timing"]["audioDurationSeconds"])} for c in chunks]


def fit(samples: list[dict]) -> dict:
    if not samples:
        raise ValueError("empty cohort")
    coefficient = sum(x["words"] * x["actual_seconds"] for x in samples) / sum(x["words"] ** 2 for x in samples)
    rows = []
    for x in samples:
        estimate = x["words"] * coefficient
        error = abs(estimate - x["actual_seconds"])
        rows.append({**x, "estimate_seconds": estimate, "absolute_error_seconds": error, "percentage_error": error / x["actual_seconds"] * 100})
    return {"sample_count": len(rows), "seconds_per_word": coefficient, "mae_seconds": sum(x["absolute_error_seconds"] for x in rows) / len(rows), "mape_percent": sum(x["percentage_error"] for x in rows) / len(rows), "rows": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohort", choices=sorted(COHORTS), default="alif-v1-post-trim")
    parser.add_argument("--script", type=Path)
    parser.add_argument("--words", type=int)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    try:
        result = fit(load_samples(ROOT, args.cohort))
        if args.script:
            script = json.loads(args.script.read_text(encoding="utf-8"))
            counts = [len(WORD.findall(s.get("rawText", ""))) for s in script.get("segments", [])]
            words = sum(counts)
            print(f"DURATION_ESTIMATE cohort={args.cohort} id={script.get('episodeId', 'unknown')} segments={len(counts)} words={words} seconds={words*result['seconds_per_word']:.3f} sample_n={result['sample_count']} mae_s={result['mae_seconds']:.3f} mape_pct={result['mape_percent']:.2f}")
            return 0
        if args.words is not None:
            if args.words < 0:
                raise ValueError("invalid word count")
            print(f"DURATION_ESTIMATE cohort={args.cohort} words={args.words} seconds={args.words*result['seconds_per_word']:.3f} sample_n={result['sample_count']} mae_s={result['mae_seconds']:.3f}")
            return 0
        print(f"DURATION_CALIBRATION cohort={args.cohort} sample_n={result['sample_count']} seconds_per_word={result['seconds_per_word']:.6f} mae_s={result['mae_seconds']:.6f} mape_pct={result['mape_percent']:.3f}")
        if args.report:
            for x in result["rows"]:
                print(f"CAL_SEGMENT id={x['segment_id']} words={x['words']} actual_s={x['actual_seconds']:.6f} estimate_s={x['estimate_seconds']:.6f} abs_error_s={x['absolute_error_seconds']:.6f} pct_error={x['percentage_error']:.2f}")
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        print("DURATION_ESTIMATOR_FAIL code=D001")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
