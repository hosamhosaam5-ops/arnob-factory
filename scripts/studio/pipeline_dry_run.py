#!/usr/bin/env python3
"""End-to-end local dry-run gate; never downloads models, synthesizes or renders."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from studio.episode_policy import request_digest, validate_request  # noqa: E402
from duration_estimator import estimate_render_duration, fit, load_samples  # noqa: E402

EXPECTED_WEIGHTS = {
    "silma": "f43256d0b78b8803c638aed0875da5a4b372b4a784690a0156e5baff14f7336c",
    "vocos": "97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a",
}
ARABIC_RE = re.compile(r"[\u0600-\u06ff]")


def run_capture(command: list[str], label: str, cwd: Path = ROOT) -> dict[str, Any]:
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=300, check=False,
    )
    log_text = result.stdout + result.stderr
    arabic_count = len(ARABIC_RE.findall(log_text))
    return {
        "label": label,
        "exitCode": result.returncode,
        "arabicCodepoints": arabic_count,
        "passed": result.returncode == 0 and arabic_count == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--pre-inference-failures", type=int, default=0)
    parser.add_argument("--request-run-count", type=int, default=0)
    parser.add_argument("--new-inference-runs", type=int, default=0)
    parser.add_argument("--prior-inference-started", action="store_true")
    parser.add_argument("--main-head-sha", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    report: dict[str, Any] = {
        "schemaVersion": 1,
        "requestSha256": request_digest(args.request),
        "commitSha": args.sha,
        "mainHeadSha": args.main_head_sha,
        "requestRunCountBeforeRun": args.request_run_count,
        "stages": [],
        "reasonCodes": [],
    }
    try:
        request = json.loads(args.request.read_text(encoding="utf-8"))
        script_path = (ROOT / request["sourceScript"]).resolve(strict=True)
        request_obj, script, policy_reasons = validate_request(
            args.request, script_path, actor=args.actor, branch=args.branch,
            expected_sha=args.sha,
            pre_inference_failures=args.pre_inference_failures,
            prior_inference_started=args.prior_inference_started,
            main_head_sha=args.main_head_sha,
            request_run_count=args.request_run_count,
            new_inference_runs=args.new_inference_runs,
        )
        if policy_reasons:
            report["reasonCodes"].extend(policy_reasons)
        output = args.output_dir.resolve()
        output.mkdir(parents=True, exist_ok=True)

        adapter_manifest = output / "adapter-manifest.json"
        report["stages"].append(run_capture([
            sys.executable, str(ROOT / "scripts/studio/script_to_chunks.py"),
            "--script", str(script_path), "--output", str(adapter_manifest),
        ], "adapter"))

        reference_manifest = output / "reference-manifest.json"
        report["stages"].append(run_capture([
            sys.executable, str(ROOT / "scripts/studio/script_to_chunks.py"),
            "--build-reference-manifest", "--references-dir",
            str(ROOT / "assets/references"), "--output", str(reference_manifest),
        ], "reference-pcm-preflight"))

        silma_source = (ROOT / "scripts/silma_episode.py").read_text(encoding="utf-8")
        expected_lines = {
            "silma": f'EXPECTED_MODEL_SHA256 = "{EXPECTED_WEIGHTS["silma"]}"',
            "vocos": f'EXPECTED_VOCODER_SHA256 = "{EXPECTED_WEIGHTS["vocos"]}"',
        }
        pin_pass = all(line in silma_source for line in expected_lines.values())
        if not pin_pass:
            report["reasonCodes"].append("MODEL_PIN_MISMATCH")
        report["stages"].append({
            "label": "model-weight-pins",
            "exitCode": 0 if pin_pass else 2,
            "arabicCodepoints": 0,
            "passed": pin_pass,
            "downloadedModelBytes": 0,
            "actualWeightsDownloaded": False,
        })

        director_dir = output / "director"
        report["stages"].append(run_capture([
            sys.executable, str(ROOT / "scripts/director.py"),
            "--script", str(script_path), "--output-dir", str(director_dir),
            "--no-storyboard",
        ], "director"))
        report["stages"].append(run_capture([
            sys.executable, str(ROOT / "scripts/duration_estimator.py"),
            "--cohort", "alif-v1-post-trim", "--script", str(script_path),
        ], "duration-estimator"))
        calibration = fit(load_samples(ROOT, "alif-v1-post-trim"))
        render_estimate = estimate_render_duration(script, calibration["seconds_per_word"])
        script_target = float(script.get("targetDurationSeconds", 0))
        request_target = float(request_obj.get("targetDurationSeconds", 0))
        planning_target = float(request_obj.get("planningTargetDurationSeconds", request_target))
        script_delta = abs(script_target - render_estimate["render_seconds"])
        request_delta = abs(planning_target - render_estimate["render_seconds"])
        duration_errors = []
        if script_delta > 0.25:
            duration_errors.append("SCRIPT_RENDER_ESTIMATE_MISMATCH")
        if request_delta > 0.25:
            duration_errors.append("REQUEST_RENDER_ESTIMATE_MISMATCH")
        report["durationEstimate"] = {
            "calibrationSampleCount": calibration["sample_count"],
            "calibrationMaeSeconds": round(calibration["mae_seconds"], 6),
            "wordCount": render_estimate["word_count"],
            "plannedSpeechSeconds": round(render_estimate["speech_seconds"], 6),
            "wordCalibrationSpeechSeconds": round(render_estimate["calibrated_word_seconds"], 6),
            "wordCalibrationDeltaSeconds": round(abs(render_estimate["calibrated_word_seconds"] - render_estimate["speech_seconds"]), 6),
            "renderPauseSeconds": float(script.get("renderPauseSeconds", 0.2)),
            "interScenePauseCount": render_estimate["pause_count"],
            "interScenePauseSeconds": round(render_estimate["pause_seconds"], 6),
            "renderEstimateSeconds": round(render_estimate["render_seconds"], 6),
            "scriptTargetSeconds": script_target,
            "requestTargetSeconds": request_target,
            "planningTargetSeconds": planning_target,
            "scriptDeltaSeconds": round(script_delta, 6),
            "requestDeltaSeconds": round(request_delta, 6),
        }
        report["stages"].append({
            "label": "render-duration-contract",
            "exitCode": 0 if not duration_errors else 2,
            "arabicCodepoints": 0,
            "passed": not duration_errors,
            "reasonCodes": duration_errors,
        })
        report["reasonCodes"].extend(duration_errors)
        publish_dir = output / "publish"
        report["stages"].append(run_capture([
            sys.executable, str(ROOT / "scripts/studio/publish_package.py"),
            "--request", str(args.request), "--script", str(script_path),
            "--dry-run", "--output-dir", str(publish_dir),
        ], "publish-metadata-and-format-check"))

        package_report = publish_dir / "publish-dry-run.json"
        launch_result = run_capture([
            sys.executable, str(ROOT / "scripts/launch_gate.py"),
            "--inspection-only", "--request", str(args.request),
            "--script", str(script_path), "--dry-run-report", str(package_report),
        ], "launch-gate-inspection")
        report["stages"].append(launch_result)

        from studio.validate_contracts import validate_document
        shot_path = director_dir / "shot-list.json"
        timing_path = director_dir / "timing.csv"
        output_errors = []
        if not adapter_manifest.is_file():
            output_errors.append("ADAPTER_OUTPUT_MISSING")
        else:
            adapter = json.loads(adapter_manifest.read_text(encoding="ascii"))
            if len(adapter.get("chunks", [])) != len(script.get("segments", [])):
                output_errors.append("ADAPTER_SEGMENT_COUNT_MISMATCH")
        if not shot_path.is_file() or not timing_path.is_file():
            output_errors.append("DIRECTOR_OUTPUT_MISSING")
        else:
            shot_list = json.loads(shot_path.read_text(encoding="utf-8"))
            if validate_document("shot-list", shot_list):
                output_errors.append("SHOT_LIST_SCHEMA_INVALID")
            row_count = max(0, len(timing_path.read_text(encoding="utf-8").splitlines()) - 1)
            if row_count != len(script.get("segments", [])):
                output_errors.append("TIMING_ROW_COUNT_MISMATCH")
        report["stages"].append({
            "label": "dry-run-output-validation",
            "exitCode": 0 if not output_errors else 2,
            "arabicCodepoints": 0,
            "passed": not output_errors,
        })
        report["reasonCodes"].extend(output_errors)

        for stage in report["stages"]:
            if not stage["passed"]:
                report["reasonCodes"].append(stage["label"].upper().replace("-", "_") + "_FAILED")
            if stage.get("arabicCodepoints", 0):
                report["reasonCodes"].append("ARABIC_LOG_CODEPOINTS_DETECTED")

        report["episodeId"] = request_obj.get("episodeId")
        report["segmentCount"] = len(script.get("segments", []))
        report["requestFormat"] = request_obj.get("format")
        report["scriptFormat"] = script.get("format")
        report["requestDurationSeconds"] = request_obj.get("targetDurationSeconds")
        report["scriptDurationSeconds"] = script.get("targetDurationSeconds")
        report["inferenceStarted"] = False
        report["modelInferenceInvoked"] = False
        report["rendererInvoked"] = False
        report["spendUsd"] = 0
        report["externalUpload"] = False
        report["passed"] = len(set(report["reasonCodes"])) == 0
        report["status"] = "pass" if report["passed"] else "fail"
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, subprocess.SubprocessError):
        report["reasonCodes"].append("PIPELINE_DRY_RUN_INPUT_INVALID")
        report["passed"] = False
        report["status"] = "fail"
        report["inferenceStarted"] = False
        report["modelInferenceInvoked"] = False
        report["rendererInvoked"] = False
        report["spendUsd"] = 0
        report["externalUpload"] = False

    report["reasonCodes"] = sorted(set(report.get("reasonCodes", [])))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    proof_path = args.output_dir / "dry-run-report.json"
    proof_path.write_text(
        json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
    )
    print(
        f"PIPELINE_DRY_RUN_{report['status'].upper()} "
        f"episode={report.get('episodeId', 'unknown')} "
        f"segments={report.get('segmentCount', 0)} "
        f"stages={len(report.get('stages', []))} "
        f"reasons={len(report['reasonCodes'])} "
        f"request_sha256={report['requestSha256']}"
    )
    for code in report["reasonCodes"]:
        print(f"PIPELINE_DRY_RUN_REASON code={code}")
    print("SILMA_INFERENCE=NOT_INVOKED RENDERER=NOT_INVOKED SPEND_USD=0 EXTERNAL_UPLOAD=false")
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
