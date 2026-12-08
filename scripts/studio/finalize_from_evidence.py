#!/usr/bin/env python3
"""Verify a completed render artifact for no-render/no-inference finalization."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

SOURCE_RUN_ID = 47043375547
SOURCE_ARTIFACT_ID = 15689042617
SOURCE_COMMIT_SHA = "3192c8b9eed257c8b62709669655dc832f130921"
SOURCE_ARTIFACT_SHA256 = "b2d0fcc47d5e82f608555576c19c5ec5620f7dc64620f3941747036b6f1d8ce9"
SOURCE_REQUEST_SHA256 = "fc11a710a6d9af89fb4fb5e838da44ad0e7810fbe28b304d21064c1576c08189"
SOURCE_MP4_SHA256 = "0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a"
SOURCE_SHARD_RUN_ID = 46860759664
MEASURED_DURATION_SECONDS = 63.291667
MAX_AV_DIFFERENCE_SECONDS = 0.15
EXPECTED_SEGMENTS = 24
EXPECTED_FRAMES = 1519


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


def read_object(path: Path, code: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise EvidenceError(code) from None
    if not isinstance(value, dict):
        raise EvidenceError(code)
    return value


def child_file(root: Path, relative: str, code: str) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute() or not candidate.parts or any(part in {"", ".", ".."} for part in candidate.parts):
        raise EvidenceError(code)
    target = (root / candidate).resolve()
    resolved_root = root.resolve()
    if resolved_root not in target.parents or not target.is_file():
        raise EvidenceError(code)
    return target


def ffprobe_stream_duration(path: Path, codec_type: str) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_type,duration:format=duration",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True, check=True, timeout=60,
    )
    value = json.loads(result.stdout)
    stream = next(row for row in value["streams"] if row.get("codec_type") == codec_type)
    return float(stream.get("duration") or value["format"]["duration"])


def verify_media_rows(episode_dir: Path, chunks: list[dict[str, Any]]) -> dict[str, int]:
    wavs: set[str] = set()
    mp3s: set[str] = set()
    verified = {"wav": 0, "mp3": 0}
    for chunk in chunks:
        if not isinstance(chunk, dict):
            raise EvidenceError("F101")
        for key, suffix in (("wav", ".wav"), ("mp3", ".mp3")):
            metadata = chunk.get(key)
            if not isinstance(metadata, dict):
                raise EvidenceError("F102")
            path_name = metadata.get("path")
            expected_hash = metadata.get("sha256")
            expected_size = metadata.get("sizeBytes")
            if (
                not isinstance(path_name, str)
                or not isinstance(expected_hash, str)
                or len(expected_hash) != 64
                or not isinstance(expected_size, int)
                or isinstance(expected_size, bool)
                or Path(path_name).suffix.lower() != suffix
            ):
                raise EvidenceError("F103")
            path = child_file(episode_dir, path_name, "F104")
            actual_size = path.stat().st_size
            actual_hash = sha256_file(path)
            if actual_size != expected_size or actual_hash != expected_hash:
                raise EvidenceError("F105", file_count=verified[key])
            key_set = wavs if key == "wav" else mp3s
            if path_name in key_set:
                raise EvidenceError("F106")
            key_set.add(path_name)
            verified[key] += 1
    if verified != {"wav": EXPECTED_SEGMENTS, "mp3": EXPECTED_SEGMENTS}:
        raise EvidenceError("F107", wav=verified["wav"], mp3=verified["mp3"])
    return verified


def verify_frame_fingerprints(source_dir: Path, avqa: dict[str, Any], frameqa: dict[str, Any]) -> int:
    render_frames = source_dir / "render" / "frames"
    av_rows = avqa.get("frameFingerprints")
    visual_rows = frameqa.get("frameFingerprints")
    if not isinstance(av_rows, list) or not isinstance(visual_rows, list):
        raise EvidenceError("F201")
    if len(av_rows) != EXPECTED_FRAMES or len(visual_rows) != EXPECTED_FRAMES:
        raise EvidenceError("F202", av_frames=len(av_rows), visual_frames=len(visual_rows))
    by_visual = {row.get("file"): row.get("sha256") for row in visual_rows if isinstance(row, dict)}
    if len(by_visual) != EXPECTED_FRAMES:
        raise EvidenceError("F203")
    observed = sorted(render_frames.glob("frame_*.png"))
    if len(observed) != EXPECTED_FRAMES:
        raise EvidenceError("F204", actual_frames=len(observed))
    for path in observed:
        actual = sha256_file(path)
        if by_visual.get(path.name) != actual:
            raise EvidenceError("F205", frame_index=len([p for p in observed if p.name < path.name]))
    by_av = {row.get("file"): row.get("sha256") for row in av_rows if isinstance(row, dict)}
    if len(by_av) != EXPECTED_FRAMES:
        raise EvidenceError("F206")
    for path in observed:
        actual = sha256_file(path)
        if by_av.get(path.name) != actual:
            raise EvidenceError("F207", frame_index=len([p for p in observed if p.name < path.name]))
    return len(observed)


def verify_evidence(
    source_dir: Path,
    *,
    artifact_digest: str,
    request: dict[str, Any],
) -> dict[str, Any]:
    if artifact_digest != f"sha256:{SOURCE_ARTIFACT_SHA256}":
        raise EvidenceError("F001")
    duration_source = request.get("durationSource")
    if not isinstance(duration_source, dict):
        raise EvidenceError("F002")
    expected_source = {
        "kind": "rendered-video",
        "runId": SOURCE_RUN_ID,
        "artifactId": SOURCE_ARTIFACT_ID,
        "artifactZipSha256": SOURCE_ARTIFACT_SHA256,
        "videoSha256": SOURCE_MP4_SHA256,
    }
    if any(duration_source.get(key) != value for key, value in expected_source.items()):
        raise EvidenceError("F003")

    episode_dir = source_dir / "episode"
    manifest = read_object(episode_dir / "manifest.json", "F010")
    evidence = read_object(source_dir / "run-evidence" / "run-evidence.json", "F011")
    render_report = read_object(source_dir / "render" / "render-report.json", "F012")
    avqa = read_object(source_dir / "qa" / "audio-video-qa.json", "F013")
    audio_mix_qa = read_object(source_dir / "qa" / "audio-mix-qa.json", "F014")
    video_qa = read_object(source_dir / "qa" / "video-qa.json", "F015")
    frame_qa = read_object(source_dir / "qa" / "frame-visual-qa.json", "F016")

    if manifest.get("status") != "complete" or manifest.get("episodeId") != request.get("episodeId"):
        raise EvidenceError("F020")
    chunks = manifest.get("completedChunks")
    if not isinstance(chunks, list) or len(chunks) != EXPECTED_SEGMENTS:
        raise EvidenceError("F021", segments=len(chunks) if isinstance(chunks, list) else 0)
    media_counts = verify_media_rows(episode_dir, chunks)

    if (
        evidence.get("runId") != SOURCE_RUN_ID
        or evidence.get("githubSha") != SOURCE_COMMIT_SHA
        or evidence.get("requestSha256") != SOURCE_REQUEST_SHA256
        or evidence.get("inferenceStarted") is not True
        or evidence.get("inferenceThisRun") is not False
        or evidence.get("inferenceSourceRunId") != SOURCE_SHARD_RUN_ID
        or evidence.get("allShardsCompleted") is not True
        or evidence.get("renderCompleted") is not True
        or evidence.get("publishPackageCreated") is not False
    ):
        raise EvidenceError("F022")
    for key in ("audioVideoQaPassed", "audioMixQaPassed", "videoQaPassed"):
        if evidence.get(key) is not True:
            raise EvidenceError("F023")

    if avqa.get("passed") is not True or avqa.get("status") != "pass":
        raise EvidenceError("F030")
    if audio_mix_qa.get("passed") is not True:
        raise EvidenceError("F031")
    if video_qa.get("passed") is not True:
        raise EvidenceError("F032")
    if frame_qa.get("status") != "pass":
        raise EvidenceError("F033")

    mp4 = source_dir / "qa" / "episode.mp4"
    mp3 = source_dir / "qa" / "episode-audio-mix.mp3"
    if not mp4.is_file() or not mp3.is_file():
        raise EvidenceError("F040")
    mp4_hash, mp3_hash = sha256_file(mp4), sha256_file(mp3)
    if mp4_hash != SOURCE_MP4_SHA256 or mp4_hash != evidence.get("videoSha256") or mp4_hash != avqa.get("video", {}).get("sha256"):
        raise EvidenceError("F041")
    if mp3_hash != evidence.get("audioMixMp3Sha256") or mp3_hash != avqa.get("finalMixedAudioMp3", {}).get("sha256"):
        raise EvidenceError("F042")

    video_seconds = ffprobe_stream_duration(mp4, "video")
    audio_seconds = ffprobe_stream_duration(mp3, "audio")
    av_delta = abs(video_seconds - audio_seconds)
    if abs(video_seconds - MEASURED_DURATION_SECONDS) > 0.001:
        raise EvidenceError("F043", video_seconds=video_seconds, expected_seconds=MEASURED_DURATION_SECONDS)
    if av_delta > MAX_AV_DIFFERENCE_SECONDS:
        raise EvidenceError("F044", video_seconds=video_seconds, audio_seconds=audio_seconds, delta_seconds=av_delta)
    reported_av_delta = avqa.get("avDurationDifferenceSeconds")
    if not isinstance(reported_av_delta, (int, float)) or abs(float(reported_av_delta) - av_delta) > 0.001:
        raise EvidenceError("F046", measured_delta_seconds=av_delta)

    measured_render_duration = render_report.get("picture", {}).get("durationSeconds")
    if not isinstance(measured_render_duration, (int, float)) or abs(float(measured_render_duration) - MEASURED_DURATION_SECONDS) > 0.001:
        raise EvidenceError("F045")
    frame_count = verify_frame_fingerprints(source_dir, avqa, frame_qa)

    # Uploaded logs must remain ASCII; content media and reports are not scanned as logs.
    log_files = [path for path in source_dir.rglob("*.log") if path.is_file()]
    arabic_codepoints = 0
    for path in log_files:
        arabic_codepoints += sum(
            1 for char in path.read_text(encoding="utf-8", errors="replace")
            if "\u0600" <= char <= "\u06ff"
        )
    if arabic_codepoints:
        raise EvidenceError("F050", arabic_codepoints=arabic_codepoints, log_files=len(log_files))

    return {
        "schemaVersion": 1,
        "sourceRunId": SOURCE_RUN_ID,
        "sourceCommitSha": SOURCE_COMMIT_SHA,
        "sourceArtifactId": SOURCE_ARTIFACT_ID,
        "sourceArtifactSha256": SOURCE_ARTIFACT_SHA256,
        "sourceRequestSha256": SOURCE_REQUEST_SHA256,
        "requestSha256": request.get("run_authorization", {}).get("requestSha256"),
        "sourceInferenceRunId": SOURCE_SHARD_RUN_ID,
        "newInferenceInvoked": False,
        "newRenderInvoked": False,
        "renderAlreadyCompleted": True,
        "qa": {
            "audioVideo": "pass",
            "audioMix": "pass",
            "video": "pass",
            "frameVisual": "pass",
        },
        "segmentCount": len(chunks),
        "wavCount": media_counts["wav"],
        "mp3Count": media_counts["mp3"],
        "frameCount": frame_count,
        "videoDurationSeconds": round(video_seconds, 6),
        "audioDurationSeconds": round(audio_seconds, 6),
        "avDurationDifferenceSeconds": round(av_delta, 6),
        "lufsBefore": avqa.get("lufs", {}).get("before"),
        "lufsAfter": avqa.get("lufs", {}).get("after"),
        "rawSilenceSeconds": avqa.get("audioMeasurements", {}).get("rawVoiceTrack", {}).get("maxSilenceSegmentSeconds"),
        "mixedSilenceSeconds": avqa.get("audioMeasurements", {}).get("finalMixedTrack", {}).get("maxSilenceSegmentSeconds"),
        "rawPeak": avqa.get("audioMeasurements", {}).get("rawVoiceTrack", {}).get("peakAmplitude"),
        "mixedPeak": avqa.get("audioMeasurements", {}).get("finalMixedTrack", {}).get("peakAmplitude"),
        "flashEventsPerSecond": frame_qa.get("maxFlashEventsPerSecond"),
        "contrastRatio": frame_qa.get("contrastRatio"),
        "frameFps": frame_qa.get("fps"),
        "videoSha256": mp4_hash,
        "audioMixMp3Sha256": mp3_hash,
        "arabicCodepointsInLogs": arabic_codepoints,
        "logFileCount": len(log_files),
        "publishPackageCreated": False,
    }




LETTER_B_SOURCE_RUN_ID = 48010589225
LETTER_B_SOURCE_ARTIFACT_ID = 16145803908
LETTER_B_SOURCE_COMMIT_SHA = "04d8e791607d677f6a86f7e21f8bf268bfb89d2d"
LETTER_B_SOURCE_ARTIFACT_SHA256 = "b692e1db986a5a0d11bd03b8305b392a75ca93c88ec77bc6f68f004561498acb"
LETTER_B_REQUEST_SHA256 = "27c5c4525e1dd859ba16155dfd54ed5dcc50cc10516605783f80d883a8aad9c8"
LETTER_B_SOURCE_INFERENCE_RUN_ID = 47314717547
LETTER_B_EXPECTED_SEGMENTS = 20
LETTER_B_ARTIFACT_SIZE_BYTES = 6470032


def request_identity_sha256(request: dict[str, Any]) -> str:
    identity = dict(request)
    identity.pop("run_authorization", None)
    payload = json.dumps(identity, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def validate_letter_b_finalize_authorization(
    request: dict[str, Any],
    *,
    prior_finalize_runs: int,
    prior_render_failures: int,
    new_inference_runs_before: int,
    inference_invoked: bool = False,
) -> dict[str, Any]:
    auth = request.get("run_authorization")
    if not isinstance(auth, dict):
        raise EvidenceError("LB001")
    if request_identity_sha256(request) != LETTER_B_REQUEST_SHA256:
        raise EvidenceError("LB002")
    expected = {
        "authorized": True,
        "scope": "one-time-run",
        "requestSha256": LETTER_B_REQUEST_SHA256,
        "authorizationBaseSha": "b837e05bae77c63fadbff436d636433c73dfbd3a",
        "maxPreInferenceFailures": 8,
        "maxRuns": 10,
        "maxNewInferenceRuns": 3,
        "maxRenderFailures": 2,
        "maxFinalizeRuns": 3,
        "reuseShardArtifactsFromRun": "47314717547",
        "countResumeSourceAsInference": True,
        "allowedNewInferenceChunkIds": [
            "chunk-09", "chunk-10", "chunk-11", "chunk-12", "chunk-13", "chunk-14",
        ],
        "resumeCandidateSeeds": {"chunk-08": 4245},
        "previousRequestSha256": "5e826847862a54c3cfd723acfeccae651b88f5c9f7eed110aed0605257947508",
    }
    if any(auth.get(key) != value for key, value in expected.items()):
        raise EvidenceError("LB003")
    if request.get("spendLimitUsd") != 0 or request.get("externalUpload") is not False:
        raise EvidenceError("LB004")
    if request.get("approved_by_owner") is not False:
        raise EvidenceError("LB005")
    if inference_invoked:
        raise EvidenceError("LB006")
    if not isinstance(prior_finalize_runs, int) or prior_finalize_runs < 0:
        raise EvidenceError("LB007")
    if prior_finalize_runs >= auth["maxFinalizeRuns"]:
        raise EvidenceError("LB008", prior_finalize_runs=prior_finalize_runs, maximum=auth["maxFinalizeRuns"])
    if not isinstance(prior_render_failures, int) or prior_render_failures < 0:
        raise EvidenceError("LB009")
    if prior_render_failures >= auth["maxRenderFailures"]:
        raise EvidenceError("LB010", prior_render_failures=prior_render_failures, maximum=auth["maxRenderFailures"])
    if not isinstance(new_inference_runs_before, int) or new_inference_runs_before < 0:
        raise EvidenceError("LB011")
    if new_inference_runs_before > auth["maxNewInferenceRuns"]:
        raise EvidenceError(
            "LB012",
            new_inference_runs_before=new_inference_runs_before,
            maximum=auth["maxNewInferenceRuns"],
        )
    return {
        "requestSha256": LETTER_B_REQUEST_SHA256,
        "maxRenderFailures": auth["maxRenderFailures"],
        "maxFinalizeRuns": auth["maxFinalizeRuns"],
        "maxNewInferenceRuns": auth["maxNewInferenceRuns"],
        "priorFinalizeRuns": prior_finalize_runs,
        "priorRenderFailures": prior_render_failures,
        "newInferenceRunCountBeforeRun": new_inference_runs_before,
        "newInferenceInvoked": False,
    }


def verify_letter_b_evidence(
    source_dir: Path,
    *,
    artifact_digest: str,
    artifact_size_bytes: int,
    request: dict[str, Any],
    prior_finalize_runs: int,
    history_report: dict[str, Any],
    approved_script_path: Path | None = None,
) -> dict[str, Any]:
    if artifact_digest != f"sha256:{LETTER_B_SOURCE_ARTIFACT_SHA256}":
        raise EvidenceError("LB020")
    if artifact_size_bytes != LETTER_B_ARTIFACT_SIZE_BYTES:
        raise EvidenceError("LB021", artifact_size_bytes=artifact_size_bytes)
    if request.get("episodeId") != "letter-b-lesson-20261204" or request.get("id") != "letter-b-lesson-20261204":
        raise EvidenceError("LB022")
    if history_report.get("requestSha256") != LETTER_B_REQUEST_SHA256 or history_report.get("passed") is not True:
        raise EvidenceError("LB023")
    auth = request.get("run_authorization", {})
    if (
        history_report.get("maxNewInferenceRuns") != auth.get("maxNewInferenceRuns")
        or history_report.get("maxRuns") != auth.get("maxRuns")
        or history_report.get("maxRenderFailures") != auth.get("maxRenderFailures")
        or history_report.get("maxPreInferenceFailures") != auth.get("maxPreInferenceFailures")
        or history_report.get("preInferenceFailuresBeforeRun", 0) > auth.get("maxPreInferenceFailures", -1)
        or history_report.get("matchedRunCount", 0) >= auth.get("maxRuns", 0)
    ):
        raise EvidenceError("LB024")
    auth_report = validate_letter_b_finalize_authorization(
        request,
        prior_finalize_runs=prior_finalize_runs,
        prior_render_failures=history_report.get("renderFailuresBeforeRun"),
        new_inference_runs_before=history_report.get("newInferenceRunCountBeforeRun"),
        inference_invoked=False,
    )

    episode_dir = source_dir / "episode"
    manifest = read_object(episode_dir / "manifest.json", "LB030")
    run_evidence = read_object(source_dir / "run-evidence" / "run-evidence.json", "LB031")
    if (
        manifest.get("status") != "complete"
        or manifest.get("dryRun") is not False
        or manifest.get("episodeId") != "letter-b-lesson-20261204"
    ):
        raise EvidenceError("LB032")
    if (
        run_evidence.get("runId") != LETTER_B_SOURCE_RUN_ID
        or run_evidence.get("githubSha") != LETTER_B_SOURCE_COMMIT_SHA
        or run_evidence.get("requestSha256") != LETTER_B_REQUEST_SHA256
        or run_evidence.get("inferenceStarted") is not True
        or run_evidence.get("inferenceThisRun") is not True
        or run_evidence.get("inferenceSourceRunId") != LETTER_B_SOURCE_INFERENCE_RUN_ID
        or run_evidence.get("allShardsCompleted") is not True
        or run_evidence.get("renderCompleted") is not False
        or run_evidence.get("publishPackageCreated") is not False
        or run_evidence.get("ownerApproval") is not False
        or run_evidence.get("externalUpload") is not False
        or run_evidence.get("spendUsd") != 0
    ):
        raise EvidenceError("LB033")

    chunks = manifest.get("completedChunks")
    source_manifest = manifest.get("sourceManifest")
    source_chunks = source_manifest.get("chunks") if isinstance(source_manifest, dict) else None
    if not isinstance(chunks, list) or len(chunks) != LETTER_B_EXPECTED_SEGMENTS:
        raise EvidenceError("LB040", segment_count=len(chunks) if isinstance(chunks, list) else 0)
    if not isinstance(source_chunks, list) or len(source_chunks) != LETTER_B_EXPECTED_SEGMENTS:
        raise EvidenceError("LB041")
    source_info = source_manifest.get("source")
    script_path = approved_script_path or Path(str(request.get("sourceScript", "")))
    if (
        not isinstance(source_info, dict)
        or source_info.get("scriptId") != request.get("id")
        or not isinstance(source_info.get("inputSha256"), str)
        or manifest.get("episodeScriptSha256") != source_info.get("inputSha256")
        or not script_path.is_file()
        or sha256_file(script_path) != source_info.get("inputSha256")
    ):
        raise EvidenceError("LB035")

    expected_ids = [f"chunk-{index:02d}" for index in range(1, LETTER_B_EXPECTED_SEGMENTS + 1)]
    source_by_id = {
        row.get("chunkId"): row for row in source_chunks
        if isinstance(row, dict) and isinstance(row.get("chunkId"), str)
    }
    completed_ids = [row.get("chunkId") if isinstance(row, dict) else None for row in chunks]
    if completed_ids != expected_ids or len(source_by_id) != LETTER_B_EXPECTED_SEGMENTS:
        raise EvidenceError("LB042")
    if list(source_by_id) != expected_ids:
        raise EvidenceError("LB043")

    counts = {"wav": 0, "mp3": 0}
    seen_paths = {"wav": set(), "mp3": set()}
    restored_labels: list[str] = []
    for row in chunks:
        chunk_id = row["chunkId"]
        approved = source_by_id[chunk_id]
        if row.get("speakerId") != approved.get("speakerId"):
            raise EvidenceError("LB044")
        approved_label = approved.get("speakerArabic")
        if not isinstance(approved_label, str) or not approved_label.strip():
            raise EvidenceError("LB045")
        existing_label = row.get("speakerArabic")
        if existing_label is None:
            restored_labels.append(chunk_id)
        elif existing_label != approved_label:
            raise EvidenceError("LB046")

        for key, suffix, directory in (("wav", ".wav", "chunks"), ("mp3", ".mp3", "mp3")):
            metadata = row.get(key)
            if not isinstance(metadata, dict):
                raise EvidenceError("LB047")
            relative = metadata.get("path")
            digest = metadata.get("sha256")
            size = metadata.get("sizeBytes")
            path = Path(relative) if isinstance(relative, str) else Path("/")
            if (
                path.is_absolute()
                or len(path.parts) != 2
                or path.parts[0] != directory
                or path.suffix.lower() != suffix
                or not isinstance(digest, str)
                or len(digest) != 64
                or not isinstance(size, int)
                or isinstance(size, bool)
            ):
                raise EvidenceError("LB048")
            if relative in seen_paths[key]:
                raise EvidenceError("LB049")
            seen_paths[key].add(relative)
            media_path = child_file(episode_dir, relative, "LB050")
            if media_path.stat().st_size != size or sha256_file(media_path) != digest:
                raise EvidenceError("LB051", media_count=counts[key])
            counts[key] += 1
    if counts != {"wav": LETTER_B_EXPECTED_SEGMENTS, "mp3": LETTER_B_EXPECTED_SEGMENTS}:
        raise EvidenceError("LB052", wav=counts["wav"], mp3=counts["mp3"])
    if restored_labels != ["chunk-08"]:
        raise EvidenceError("LB053", missing_label_count=len(restored_labels))

    manifest_path = episode_dir / "manifest.json"
    report = {
        "schemaVersion": 1,
        "mode": "letter-b-render-from-verified-evidence",
        "sourceRunId": LETTER_B_SOURCE_RUN_ID,
        "sourceCommitSha": LETTER_B_SOURCE_COMMIT_SHA,
        "sourceArtifactId": LETTER_B_SOURCE_ARTIFACT_ID,
        "sourceArtifactSha256": LETTER_B_SOURCE_ARTIFACT_SHA256,
        "sourceArtifactSizeBytes": LETTER_B_ARTIFACT_SIZE_BYTES,
        "requestSha256": LETTER_B_REQUEST_SHA256,
        "manifestSha256": sha256_file(manifest_path),
        "segmentCount": len(chunks),
        "wavCount": counts["wav"],
        "mp3Count": counts["mp3"],
        "speakerLabelsRestoredInRendererMemory": restored_labels,
        "speakerLabelSource": "embedded-approved-sourceManifest",
        "allMediaSha256AndSizesVerified": True,
        "sourceManifestUnmodified": True,
        "newInferenceInvoked": False,
        "newRenderInvoked": False,
        "priorFinalizeRuns": prior_finalize_runs,
        "priorRenderFailures": auth_report["priorRenderFailures"],
        "newInferenceRunCountBeforeRun": auth_report["newInferenceRunCountBeforeRun"],
        "maxNewInferenceRuns": auth_report["maxNewInferenceRuns"],
        "maxRenderFailures": auth_report["maxRenderFailures"],
        "maxFinalizeRuns": auth_report["maxFinalizeRuns"],
        "authorization": auth_report,
    }
    return report



def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("--request", type=Path, required=True)
    verify.add_argument("--source-dir", type=Path, required=True)
    verify.add_argument("--artifact-digest", required=True)
    verify.add_argument("--report", type=Path, required=True)
    prepare = sub.add_parser("prepare-letter-b")
    prepare.add_argument("--request", type=Path, required=True)
    prepare.add_argument("--source-dir", type=Path, required=True)
    prepare.add_argument("--artifact-digest", required=True)
    prepare.add_argument("--artifact-size-bytes", type=int, required=True)
    prepare.add_argument("--prior-finalize-runs", type=int, required=True)
    prepare.add_argument("--history-report", type=Path, required=True)
    prepare.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    try:
        request = read_object(args.request, "F060")
        if args.mode == "prepare-letter-b":
            history_report = read_object(args.history_report, "LB060")
            report = verify_letter_b_evidence(
                args.source_dir,
                artifact_digest=args.artifact_digest,
                artifact_size_bytes=args.artifact_size_bytes,
                request=request,
                prior_finalize_runs=args.prior_finalize_runs,
                history_report=history_report,
            )
        else:
            report = verify_evidence(
                args.source_dir,
                artifact_digest=args.artifact_digest,
                request=request,
            )
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )
        if args.mode == "prepare-letter-b":
            print(
                f"LETTER_B_EVIDENCE_PREPARE_PASS source_run={report['sourceRunId']} "
                f"segments={report['segmentCount']} wav={report['wavCount']} mp3={report['mp3Count']} "
                f"speaker_labels_restored={len(report['speakerLabelsRestoredInRendererMemory'])} "
                f"prior_finalize_runs={report['priorFinalizeRuns']} "
                f"prior_render_failures={report['priorRenderFailures']} "
                f"new_inference_runs={report['newInferenceRunCountBeforeRun']} "
                "new_inference=false render_started=false"
            )
        else:
            print(
                f"FINALIZE_EVIDENCE_PASS source_run={report['sourceRunId']} "
                f"segments={report['segmentCount']} frames={report['frameCount']} "
                f"video_seconds={report['videoDurationSeconds']:.6f} "
                f"av_delta_seconds={report['avDurationDifferenceSeconds']:.6f} "
                f"mp4_sha256={report['videoSha256']} "
                f"mp3_sha256={report['audioMixMp3Sha256']}"
            )
        return 0
    except EvidenceError as exc:
        metrics = " ".join(
            f"{key}={value:.6f}" if isinstance(value, float) else f"{key}={value}"
            for key, value in sorted(exc.metrics.items())
        )
        print(f"FINALIZE_EVIDENCE_FAIL code={exc.code}" + (f" {metrics}" if metrics else ""))
        return 2
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(f"FINALIZE_EVIDENCE_FAIL code=F900 exception={type(exc).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
