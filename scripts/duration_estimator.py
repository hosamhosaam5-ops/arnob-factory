from __future__ import annotations

import argparse
import json
import math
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



ARABIC_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670]")
ARABIC_TATWEEL = "\u0640"
ARABIC_ORTHOGRAPHIC_CHARACTER = re.compile(
    r"[\u0621-\u064A\u066E-\u06D3\u064B-\u065F\u0670]"
)


def normalized_arabic_text(value: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFC", str(value or "")).replace(ARABIC_TATWEEL, "")


def normalized_character_count(value: str) -> int:
    return len(ARABIC_ORTHOGRAPHIC_CHARACTER.findall(normalized_arabic_text(value)))


def normalized_word_count(value: str) -> int:
    return len(WORD.findall(ARABIC_DIACRITICS.sub("", normalized_arabic_text(value))))


def load_calibration_samples(root: Path = ROOT) -> list[dict]:
    document = json.loads((root / "studio/duration-samples.json").read_text(encoding="utf-8"))
    if document.get("schemaVersion") != 1:
        raise ValueError("invalid calibration schema")
    samples = document.get("samples", [])
    if not isinstance(samples, list) or len(samples) != 53:
        raise ValueError("invalid calibration sample count")
    seen = set()
    for sample in samples:
        key = (sample.get("cohort"), sample.get("id"))
        if (
            not all(isinstance(sample.get(name), int) and sample[name] > 0
                    for name in ("words", "normalized_characters"))
            or not isinstance(sample.get("actual_seconds"), (int, float))
            or sample["actual_seconds"] <= 0
            or key in seen
        ):
            raise ValueError("invalid calibration sample")
        seen.add(key)
    return samples


def fit_linear(samples: list[dict], feature: str) -> dict:
    if feature not in {"words", "normalized_characters"} or len(samples) < 3:
        raise ValueError("invalid calibration inputs")
    xs = [float(sample[feature]) for sample in samples]
    ys = [float(sample["actual_seconds"]) for sample in samples]
    mean_x, mean_y = sum(xs) / len(xs), sum(ys) / len(ys)
    denominator = sum((value - mean_x) ** 2 for value in xs)
    if denominator <= 0:
        raise ValueError("calibration feature has no variance")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denominator
    intercept = mean_y - slope * mean_x
    residuals = [y - (intercept + slope * x) for x, y in zip(xs, ys)]
    squared = sum(value * value for value in residuals)
    return {
        "feature": feature,
        "intercept_seconds": intercept,
        "slope_seconds_per_unit": slope,
        "sample_count": len(samples),
        "mae_seconds": sum(abs(value) for value in residuals) / len(samples),
        "rmse_seconds": math.sqrt(squared / len(samples)),
        "residual_sigma_seconds": math.sqrt(squared / (len(samples) - 2)),
    }


def fit_calibration(samples: list[dict]) -> dict:
    if len(samples) < 3:
        raise ValueError("insufficient calibration samples")
    word_model = fit_linear(samples, "words")
    character_model = fit_linear(samples, "normalized_characters")
    selected = min(
        (word_model, character_model),
        key=lambda model: (model["rmse_seconds"], model["feature"]),
    )
    return {
        "sample_count": len(samples),
        "selected_model": selected,
        "models": {"words": word_model, "normalized_characters": character_model},
    }


def calibrated_duration_bounds(expected_seconds: float, residual_sigma_seconds: float) -> dict:
    if expected_seconds <= 0 or residual_sigma_seconds < 0:
        raise ValueError("invalid duration model output")
    tolerance = max(0.5, 3.0 * residual_sigma_seconds)
    return {
        "minimum_seconds": max(expected_seconds - tolerance, 0.4 * expected_seconds),
        "maximum_seconds": min(expected_seconds + tolerance, 2.5 * expected_seconds),
        "tolerance_seconds": tolerance,
        "hard_minimum_seconds": 0.4 * expected_seconds,
        "hard_maximum_seconds": 2.5 * expected_seconds,
    }


def duration_is_acceptable(duration_seconds: float, bounds: dict) -> bool:
    return (
        float(bounds["minimum_seconds"]) <= float(duration_seconds)
        <= float(bounds["maximum_seconds"])
    )


def estimate_render_duration(script: dict, seconds_per_word: float) -> dict:
    from render_character_episode import PAUSE_SECONDS

    segments = script.get("segments", [])
    words = sum(len(WORD.findall(segment.get("rawText", ""))) for segment in segments)
    speech_seconds = sum(float(segment["durationSeconds"]) for segment in segments)
    calibrated_word_seconds = words * seconds_per_word
    pause_count = max(0, len(segments) - 1)
    pause_seconds = pause_count * PAUSE_SECONDS
    declared_render_pause = float(script.get("renderPauseSeconds", PAUSE_SECONDS))
    if abs(declared_render_pause - PAUSE_SECONDS) > 0.000001:
        raise ValueError("RENDER_PAUSE_POLICY_MISMATCH")
    return {
        "word_count": words,
        "speech_seconds": speech_seconds,
        "calibrated_word_seconds": calibrated_word_seconds,
        "pause_count": pause_count,
        "pause_seconds": pause_seconds,
        "render_seconds": speech_seconds + pause_seconds,
    }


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
            estimate = estimate_render_duration(script, result["seconds_per_word"])
            target_seconds = float(script.get("targetDurationSeconds", 0))
            delta = abs(target_seconds - estimate["render_seconds"])
            if delta > 0.25:
                print(
                    f"DURATION_ESTIMATE_FAIL code=D002 id={script.get('episodeId', 'unknown')} "
                    f"render_seconds={estimate['render_seconds']:.3f} target_seconds={target_seconds:.3f} "
                    f"delta_s={delta:.3f}"
                )
                return 2
            print(
                f"DURATION_ESTIMATE cohort={args.cohort} id={script.get('episodeId', 'unknown')} "
                f"segments={len(script.get('segments', []))} words={estimate['word_count']} "
                f"planned_speech_seconds={estimate['speech_seconds']:.3f} " +
                f"word_calibration_seconds={estimate['calibrated_word_seconds']:.3f} "
                f"pause_seconds={estimate['pause_seconds']:.3f} "
                f"render_seconds={estimate['render_seconds']:.3f} "
                f"target_seconds={target_seconds:.3f} delta_s={delta:.4f} "
                f"sample_n={result['sample_count']} mae_s={result['mae_seconds']:.3f} "
                f"mape_pct={result['mape_percent']:.2f}"
            )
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
