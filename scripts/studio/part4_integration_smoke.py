#!/usr/bin/env python3
"""Part 4 integration preflight: actual Method A references and synthetic merge/render/QA."""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import silma_episode  # noqa: E402
from studio import merge_silma_shards  # noqa: E402
from render_character_episode import caption_baselines  # noqa: E402


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_ascii(args: list[str], label: str, *, cwd: Path = ROOT) -> str:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "ascii:backslashreplace"
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True,
                            encoding="utf-8", errors="backslashreplace", timeout=900)
    combined = result.stdout + result.stderr
    arabic = sum(1 for char in combined if "\u0600" <= char <= "\u06ff")
    if arabic:
        raise RuntimeError(f"{label}_ARABIC_LOG_REJECT count={arabic}")
    if result.returncode != 0:
        detail = combined.encode("ascii", "backslashreplace").decode("ascii")[-1200:]
        raise RuntimeError(f"{label}_FAILED exit={result.returncode} detail={detail}")
    return combined


def write_tone(path: Path, seconds: float = 4.0, frequency: float = 440.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 24000
    amplitude = 4200
    frames = bytearray()
    for index in range(int(sample_rate * seconds)):
        sample = int(amplitude * math.sin(2 * math.pi * frequency * index / sample_rate))
        frames.extend(sample.to_bytes(2, "little", signed=True))
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(bytes(frames))


def write_mp3(wav_path: Path, mp3_path: Path) -> None:
    run_ascii([
        "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        "-i", str(wav_path), "-map", "0:a:0", "-ar", "24000", "-ac", "1",
        "-b:a", "128k", str(mp3_path),
    ], "SYNTHETIC_MP3")


def build_validation_manifest(root: Path, persona: str, references_dir: Path) -> tuple[Path, Path]:
    settings = {
        "pistachio": {"voice": "ar+f3", "speed": 160, "pitch": 68, "speakerArabic": "فستق"},
        "hazelnut": {"voice": "ar+m3", "speed": 140, "pitch": 43, "speakerArabic": "بندق"},
    }[persona]
    case = root / f"validate-{persona}"
    output = case / "output"
    references = silma_episode.snapshot_method_a_references(output, references_dir)
    wav_path = output / "chunks" / "chunk-01.wav"
    mp3_path = output / "mp3" / "chunk-01.mp3"
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    write_tone(wav_path)
    write_mp3(wav_path, mp3_path)
    chunk = {
        "chunkId": "chunk-01",
        "speakerId": persona,
        "speakerArabic": settings["speakerArabic"],
        "text": "بَيْتٌ",
        "settings": {
            "method": "A",
            "voice": settings["voice"],
            "referenceSpeed": settings["speed"],
            "referencePitch": settings["pitch"],
            "synthesisSpeed": 1.0,
            "nfeStep": 16,
        },
        "timing": {
            "cpuSeconds": 1.0,
            "wallSeconds": 1.0,
            "audioDurationSeconds": 4.0,
            "rtf": 0.25,
            "cpuRtf": 0.25,
            "encodeWallSeconds": 0.01,
        },
        "wav": {"path": "chunks/chunk-01.wav", "sha256": sha(wav_path), "sizeBytes": wav_path.stat().st_size},
        "mp3": {"path": "mp3/chunk-01.mp3", "sha256": sha(mp3_path), "sizeBytes": mp3_path.stat().st_size},
    }
    script = {"schemaVersion": 1, "episodeId": f"synthetic-{persona}", "chunks": [chunk]}
    script_path = case / "shard.json"
    script_path.parent.mkdir(parents=True, exist_ok=True)
    script_path.write_text(json.dumps(script, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
    report = {
        "episodeId": script["episodeId"],
        "status": "complete",
        "dryRun": False,
        "modelInferenceInvoked": True,
        "method": "A",
        "nfeStep": 16,
        "chunksPlanned": 1,
        "episodeScriptSha256": sha(script_path),
        "completedChunks": [chunk],
        "weights": {
            "silma": {
                "sha256": silma_episode.EXPECTED_MODEL_SHA256,
                "expectedSha256": silma_episode.EXPECTED_MODEL_SHA256,
                "verifiedBeforeInference": True,
            },
            "vocos": {
                "sha256": silma_episode.EXPECTED_VOCODER_SHA256,
                "expectedSha256": silma_episode.EXPECTED_VOCODER_SHA256,
                "verifiedBeforeInference": True,
            },
        },
        "references": references,
        "measurementSummary": {
            "totalInferenceWallSeconds": 1.0,
            "totalInferenceCpuSeconds": 1.0,
        },
    }
    (output / "manifest.json").write_text(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
    return output, script_path


def validate_reference_cases(root: Path, references_dir: Path) -> None:
    validator = ROOT / "scripts" / "validate_silma_episode.py"
    mismatches = (
        ("verification", "sha256-and-pcm-sha256", "Reference verification mode mismatch: "),
        ("fileDigestVerification", "pcm-sha256-only", "Reference file digest verification mode mismatch: "),
    )
    for persona in ("pistachio", "hazelnut"):
        output, script = build_validation_manifest(root, persona, references_dir)
        run_ascii([sys.executable, str(validator), str(output), str(script)], f"REFERENCE_{persona.upper()}_VALID")
        report_path = output / "manifest.json"
        valid = json.loads(report_path.read_text(encoding="ascii"))
        for field, invalid_value, expected_error in mismatches:
            changed = json.loads(json.dumps(valid))
            changed["references"][persona][field] = invalid_value
            report_path.write_text(
                json.dumps(changed, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
                encoding="ascii",
            )
            rejected = subprocess.run(
                [sys.executable, str(validator), str(output), str(script)],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                errors="backslashreplace", timeout=300,
            )
            text = rejected.stdout + rejected.stderr
            if rejected.returncode == 0 or (expected_error + persona) not in text:
                raise RuntimeError(f"REFERENCE_{persona.upper()}_{field.upper()}_MISMATCH_NOT_REJECTED")
            arabic = sum(1 for char in text if "\u0600" <= char <= "\u06ff")
            if arabic:
                raise RuntimeError(f"REFERENCE_{persona.upper()}_REJECTION_LOG_NOT_ASCII")
        report_path.write_text(
            json.dumps(valid, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )

def build_three_shards(root: Path, references_dir: Path) -> tuple[list[Path], Path]:
    source_sha = "a" * 64
    episode_id = "synthetic-finalize-qa"
    local_specs = [
        ("pistachio", "فستق", "بَيْتٌ", 440.0),
        ("hazelnut", "بندق", "بَذْرَةٌ", 523.25),
        ("pistachio", "فستق", "بِنْتٌ", 659.25),
    ]
    chunk_specs = []
    for shard_index in range(3):
        shard_specs = []
        for local_index, (persona, speaker_arabic, text_value, frequency) in enumerate(local_specs, start=1):
            global_index = shard_index * 3 + local_index
            shard_specs.append((f"chunk-{global_index:02d}", persona, speaker_arabic, text_value,
                                frequency + shard_index * 73.0))
        chunk_specs.append(shard_specs)
    full_chunks = [
        {"chunkId": item[0], "speakerId": item[1], "speakerArabic": item[2]}
        for group in chunk_specs for item in group
    ]
    full_path = root / "full-episode.json"
    full_path.write_text(json.dumps({
        "episodeId": episode_id, "source": {"inputSha256": source_sha}, "chunks": full_chunks,
    }, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
    shards: list[Path] = []
    weights = {
        "silma": {"sha256": silma_episode.EXPECTED_MODEL_SHA256},
        "vocos": {"sha256": silma_episode.EXPECTED_VOCODER_SHA256},
    }
    for shard_index, specs in enumerate(chunk_specs, start=1):
        shard = root / f"shard-{shard_index:02d}"
        (shard / "chunks").mkdir(parents=True)
        (shard / "mp3").mkdir(parents=True)
        references = silma_episode.snapshot_method_a_references(shard, references_dir)
        chunks = []
        for local_index, (chunk_id, persona, speaker_arabic, text_value, frequency) in enumerate(specs, start=1):
            local_stem = f"{local_index:02d}-{'pistachio' if local_index % 2 else 'hazelnut'}"
            wav_path = shard / "chunks" / f"{local_stem}.wav"
            mp3_path = shard / "mp3" / f"{local_stem}.mp3"
            write_tone(wav_path, frequency=frequency)
            write_mp3(wav_path, mp3_path)
            chunks.append({
                "chunkId": chunk_id, "speakerId": persona, "speakerArabic": speaker_arabic, "text": text_value,
                "settings": {"method": "A", "voice": "ar+f3" if persona == "pistachio" else "ar+m3",
                             "referenceSpeed": 160 if persona == "pistachio" else 140,
                             "referencePitch": 68 if persona == "pistachio" else 43,
                             "synthesisSpeed": 1.0, "nfeStep": 16, "seed": 50000 + int(chunk_id[-2:])},
                "timing": {"cpuSeconds": 1.0, "wallSeconds": 1.0, "audioDurationSeconds": 4.0,
                           "rtf": 0.25, "cpuRtf": 0.25, "encodeWallSeconds": 0.01},
                "wav": {"path": f"chunks/{wav_path.name}", "sha256": sha(wav_path), "sizeBytes": wav_path.stat().st_size},
                "mp3": {"path": f"mp3/{mp3_path.name}", "sha256": sha(mp3_path), "sizeBytes": mp3_path.stat().st_size},
            })
        manifest = {
            "episodeId": episode_id, "status": "complete", "dryRun": False,
            "modelInferenceInvoked": True, "sourceProvenance": {"inputSha256": source_sha},
            "selectedChunkIds": [item["chunkId"] for item in chunks], "completedChunks": chunks,
            "autoSeedTrials": {}, "jobElapsedSeconds": 6.0, "weights": weights, "references": references,
        }
        (shard / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii"
        )
        shards.append(shard)
    return shards, full_path

def main() -> int:
    with tempfile.TemporaryDirectory(prefix="arnob-part4-integration-") as temporary:
        root = Path(temporary)
        refs_dir = root / "refs"
        run_ascii(["bash", str(ROOT / "scripts" / "prepare_silma_method_a.sh"), str(refs_dir)], "REFERENCE_PREPARE")
        validate_reference_cases(root, refs_dir)
        print("PART4_REFERENCE_VALIDATOR_PASS personas=2 mismatch_rejections=2")

        shards, full = build_three_shards(root, refs_dir)
        merged_dir = root / "merged"
        merged = merge_silma_shards.merge_shards(
            shards, full, merged_dir, "synthetic",
            expected_chunk_count=9, expected_chunks_per_shard=3,
            model_inference_invoked=False,
        )
        if len(merged.get("completedChunks", [])) != 9:
            raise RuntimeError("SYNTHETIC_MERGE_CHUNK_COUNT_REJECT")
        print("PART4_SYNTHETIC_MERGE_PASS chunks=9 shards=3 chunks_per_shard=3 inference=false")

        render_dir = root / "render"
        renderer = ROOT / "scripts" / "render_character_episode.py"
        run_ascii([
            sys.executable, str(renderer), "--input-dir", str(merged_dir),
            "--output-dir", str(render_dir), "--integration-smoke",
        ], "SYNTHETIC_RENDER")
        report = json.loads((render_dir / "render-report.json").read_text(encoding="utf-8"))
        expected_frames = math.ceil(float(report.get("audioDurationSeconds", 0)) * 24)
        if (
            report.get("integrationSmoke") is not True
            or report.get("sceneCount") != 9
            or report.get("framesWritten") != expected_frames
            or report.get("framesWritten", 0) <= 216
            or report.get("picture", {}).get("durationSeconds", 0) < 9.0
            or merged.get("modelInferenceInvoked") is not False
        ):
            raise RuntimeError("SYNTHETIC_RENDER_DURATION_REJECT")
        baselines = caption_baselines(3)
        safe_area = {"left": 150, "right": 1130, "top": 560, "bottom": 672, "baselines": baselines}
        if (
            not baselines or safe_area["left"] >= 640 or safe_area["right"] <= 640
            or safe_area["top"] < 0 or safe_area["bottom"] > 720
            or not all(safe_area["top"] <= value <= safe_area["bottom"] for value in baselines)
            or not (safe_area["left"] <= 640 - 490 and 640 + 490 <= safe_area["right"])
        ):
            raise RuntimeError("CAPTION_SAFE_AREA_REJECT")
        if not (safe_area["left"] >= 100 and safe_area["right"] <= 1180 and
                all(safe_area["top"] <= value <= safe_area["bottom"] for value in baselines)):
            raise RuntimeError("CAPTION_SAFE_AREA_REJECT")

        qa_dir = root / "qa"
        run_ascii([
            "node", str(ROOT / "scripts" / "studio" / "episode_media_qa.mjs"),
            str(render_dir), str(merged_dir), str(qa_dir), str(merged_dir / "manifest.json"),
        ], "SYNTHETIC_AUDIO_VIDEO_QA")
        av_report = json.loads((qa_dir / "audio-video-qa.json").read_text(encoding="utf-8"))
        if av_report.get("passed") is not True:
            raise RuntimeError("SYNTHETIC_AUDIO_VIDEO_QA_REJECT")
        frame_report_path = qa_dir / "frame-visual-qa.json"
        run_ascii([
            sys.executable, str(ROOT / "scripts" / "studio" / "frame_visual_qa.py"),
            "--frames", str(render_dir / "frames"), "--report", str(frame_report_path),
        ], "SYNTHETIC_FRAME_QA")
        frame_report = json.loads(frame_report_path.read_text(encoding="ascii"))
        if (frame_report.get("status") != "pass" or frame_report.get("maxFlashEventsPerSecond", 99) > 3
                or frame_report.get("contrastRatio", 0) < 4.5):
            raise RuntimeError("SYNTHETIC_FRAME_QA_REJECT")
        print(
            f"PART4_SYNTHETIC_FINALIZE_QA_PASS chunks=9 shards=3 frames={frame_report['frameCount']} "
            f"flash={frame_report['maxFlashEventsPerSecond']} contrast={frame_report['contrastRatio']:.3f} "
            f"safe_area=PASS inference=false"
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, RuntimeError) as exc:
        detail = str(exc).encode("ascii", "backslashreplace").decode("ascii")[:320]
        print(
            "PART4_INTEGRATION_SMOKE_FAIL code=I900 "
            f"error_type={type(exc).__name__} detail={detail}"
        )
        raise SystemExit(2)
