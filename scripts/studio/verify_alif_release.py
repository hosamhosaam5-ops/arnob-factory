#!/usr/bin/env python3
"""Verify the owner-approved ALIF Release as a durable CI evidence source."""
from __future__ import annotations

import argparse
import array
import hashlib
import json
import math
import re
import subprocess
import sys
import urllib.error
import urllib.request
import wave
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from duration_estimator import fit_calibration  # noqa: E402
from evaluate_silma_seed import analyze_candidate, parse_internal_silences  # noqa: E402
from studio.frame_visual_qa import inspect_frames  # noqa: E402

API_URL = "https://api.github.com/repos/hosamhosaam5-ops/arnob-factory/releases/tags/alif-episode-v1"
DOWNLOAD_ROOT = "https://github.com/hosamhosaam5-ops/arnob-factory/releases/download/alif-episode-v1/"
CURRENT_STAGE = "startup"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON_OBJECT_REQUIRED")
    return value


def fetch_bytes(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "arnob-release-verifier", "Accept": "application/octet-stream"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        return response.read()


def run(args: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, check=True, capture_output=True, text=True, timeout=timeout,
        encoding="utf-8", errors="backslashreplace",
    )


def media_duration(path: Path) -> float:
    result = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], 60)
    value = float(result.stdout.strip())
    if not math.isfinite(value) or value <= 0:
        raise ValueError("MEDIA_DURATION_INVALID")
    return value


def pcm_metrics(path: Path) -> dict[str, float | int | str]:
    with wave.open(str(path), "rb") as stream:
        channels = stream.getnchannels()
        rate = stream.getframerate()
        width = stream.getsampwidth()
        frames = stream.getnframes()
        pcm = stream.readframes(frames)
    if channels != 1 or rate != 24000 or width != 2 or frames < 1:
        raise ValueError("DECODED_PCM_FORMAT_REJECT")
    samples = array.array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    peak = max((abs(value) for value in samples), default=0) / 32768.0
    rms = math.sqrt(sum(value * value for value in samples) / len(samples)) / 32768.0
    return {
        "sizeBytes": path.stat().st_size,
        "sha256": sha256_bytes(path.read_bytes()),
        "durationSeconds": round(frames / rate, 6),
        "peakAmplitude": round(peak, 8),
        "rmsAmplitude": round(rms, 8),
    }


def measure_internal_silence(path: Path) -> float:
    duration = media_duration(path)
    result = run([
        "ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-i", str(path),
        "-map", "0:a:0", "-af", "silencedetect=noise=-50dB:d=0.02",
        "-vn", "-f", "null", "-",
    ])
    intervals = parse_internal_silences(result.stderr, duration)
    return round(max((row["durationSeconds"] for row in intervals), default=0.0), 6)


def extract_frames(payload: bytes, target: Path) -> int:
    target.mkdir(parents=True, exist_ok=True)
    names: set[str] = set()
    count = 0
    with zipfile.ZipFile(__import__("io").BytesIO(payload)) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            raw = member.filename
            relative = PurePosixPath(raw)
            if (
                not raw or "\\" in raw or relative.is_absolute()
                or any(part in ("", ".", "..") for part in relative.parts)
                or (member.external_attr >> 16) & 0o170000 == 0o120000
            ):
                raise ValueError("FRAME_ARCHIVE_PATH_REJECT")
            if not relative.name.lower().endswith(".png"):
                continue
            if relative.name in names:
                raise ValueError("FRAME_ARCHIVE_DUPLICATE_NAME")
            names.add(relative.name)
            destination = target / relative.name
            destination.write_bytes(archive.read(member))
            count += 1
    if count != 535:
        raise ValueError("FRAME_ARCHIVE_COUNT_REJECT")
    return count


def normalize_frame_hashes(value: Any) -> dict[str, str]:
    rows: Any = value
    if isinstance(value, dict):
        for key in ("frames", "frameFingerprints", "files", "frameHashes"):
            if key in value:
                rows = value[key]
                break
        else:
            rows = [{"file": name, "sha256": digest} for name, digest in value.items()]
    if not isinstance(rows, list):
        raise ValueError("FRAME_HASH_SHAPE_REJECT")
    result: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("FRAME_HASH_ROW_REJECT")
        name = row.get("file") or row.get("path") or row.get("name")
        digest = row.get("sha256") or row.get("hash")
        if not isinstance(name, str) or not isinstance(digest, str):
            raise ValueError("FRAME_HASH_ROW_REJECT")
        name = PurePosixPath(name).name
        if not re.fullmatch(r"[A-Za-z0-9_.-]+\.png", name):
            raise ValueError("FRAME_HASH_NAME_REJECT")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("FRAME_HASH_DIGEST_REJECT")
        if name in result:
            raise ValueError("FRAME_HASH_DUPLICATE_REJECT")
        result[name] = digest
    if len(result) != 535:
        raise ValueError("FRAME_HASH_COUNT_REJECT")
    return result


def verify_pcm_references() -> dict[str, str]:
    fingerprints = read_json(ROOT / "assets/references/pcm-fingerprints.json")
    manifest = read_json(ROOT / "assets/references/reference-manifest.json")
    if fingerprints.get("references") != {
        name: {
            "path": record["path"], "sizeBytes": record["sizeBytes"],
            "sha256": record["sha256"], "pcmSha256": record["pcmSha256"],
            "sampleRate": record["sampleRate"], "channels": record["channels"],
            "sampleWidthBytes": record["sampleWidthBytes"], "samples": record["samples"],
        }
        for name, record in manifest["files"].items()
    }:
        raise ValueError("PCM_REFERENCE_PIN_DIVERGENCE")
    measured: dict[str, str] = {}
    for speaker, record in manifest["files"].items():
        path = ROOT / "assets/references" / record["path"]
        payload = path.read_bytes()
        if path.stat().st_size != record["sizeBytes"] or sha256_bytes(payload) != record["sha256"]:
            raise ValueError("PCM_REFERENCE_FILE_SHA_REJECT")
        with wave.open(str(path), "rb") as stream:
            channels = stream.getnchannels()
            rate = stream.getframerate()
            width = stream.getsampwidth()
            frames = stream.getnframes()
            pcm = stream.readframes(frames)
        if (
            channels != record["channels"] or rate != record["sampleRate"]
            or width != record["sampleWidthBytes"] or frames != record["samples"]
            or sha256_bytes(pcm) != record["pcmSha256"]
        ):
            raise ValueError("PCM_REFERENCE_CONTENT_REJECT")
        measured[speaker] = record["sha256"]
    return measured


def verify_model_and_duration_pins() -> dict[str, Any]:
    model_pins = read_json(ROOT / "studio/calibration/model-fingerprints.json")
    expected = {
        "silma": "f43256d0b78b8803c638aed0875da5a4b372b4a784690a0156e5baff14f7336c",
        "vocos": "97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a",
    }
    if {name: row.get("sha256") for name, row in model_pins.get("models", {}).items()} != expected:
        raise ValueError("MODEL_FINGERPRINT_PIN_REJECT")
    samples_path = ROOT / "studio/calibration/duration-samples-53.json"
    provenance = read_json(ROOT / "studio/calibration/duration-samples-53.provenance.json")
    payload = samples_path.read_bytes()
    if sha256_bytes(payload) != provenance.get("copiedFileSha256"):
        raise ValueError("DURATION_SAMPLE_SHA_REJECT")
    data = read_json(samples_path)
    samples = data.get("samples")
    if len(samples) != 53 or provenance.get("sampleCount") != 53:
        raise ValueError("DURATION_SAMPLE_COUNT_REJECT")
    fitted = fit_calibration(samples)
    selected = fitted.get("selected_model", {})
    if (
        fitted.get("sample_count") != 53
        or selected.get("feature") != "normalized_characters"
        or abs(float(selected["rmse_seconds"]) - 0.4544039441960848) > 1e-9
        or abs(float(selected["residual_sigma_seconds"]) - 0.46322814559733433) > 1e-9
    ):
        raise ValueError("DURATION_MODEL_REPRODUCTION_REJECT")
    return {
        "durationSampleCount": 53,
        "durationSamplesSha256": sha256_bytes(payload),
        "durationModel": "normalized_characters",
        "durationRmseSeconds": selected["rmse_seconds"],
        "durationResidualSigmaSeconds": selected["residual_sigma_seconds"],
        "modelFingerprints": expected,
    }


def report_pass(value: dict[str, Any]) -> bool:
    return value.get("passed") is True or value.get("status") == "pass"


def verify_release(output_dir: Path, contract_path: Path) -> dict[str, Any]:
    global CURRENT_STAGE
    CURRENT_STAGE = "release_metadata"
    contract = read_json(contract_path)
    release = json.loads(fetch_bytes(API_URL).decode("utf-8"))
    if (
        release.get("id") != contract.get("releaseId")
        or release.get("tag_name") != contract.get("tag")
        or release.get("draft") is not False
        or release.get("prerelease") is not False
    ):
        raise ValueError("RELEASE_IDENTITY_REJECT")
    CURRENT_STAGE = "release_asset_metadata"
    source_assets = {item.get("name"): item for item in release.get("assets", [])}
    output_dir.mkdir(parents=True, exist_ok=True)
    downloaded: dict[str, Path] = {}
    for expected in contract.get("assets", []):
        name = expected["name"]
        actual = source_assets.get(name)
        if (
            not isinstance(actual, dict)
            or actual.get("id") != expected["id"]
            or actual.get("size") != expected["sizeBytes"]
            or actual.get("digest") != "sha256:" + expected["sha256"]
        ):
            raise ValueError("RELEASE_ASSET_METADATA_REJECT")
        if expected.get("download") is False:
            continue
        payload = fetch_bytes(DOWNLOAD_ROOT + name)
        if len(payload) != expected["sizeBytes"] or sha256_bytes(payload) != expected["sha256"]:
            raise ValueError("RELEASE_ASSET_SHA256_OR_SIZE_REJECT")
        destination = output_dir / expected["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
        downloaded[name] = destination
    if len(source_assets) != len(contract.get("assets", [])):
        raise ValueError("RELEASE_ASSET_INVENTORY_COUNT_REJECT")

    CURRENT_STAGE = "sha256sums"
    checksums = downloaded["SHA256SUMS"].read_text(encoding="ascii")
    checksum_values = {
        tokens[0] for line in checksums.splitlines()
        if (tokens := line.split()) and re.fullmatch(r"[0-9a-f]{64}", tokens[0])
    }
    for name in [f"chunk-{index:02d}.mp3" for index in range(1, 9)] + ["alif-episode-v1.mp4", "manifest.json"]:
        expected = next(row for row in contract["assets"] if row["name"] == name)
        if expected["sha256"] not in checksum_values:
            raise ValueError("RELEASE_SHA256SUMS_ENTRY_MISSING")

    CURRENT_STAGE = "manifest"
    manifest = read_json(downloaded["manifest.json"])
    chunks = manifest.get("completedChunks")
    expected_ids = [f"chunk-{index:02d}" for index in range(1, 9)]
    if (
        manifest.get("episodeId") != "letter-alif"
        or manifest.get("status") != "complete"
        or manifest.get("dryRun") is not False
        or manifest.get("modelInferenceInvoked") is not True
        or not isinstance(chunks, list)
        or [item.get("chunkId") for item in chunks] != expected_ids
    ):
        raise ValueError("RELEASE_MANIFEST_IDENTITY_REJECT")

    CURRENT_STAGE = "silence_report"
    silence = read_json(downloaded["silencedetect-report.json"])
    if (
        silence.get("status") != "pass"
        or silence.get("thresholdSeconds") != 0.5
        or silence.get("noiseThreshold") != "-50dB"
        or silence.get("internalSilenceTrimmed") is not False
    ):
        raise ValueError("RELEASE_SILENCE_REPORT_CONTRACT_REJECT")
    silence_rows = {
        row.get("chunkId"): row for row in silence.get("rows", [])
        if row.get("media") == "mp3"
    }
    if set(silence_rows) != set(expected_ids):
        raise ValueError("RELEASE_MP3_SILENCE_COVERAGE_REJECT")

    CURRENT_STAGE = "mp3_measurements"
    mp3_durations: list[float] = []
    mp3_silences: dict[str, float] = {}
    for item in chunks:
        chunk_id = item["chunkId"]
        name = chunk_id + ".mp3"
        metadata = item.get("mp3", {})
        path = downloaded[name]
        expected_asset = next(row for row in contract["assets"] if row["name"] == name)
        if (
            metadata.get("sha256") != expected_asset["sha256"]
            or metadata.get("sizeBytes") != expected_asset["sizeBytes"]
        ):
            raise ValueError("RELEASE_MANIFEST_MP3_FINGERPRINT_REJECT")
        actual_duration = media_duration(path)
        if abs(actual_duration - float(metadata.get("durationSeconds", 0))) > 0.05:
            raise ValueError("RELEASE_MANIFEST_MP3_DURATION_REJECT")
        measured_silence = measure_internal_silence(path)
        if measured_silence >= 0.5:
            raise ValueError("RELEASE_MP3_INTERNAL_SILENCE_REJECT")
        row = silence_rows[chunk_id]
        if (
            row.get("sourcePass") is not True
            or row.get("edgeTrimmedPass") is not True
            or row.get("sourceLongestSilenceSeconds", 1.0) >= 0.5
            or row.get("edgeTrimmedLongestSilenceSeconds", 1.0) >= 0.5
        ):
            raise ValueError("RELEASE_MP3_SILENCE_REPORT_REJECT")
        mp3_durations.append(actual_duration)
        mp3_silences[chunk_id] = measured_silence

    CURRENT_STAGE = "chunk03_seed_and_silence"
    chunk03 = next(item for item in chunks if item["chunkId"] == "chunk-03")
    if chunk03.get("settings", {}).get("seed") != 4250:
        raise ValueError("RELEASE_CHUNK03_SEED_REJECT")
    if (
        silence_rows["chunk-03"].get("sourceLongestSilenceSeconds", 1.0) >= 0.45
        or silence_rows["chunk-03"].get("edgeTrimmedLongestSilenceSeconds", 1.0) >= 0.45
        or mp3_silences["chunk-03"] >= 0.45
    ):
        raise ValueError("RELEASE_CHUNK03_SILENCE_REJECT")

    CURRENT_STAGE = "chunk03_decoded_pcm_qa"
    import tempfile
    with tempfile.TemporaryDirectory(prefix="alif-release-qa-") as temporary:
        temporary_root = Path(temporary)
        wav_path = temporary_root / "chunk-03-decoded.wav"
        run([
            "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
            "-i", str(downloaded["chunk-03.mp3"]), "-map", "0:a:0",
            "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(wav_path),
        ], 120)
        pcm = pcm_metrics(wav_path)
        synthetic = dict(chunk03)
        synthetic["mp3"] = dict(chunk03["mp3"])
        synthetic["mp3"]["path"] = str(downloaded["chunk-03.mp3"])
        synthetic["wav"] = {
            "path": str(wav_path), "sizeBytes": pcm["sizeBytes"],
            "sha256": pcm["sha256"], "peakAmplitude": pcm["peakAmplitude"],
            "rmsAmplitude": pcm["rmsAmplitude"],
        }
        synthetic_manifest = temporary_root / "decoded-mp3-manifest.json"
        synthetic_manifest.write_text(
            json.dumps({"completedChunks": [synthetic]}, ensure_ascii=True),
            encoding="ascii",
        )
        seed_qa = analyze_candidate(
            downloaded["chunk-03.mp3"], wav_path, synthetic_manifest, "chunk-03",
            expected_duration=2.54, duration_tolerance=0.30,
            maximum_internal_silence=0.45,
        )
        if seed_qa.get("pass") is not True:
            raise ValueError("RELEASE_CHUNK03_DECODED_MP3_QA_REJECT")

    CURRENT_STAGE = "timeline_and_video_sync"
    timeline = read_json(downloaded["timeline.json"])
    if (
        not isinstance(timeline.get("segments"), list)
        or [row.get("chunkId") for row in timeline["segments"]] != expected_ids
        or abs(float(timeline.get("durationSeconds", 0)) - 22.26425) > 0.01
        or abs(float(timeline.get("interChunkPauseSeconds", -1)) - 0.2) > 0.001
    ):
        raise ValueError("RELEASE_TIMELINE_IDENTITY_REJECT")

    video = downloaded["alif-episode-v1.mp4"]
    video_duration = media_duration(video)
    if abs(video_duration - float(timeline["durationSeconds"])) > 0.15:
        raise ValueError("RELEASE_VIDEO_TIMELINE_SYNC_REJECT")
    CURRENT_STAGE = "audio_video_qa_reports"
    video_report = read_json(downloaded["video-qa-report.json"])
    audio_mix_report = read_json(downloaded["audio-mix-qa-report.json"])
    audio_video_report = read_json(downloaded["audio-video-qa-report.json"])
    render_report = read_json(downloaded["render-report.json"])
    if not report_pass(video_report) or not report_pass(audio_mix_report) or not report_pass(audio_video_report):
        raise ValueError("RELEASE_QA_REPORT_REJECT")
    report_measurements = video_report.get("measurements", {})
    report_limits = video_report.get("limits", {})
    if (
        report_limits.get("maxSilenceSegmentSeconds") != 0.5
        or report_limits.get("maxAvDurationDifferenceSeconds") != 0.15
        or report_limits.get("silenceNoise") != "-50dB"
        or report_measurements.get("avDurationDifferenceSeconds", 1.0) > 0.15
    ):
        raise ValueError("RELEASE_VIDEO_QA_LIMITS_OR_RESULT_REJECT")

    CURRENT_STAGE = "frame_archive_and_per_frame_hashes"
    frames_root = output_dir / "frames"
    frame_count = extract_frames(downloaded["frames-535.zip"].read_bytes(), frames_root)
    stored_hashes = json.loads(downloaded["frame-hashes.json"].read_text(encoding="utf-8"))
    expected_hashes = normalize_frame_hashes(stored_hashes)
    actual_visual = inspect_frames(frames_root)
    actual_hashes = {row["file"]: row["sha256"] for row in actual_visual["frameFingerprints"]}
    if actual_hashes != expected_hashes:
        raise ValueError("RELEASE_FRAME_FINGERPRINTS_REJECT")
    if actual_visual.get("status") != "pass":
        raise ValueError("RELEASE_FLICKER_OR_CONTRAST_REJECT")

    CURRENT_STAGE = "pcm_reference_fingerprints"
    pcm_references = verify_pcm_references()
    CURRENT_STAGE = "model_and_duration_calibration_fingerprints"
    pin_report = verify_model_and_duration_pins()
    return {
        "schemaVersion": 1,
        "releaseId": contract["releaseId"],
        "releaseTag": contract["tag"],
        "releaseMetadataVerified": True,
        "downloadedAssetCount": len(downloaded),
        "releaseAssetCount": len(source_assets),
        "releaseAssetSha256AndSizesVerified": True,
        "sha256sumsVerifiedForMp3AndVideoAndManifest": True,
        "mp3ChunkCount": len(chunks),
        "mp3DurationsSeconds": [round(value, 6) for value in mp3_durations],
        "measuredMp3InternalSilenceSeconds": mp3_silences,
        "silenceThresholdSeconds": 0.5,
        "silenceNoiseDb": "-50dB",
        "chunk03Seed": 4250,
        "chunk03DurationSeconds": seed_qa["durationSeconds"],
        "chunk03LongestInternalSilenceSeconds": seed_qa["longestInternalSilenceSeconds"],
        "chunk03DecodedPeakAmplitude": seed_qa["peakAmplitude"],
        "chunk03DecodedRmsAmplitude": seed_qa["rmsAmplitude"],
        "chunk03DurationPass": seed_qa["passesDuration"],
        "chunk03SilencePass": seed_qa["passesInternalSilence"],
        "chunk03PeakPass": seed_qa["passesPeakAmplitude"],
        "chunk03RmsPass": seed_qa["passesRms"],
        "timelineDurationSeconds": timeline["durationSeconds"],
        "videoDurationSeconds": video_duration,
        "videoTimelineDifferenceSeconds": round(abs(video_duration - float(timeline["durationSeconds"])), 6),
        "audioMixReportPassed": report_pass(audio_mix_report),
        "audioVideoReportPassed": report_pass(audio_video_report),
        "videoReportPassed": report_pass(video_report),
        "frameCount": frame_count,
        "flickerEventsPerSecond": actual_visual["maxFlashEventsPerSecond"],
        "flickerLimitPerSecond": actual_visual["flashLimit"],
        "contrastRatio": actual_visual["contrastRatio"],
        "contrastMinimum": actual_visual["contrastMinimum"],
        "pcmReferences": pcm_references,
        "durationCalibration": pin_report,
        "renderReportPresent": bool(render_report),
        "wavSourceRequirement": "original WAV absent from Release; MP3 decoded to PCM and measured under the same .95 peak, .01 RMS and .45 silence limits",
        "frameSourceRequirement": "535-frame Release ZIP downloaded, archive SHA-256 verified, all per-frame hashes and visual QA rechecked",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--contract", type=Path, default=ROOT / "studio/calibration/alif-episode-v1.json")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        report = verify_release(args.output_dir.resolve(), args.contract.resolve())
        destination = args.report or (args.output_dir / "release-verification.json")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )
        print(
            "ALIF_RELEASE_VERIFY_PASS "
            f"release_id={report['releaseId']} mp3={report['mp3ChunkCount']} "
            f"frames={report['frameCount']} chunk03_seed={report['chunk03Seed']} "
            f"chunk03_duration={report['chunk03DurationSeconds']:.6f} "
            f"chunk03_silence={report['chunk03LongestInternalSilenceSeconds']:.6f} "
            f"chunk03_peak={report['chunk03DecodedPeakAmplitude']:.8f} "
            f"chunk03_rms={report['chunk03DecodedRmsAmplitude']:.8f}"
        )
        return 0
    except Exception as exc:
        print(f"ALIF_RELEASE_VERIFY_FAIL stage={CURRENT_STAGE} error_type={type(exc).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
