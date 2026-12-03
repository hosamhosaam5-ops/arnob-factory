#!/usr/bin/env python3
"""Verify and seal an existing ARNOB episode artifact without synthesis or rendering."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any


class EvidenceError(ValueError):
    def __init__(self, code: str, **metrics: float | int | str) -> None:
        super().__init__(code)
        self.code = code
        self.metrics = metrics


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise EvidenceError("F101")
    return value


def safe_extract(archive: zipfile.ZipFile, destination: Path) -> None:
    root = destination.resolve()
    infos = archive.infolist()
    if len(infos) > 10000:
        raise EvidenceError("F102", file_count=len(infos))
    total_size = sum(item.file_size for item in infos)
    if total_size > 1024 * 1024 * 1024:
        raise EvidenceError("F103", uncompressed_bytes=total_size)
    for info in infos:
        member = PurePosixPath(info.filename)
        if member.is_absolute() or ".." in member.parts or not member.parts:
            raise EvidenceError("F104")
        mode = (info.external_attr >> 16) & 0o170000
        if mode == stat.S_IFLNK:
            raise EvidenceError("F105")
        target = (destination / Path(*member.parts)).resolve()
        try:
            target.relative_to(root)
        except ValueError as exc:
            raise EvidenceError("F106") from exc
    archive.extractall(destination)


def inside(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts:
        raise EvidenceError("F107")
    target = (root / Path(*path.parts)).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError as exc:
        raise EvidenceError("F108") from exc
    if not target.is_file():
        raise EvidenceError("F109")
    return target


def ffprobe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        check=True, capture_output=True, text=True, timeout=60,
    )
    duration = float(result.stdout.strip())
    if not 0 < duration < 10000:
        raise EvidenceError("F110")
    return duration


def verify_source_log(path: Path, request_sha: str) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    arabic = sum("\u0600" <= char <= "\u06ff" for char in text)
    if arabic:
        raise EvidenceError("F111", arabic_codepoints=arabic)
    required = (
        "AUDIO_VIDEO_QA_PASS",
        "FRAME_VISUAL_QA_PASS",
        "PUBLISH_PACKAGE_FAIL code=P900",
        f"request_sha256={request_sha}",
    )
    missing = [item for item in required if item not in text]
    if missing:
        raise EvidenceError("F112", missing_markers=len(missing))


def verify_evidence(
    artifact_zip: Path,
    request_path: Path,
    extract_dir: Path,
    source_log: Path,
) -> dict[str, Any]:
    request = read_json(request_path)
    auth = request.get("run_authorization", {})
    cfg = auth.get("finalizeFromEvidence", {})
    if cfg.get("authorized") is not True or cfg.get("mode") != "finalize_from_evidence":
        raise EvidenceError("F120")
    actual_zip_sha = sha256_file(artifact_zip)
    expected_zip_sha = cfg.get("sourceArtifactSha256")
    if actual_zip_sha != expected_zip_sha:
        raise EvidenceError("F121")
    verify_source_log(source_log, cfg["sourceRequestSha256"])

    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(artifact_zip, "r") as archive:
        safe_extract(archive, extract_dir)

    episode_dir = extract_dir / "episode"
    render_dir = extract_dir / "render"
    qa_dir = extract_dir / "qa"
    run_evidence_dir = extract_dir / "run-evidence"
    manifest = read_json(episode_dir / "manifest.json")
    render = read_json(render_dir / "render-report.json")
    run_evidence = read_json(run_evidence_dir / "run-evidence.json")
    avqa = read_json(qa_dir / "audio-video-qa.json")
    mixqa = read_json(qa_dir / "audio-mix-qa.json")
    videoqa = read_json(qa_dir / "video-qa.json")
    frameqa = read_json(qa_dir / "frame-visual-qa.json")

    source_run = int(cfg["sourceRunId"])
    source_artifact = int(cfg["sourceArtifactId"])
    source_request_sha = str(cfg["sourceRequestSha256"])
    source_commit = str(cfg["sourceCommitSha"])
    expected_video_sha = str(cfg["expectedVideoSha256"])
    expected_audio_sha = str(cfg["expectedAudioMixMp3Sha256"])
    expected_frames = int(cfg["expectedFrameCount"])

    if manifest.get("status") != "complete" or manifest.get("dryRun") is not False:
        raise EvidenceError("F122")
    if manifest.get("episodeId") != request.get("episodeId"):
        raise EvidenceError("F123")
    if str(manifest.get("sourceRunId")) != str(auth.get("reuseShardArtifactsFromRun")):
        raise EvidenceError("F124")
    chunks = manifest.get("completedChunks", [])
    if len(chunks) != 24:
        raise EvidenceError("F125", chunks=len(chunks))
    chunk_ids = [item.get("chunkId") for item in chunks]
    if chunk_ids != [f"chunk-{i:02d}" for i in range(1, 25)]:
        raise EvidenceError("F126")

    media_files = {"wav": 0, "mp3": 0}
    for item in chunks:
        for kind in ("wav", "mp3"):
            meta = item.get(kind) or {}
            path = inside(episode_dir, str(meta.get("path", "")))
            payload_size = path.stat().st_size
            payload_sha = sha256_file(path)
            if payload_size != int(meta.get("sizeBytes", -1)) or payload_sha != meta.get("sha256"):
                raise EvidenceError("F127", media_type=kind)
            media_files[kind] += 1
    if media_files != {"wav": 24, "mp3": 24}:
        raise EvidenceError("F128")

    reference_dir = episode_dir / "references"
    if not reference_dir.is_dir():
        raise EvidenceError("F129")
    for reference in (manifest.get("references") or {}).values():
        path = inside(reference_dir, str(reference.get("path", "")))
        if sha256_file(path) != reference.get("sha256"):
            raise EvidenceError("F129")
        import wave
        with wave.open(str(path), "rb") as audio:
            pcm = audio.readframes(audio.getnframes())
        if hashlib.sha256(pcm).hexdigest() != reference.get("pcmSha256"):
            raise EvidenceError("F130")

    if render.get("status") not in {"rendered-awaiting-qa", "pass"}:
        raise EvidenceError("F131")
    if render.get("newTtsOrModelInference") is not False:
        raise EvidenceError("F132")
    if render.get("sourceWavFilesModified") is not False:
        raise EvidenceError("F133")
    if int(render.get("framesWritten", 0)) != expected_frames:
        raise EvidenceError("F134", frames=int(render.get("framesWritten", 0)))
    if int(render.get("sceneCount", 0)) != 24:
        raise EvidenceError("F135")
    raw_video = inside(render_dir, str(render.get("picture", {}).get("file", "")))
    if sha256_file(raw_video) != render.get("picture", {}).get("sha256"):
        raise EvidenceError("F136")

    video_path = inside(qa_dir, "episode.mp4")
    audio_path = inside(qa_dir, "episode-audio-mix.mp3")
    video_sha = sha256_file(video_path)
    audio_sha = sha256_file(audio_path)
    if video_sha != expected_video_sha or video_sha != (avqa.get("video") or {}).get("sha256"):
        raise EvidenceError("F137")
    if audio_sha != expected_audio_sha or audio_sha != (avqa.get("finalMixedAudioMp3") or {}).get("sha256"):
        raise EvidenceError("F138")
    if avqa.get("status") != "pass" or avqa.get("passed") is not True:
        raise EvidenceError("F139")
    if mixqa.get("status") != "pass" or mixqa.get("passed") is not True:
        raise EvidenceError("F140")
    if videoqa.get("status") != "pass" or videoqa.get("passed") is not True:
        raise EvidenceError("F141")
    if frameqa.get("status") != "pass":
        raise EvidenceError("F142")

    frame_dir = render_dir / "frames"
    if not frame_dir.is_dir():
        raise EvidenceError("F143")
    fingerprints = frameqa.get("frameFingerprints", [])
    if len(fingerprints) != expected_frames or int(frameqa.get("frameCount", 0)) != expected_frames:
        raise EvidenceError("F143")
    expected_png_names = [str(item.get("file", "")) for item in fingerprints]
    if len(set(expected_png_names)) != expected_frames:
        raise EvidenceError("F144")
    actual_pngs = sorted(p.name for p in frame_dir.glob("*.png"))
    actual_svgs = sorted(p.name for p in frame_dir.glob("*.svg"))
    if len(actual_pngs) != expected_frames or len(actual_svgs) != expected_frames:
        raise EvidenceError("F145", png_frames=len(actual_pngs), svg_frames=len(actual_svgs))
    if sorted(expected_png_names) != actual_pngs:
        raise EvidenceError("F146")
    frame_digest = hashlib.sha256()
    for item in sorted(fingerprints, key=lambda row: row["file"]):
        frame_path = inside(frame_dir, item["file"])
        actual = sha256_file(frame_path)
        if actual != item.get("sha256"):
            raise EvidenceError("F147")
        frame_digest.update(item["file"].encode("ascii") + b":" + actual.encode("ascii") + b"\n")
    contrast = float(frameqa.get("contrastRatio", 0))
    minimum = float(frameqa.get("contrastMinimum", 0))
    flash_rate = float(frameqa.get("maxFlashEventsPerSecond", -1))
    flash_limit = float(frameqa.get("flashLimit", -1))
    if contrast < minimum or flash_rate > flash_limit:
        raise EvidenceError(
            "F148",
            contrast_ratio=contrast,
            contrast_minimum=minimum,
            flash_events_per_second=flash_rate,
            flash_limit=flash_limit,
        )

    video_duration = ffprobe_duration(video_path)
    audio_duration = ffprobe_duration(audio_path)
    av_difference = abs(video_duration - audio_duration)
    if av_difference > 0.15:
        raise EvidenceError(
            "F149",
            video_seconds=round(video_duration, 6),
            audio_seconds=round(audio_duration, 6),
            difference_seconds=round(av_difference, 6),
        )
    measurement = request.get("durationMeasurement") or {}
    measured_seconds = float(measurement.get("measuredSeconds", 0))
    if abs(video_duration - measured_seconds) > 0.001:
        raise EvidenceError("F150")
    if measurement.get("videoSha256") != video_sha:
        raise EvidenceError("F151")

    if run_evidence.get("runId") != source_run:
        raise EvidenceError("F152")
    if run_evidence.get("requestSha256") != source_request_sha:
        raise EvidenceError("F153")
    if run_evidence.get("githubSha") != source_commit or run_evidence.get("mainHeadSha") != source_commit:
        raise EvidenceError("F154")
    if run_evidence.get("inferenceThisRun") is not False:
        raise EvidenceError("F155")
    if run_evidence.get("inferenceSourceRunId") != int(auth.get("reuseShardArtifactsFromRun", 0)):
        raise EvidenceError("F156")
    if run_evidence.get("renderCompleted") is not True or run_evidence.get("allShardsCompleted") is not True:
        raise EvidenceError("F157")
    if run_evidence.get("publishPackageCreated") is not False:
        raise EvidenceError("F158")
    if run_evidence.get("audioVideoQaPassed") is not True or run_evidence.get("videoQaPassed") is not True:
        raise EvidenceError("F159")
    if run_evidence.get("ownerApproval") is not False or run_evidence.get("externalUpload") is not False:
        raise EvidenceError("F160")
    if float(run_evidence.get("spendUsd", -1)) != 0:
        raise EvidenceError("F161")

    verify = {
        "schemaVersion": 1,
        "mode": "finalize_from_evidence",
        "verified": True,
        "sourceRunId": source_run,
        "sourceArtifactId": source_artifact,
        "sourceArtifactSha256": actual_zip_sha,
        "sourceRequestSha256": source_request_sha,
        "sourceCommitSha": source_commit,
        "episodeId": request["episodeId"],
        "episodeType": request["episodeType"],
        "chunks": 24,
        "wavFiles": media_files["wav"],
        "mp3Files": media_files["mp3"],
        "mediaSha256AndSizesVerified": 48,
        "referencePcmVerified": len(manifest.get("references", {})),
        "renderSourceRunId": int(render["sourceRunId"]),
        "newTtsOrModelInference": False,
        "inferenceThisRun": False,
        "renderReused": True,
        "videoDurationSeconds": round(video_duration, 6),
        "audioDurationSeconds": round(audio_duration, 6),
        "audioVideoDifferenceSeconds": round(av_difference, 6),
        "videoSha256": video_sha,
        "audioMixMp3Sha256": audio_sha,
        "frameCount": expected_frames,
        "pngFramesSha256": frame_digest.hexdigest(),
        "svgFrameCount": len(actual_svgs),
        "audioVideoQaPassed": True,
        "audioMixQaPassed": mixqa.get("passed") is True,
        "videoQaPassed": True,
        "frameVisualQaPassedFromReport": True,
        "frameVisualQaOriginalEvidenceValue": run_evidence.get("frameVisualQaPassed"),
        "flashEventsPerSecond": flash_rate,
        "contrastRatio": contrast,
        "ownerApproval": False,
        "externalUpload": False,
        "spendUsd": 0,
        "originalRunEvidenceModified": False,
    }
    return verify


def write_seal_evidence(
    verification: dict[str, Any],
    package_path: Path,
    output_path: Path,
    *,
    finalizer_run_id: int,
    finalize_runs_before: int,
    max_finalize_runs: int,
) -> dict[str, Any]:
    if verification.get("verified") is not True or verification.get("mode") != "finalize_from_evidence":
        raise EvidenceError("F175")
    if verification.get("dryRun") is not True:
        raise EvidenceError("F176")
    package = read_json(package_path)
    if package.get("status") != "ready-for-owner-review":
        raise EvidenceError("F170")
    if package.get("approved_by_owner") is not False or package.get("externalUpload") is not False:
        raise EvidenceError("F171")
    if package.get("video", {}).get("sha256") != verification.get("videoSha256"):
        raise EvidenceError("F172")
    if package.get("audioMix", {}).get("sha256") != verification.get("audioMixMp3Sha256"):
        raise EvidenceError("F173")
    if finalize_runs_before >= max_finalize_runs:
        raise EvidenceError("F174", finalize_runs_before=finalize_runs_before, max_finalize_runs=max_finalize_runs)
    result = dict(verification)
    result.update({
        "dryRun": False,
        "mode": "finalize_from_evidence",
        "finalizerRunId": finalizer_run_id,
        "finalizeRunsBefore": finalize_runs_before,
        "maxFinalizeRuns": max_finalize_runs,
        "finalizeRunCountAfter": finalize_runs_before + 1,
        "publishPackageCreated": True,
        "packageStatus": package["status"],
        "approved_by_owner": False,
        "externalUpload": False,
        "state": "ready-for-owner-review-awaiting-owner",
    })
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-zip", type=Path)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--source-log", type=Path)
    parser.add_argument("--extract-dir", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--seal-report", type=Path)
    parser.add_argument("--package", type=Path)
    parser.add_argument("--finalizer-run-id", type=int)
    parser.add_argument("--finalize-runs-before", type=int)
    parser.add_argument("--mode", choices=("verify", "seal"), required=True)
    args = parser.parse_args()
    try:
        if args.mode == "verify":
            if args.artifact_zip is None or args.source_log is None or args.extract_dir is None or args.report is None:
                raise EvidenceError("F180")
            result = verify_evidence(args.artifact_zip, args.request, args.extract_dir, args.source_log)
            result["dryRun"] = True
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
            print(
                f"FINALIZE_EVIDENCE_VERIFY_PASS source_run_id={result['sourceRunId']} "
                f"artifact_id={result['sourceArtifactId']} frames={result['frameCount']} "
                f"video_sha256={result['videoSha256']} audio_sha256={result['audioMixMp3Sha256']}"
            )
            return 0
        if args.seal_report is None or args.package is None or args.report is None:
            raise EvidenceError("F181")
        verification = read_json(args.report)
        request = read_json(args.request)
        sealed = write_seal_evidence(
            verification,
            args.package,
            args.seal_report,
            finalizer_run_id=int(args.finalizer_run_id or 0),
            finalize_runs_before=int(args.finalize_runs_before or 0),
            max_finalize_runs=int(request["run_authorization"]["maxFinalizeRuns"]),
        )
        print(
            f"FINALIZE_EVIDENCE_SEAL_PASS source_run_id={sealed['sourceRunId']} "
            f"finalizer_run_id={sealed['finalizerRunId']} "
            f"finalize_runs={sealed['finalizeRunCountAfter']}/{sealed['maxFinalizeRuns']} "
            f"approved_by_owner=false external_upload=false"
        )
        return 0
    except EvidenceError as exc:
        metrics = " ".join(
            f"{key}={value:.6f}" if isinstance(value, float) else f"{key}={value}"
            for key, value in sorted(exc.metrics.items())
        )
        print(f"FINALIZE_EVIDENCE_FAIL code={exc.code}" + (f" {metrics}" if metrics else ""), file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, zipfile.BadZipFile, subprocess.SubprocessError):
        print("FINALIZE_EVIDENCE_FAIL code=F199", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
