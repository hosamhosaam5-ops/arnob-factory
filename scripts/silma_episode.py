#!/usr/bin/env python3
"""Single-job, CPU-only SILMA episode generator with per-chunk checkpoints."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import traceback
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SEED_CACHE_MODULE_DIR = Path(__file__).resolve().parent / "studio"
if str(SEED_CACHE_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(SEED_CACHE_MODULE_DIR))
from seed_cache import (
    cache_key as make_seed_cache_key,
    cached_success_or_call,
    load_rejection,
    store_rejection,
    store_success,
)

MODEL_REPO = "silma-ai/silma-tts"
VOCODER_REPO = "charactr/vocos-mel-24khz"
EXPECTED_MODEL_SHA256 = "f43256d0b78b8803c638aed0875da5a4b372b4a784690a0156e5baff14f7336c"
EXPECTED_VOCODER_SHA256 = "97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a"
EXPECTED_SILMA_TTS = "1.0.5"
EXPECTED_TORCH = "2.11.0"
NFE_STEP = 16
ARABIC_REFERENCE_TEXT = "مَرْحَبًا، هَذَا صَوْتٌ تَجْرِيبِيٌّ لِشَخْصِيَّةٍ كَرْتُونِيَّةٍ."

PERSONAS = {
    "pistachio": {
        "labelArabic": "فستق", "voice": "ar+f3", "speed": 160, "pitch": 68,
        "reference": "pistachio-reference.wav",
    },
    "hazelnut": {
        "labelArabic": "بندق", "voice": "ar+m3", "speed": 140, "pitch": 43,
        "reference": "hazelnut-reference.wav",
    },
}

CHUNKS: list[dict[str, Any]] = []
EPISODE_ID = "letter-alif"
SCRIPT_MANIFEST_SHA256 = ""
SCRIPT_SOURCE_RECORD: dict[str, Any] = {}
DEFAULT_MAX_SEEDS = 8
AUTO_SEED_ATTEMPTS = DEFAULT_MAX_SEEDS
AUTO_SEED_MAX_CHUNKS_PER_RUN = 16
DEFAULT_TIME_BUDGET_SECONDS = 2090
MAX_TIME_BUDGET_SECONDS = 2090
AUTO_SEED_MAX_INTERNAL_SILENCE_SECONDS = 0.45
AUTO_SEED_MAX_PEAK_AMPLITUDE = 0.95
AUTO_SEED_DURATION_TOLERANCE_SECONDS = 0.30


def select_chunks(
    chunks: list[dict[str, Any]],
    chunk_ids: str | list[str] | None,
) -> list[dict[str, Any]]:
    if chunk_ids is None:
        return list(chunks)
    requested = [chunk_ids] if isinstance(chunk_ids, str) else list(chunk_ids)
    if not requested or len(set(requested)) != len(requested):
        raise ValueError("selection_invalid")
    available = {item.get("chunkId") for item in chunks}
    if any(item not in available for item in requested):
        raise ValueError("selection_unknown_chunk")
    chosen = set(requested)
    return [item for item in chunks if item.get("chunkId") in chosen]


def validate_episode_manifest(
    document: Any,
    expected_episode_id: str = "letter-alif",
) -> list[str]:
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["G001"]
    if document.get("schemaVersion") != 1 or document.get("status") != "approved-script":
        errors.append("G002")
    episode_id = document.get("episodeId")
    if (
        not isinstance(episode_id, str)
        or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", episode_id)
        or episode_id != expected_episode_id
    ):
        errors.append("G003")
    chunks = document.get("chunks")
    if not isinstance(chunks, list) or not 1 <= len(chunks) <= 48:
        errors.append("G004")
        return sorted(set(errors))
    ids: set[str] = set()
    for item in chunks:
        if not isinstance(item, dict) or item.get("speakerId") not in PERSONAS:
            errors.append("G005")
            continue
        chunk_id = item.get("chunkId")
        if (
            not isinstance(chunk_id, str)
            or not re.fullmatch(r"chunk-[0-9]{2}", chunk_id)
            or chunk_id in ids
        ):
            errors.append("G006")
        else:
            ids.add(chunk_id)
        if not isinstance(item.get("text"), str) or not item["text"].strip():
            errors.append("G007")
    return sorted(set(errors))


def resolve_seed(index: int, override: int | None) -> int:
    if index < 1:
        raise ValueError("Chunk index must be positive")
    if override is not None:
        if not 0 <= override <= 2**31 - 1:
            raise ValueError("Seed must be between 0 and 2147483647")
        return override
    return 4242 + index


def authorize_run_event(
    event: str,
    attempt: str,
    selected_chunk_id: str | list[str] | None,
    seed_override: int | None,
    auto_seed: bool = False,
    max_seeds: int = DEFAULT_MAX_SEEDS,
) -> dict[str, Any]:
    if attempt != "1":
        raise RuntimeError("Run guard rejected attempt: expected 1")
    selected_ids = (
        [] if selected_chunk_id is None
        else [selected_chunk_id] if isinstance(selected_chunk_id, str)
        else list(selected_chunk_id)
    )
    if event == "workflow_dispatch":
        return {
            "mode": "full-episode" if not selected_ids else "selected-chunks",
            "automaticRetry": False,
        }
    if event != "push" or not selected_ids:
        raise RuntimeError("Run guard rejected event")
    request_name = os.environ.get("ARNOB_RUN_REQUEST_PATH", "")
    request_path = Path(request_name)
    if not request_name or not request_path.is_file():
        raise RuntimeError("Run guard rejected push event: missing run request file")
    request = json.loads(request_path.read_text(encoding="utf-8"))
    if request.get("schemaVersion") != 1 or request.get("episodeId") != EPISODE_ID:
        raise RuntimeError("Run guard rejected push event: request identity mismatch")
    request_ids = request.get("chunkIds")
    if request_ids is None:
        request_ids = [request.get("chunkId")]
    if request_ids != selected_ids:
        raise RuntimeError("Run guard rejected push event: chunk selection mismatch")
    purpose = request.get("purpose")
    if len(selected_ids) == 1 and purpose in {"seed-trials", "one-shot-replacement"}:
        seeds = request.get("seeds")
        if not isinstance(seeds, list):
            seeds = [request.get("seed")]
        if seed_override not in seeds:
            raise RuntimeError("Run guard rejected push event: seed is not authorized")
        mode = purpose
    elif purpose == "shard-trial" and len(selected_ids) >= 2:
        if (
            not auto_seed
            or request.get("autoSeed") is not True
            or request.get("maxSeeds") != max_seeds
            or seed_override is not None
        ):
            raise RuntimeError("Run guard rejected push event: auto-seed shard policy mismatch")
        mode = purpose
    else:
        raise RuntimeError("Run guard rejected push event: unsupported request purpose")
    return {
        "mode": mode,
        "chunkIds": selected_ids,
        "seed": seed_override,
        "requestPath": request_name,
        "automaticRetry": False,
    }


def auto_seed_candidates(index: int, max_seeds: int = DEFAULT_MAX_SEEDS) -> list[int]:
    if not 1 <= max_seeds <= 32:
        raise ValueError("max_seeds must be between 1 and 32")
    base = resolve_seed(index, None)
    return list(range(base, base + max_seeds))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def pcm_sha256(path: Path) -> tuple[str, int, int, int, int]:
    with wave.open(str(path), "rb") as audio:
        channels = audio.getnchannels()
        rate = audio.getframerate()
        width = audio.getsampwidth()
        samples = audio.getnframes()
        pcm = audio.readframes(samples)
    return hashlib.sha256(pcm).hexdigest(), channels, rate, width, samples


def validate_reference_manifest(
    references_dir: Path,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    path = Path(references_dir) / "reference-manifest.json"
    if not path.is_file():
        raise RuntimeError("REFERENCE_MANIFEST_MISSING")
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("method") != "A" or document.get("referenceText") != ARABIC_REFERENCE_TEXT:
        raise RuntimeError("REFERENCE_MANIFEST_CONTRACT_MISMATCH")
    details: dict[str, dict[str, Any]] = {}
    for persona, settings in PERSONAS.items():
        item = document.get("files", {}).get(persona, {})
        wav_path = Path(references_dir) / settings["reference"]
        if not wav_path.is_file():
            raise RuntimeError("REFERENCE_FILE_MISSING")
        pcm_hash, channels, rate, width, samples = pcm_sha256(wav_path)
        file_hash = sha256_file(wav_path)
        if (channels, rate, width) != (1, 24000, 2):
            raise RuntimeError("REFERENCE_PCM_FORMAT_MISMATCH")
        if pcm_hash != item.get("pcmSha256") or samples != item.get("samples"):
            raise RuntimeError("REFERENCE_PCM_IDENTITY_MISMATCH")
        if file_hash != item.get("fileSha256", item.get("sha256")):
            raise RuntimeError("REFERENCE_FILE_IDENTITY_MISMATCH")
        voice = document.get("personas", {}).get(persona, {})
        if (
            voice.get("voice") != settings["voice"]
            or voice.get("speed") != settings["speed"]
            or voice.get("pitch") != settings["pitch"]
            or voice.get("file") != settings["reference"]
        ):
            raise RuntimeError("REFERENCE_VOICE_SETTINGS_MISMATCH")
        duration = round(samples / rate, 6)
        if abs(float(item.get("durationSeconds", duration)) - duration) > 0.000001:
            raise RuntimeError("REFERENCE_DURATION_MISMATCH")
        details[persona] = {
            "path": settings["reference"],
            "sha256": file_hash,
            "pcmSha256": pcm_hash,
            "verification": "sha256-and-pcm-sha256",
            "sizeBytes": wav_path.stat().st_size,
            "sampleRate": rate,
            "channels": channels,
            "sampleWidthBytes": width,
            "samples": samples,
            "durationSeconds": duration,
        }
    return document, details


def write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".pending")
    temporary.write_text(json.dumps(data, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
    os.replace(temporary, path)


def save_progress(root: Path, manifest: dict[str, Any]) -> None:
    write_json_atomic(root / "manifest.json", manifest)


def prepare_output_dir(root: Path) -> None:
    allowed_existing = {"logs", "references", "chunks"}
    if root.exists():
        unexpected = [item.name for item in root.iterdir() if item.name not in allowed_existing]
        if unexpected:
            raise RuntimeError("Output directory contains unexpected pre-existing files")
    root.mkdir(parents=True, exist_ok=True)
    (root / "chunks").mkdir(parents=True, exist_ok=True)


def restore_completed_chunks(
    resume_dir: Path | None,
    root: Path,
    active_chunks: list[dict[str, Any]],
    model_sha: str,
    vocoder_sha: str,
    reference_details: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    if resume_dir is None:
        return []
    checkpoint_file = Path(resume_dir) / "manifest.json"
    if not checkpoint_file.is_file():
        raise RuntimeError("RESUME_MANIFEST_MISSING")
    checkpoint = json.loads(checkpoint_file.read_text(encoding="utf-8"))
    if (
        checkpoint.get("episodeId") != EPISODE_ID
        or checkpoint.get("episodeScriptSha256") != SCRIPT_MANIFEST_SHA256
        or checkpoint.get("autoSeed") is not True
        or checkpoint.get("status") not in {"complete", "paused-time-budget", "failed"}
    ):
        raise RuntimeError("RESUME_MANIFEST_IDENTITY_MISMATCH")
    requested = [item["chunkId"] for item in active_chunks]
    previous = checkpoint.get("selectedChunkIds") or (
        [checkpoint["selectedChunkId"]] if checkpoint.get("selectedChunkId") else []
    )
    if previous != requested:
        raise RuntimeError("RESUME_SELECTION_MISMATCH")
    weights = checkpoint.get("weights", {})
    if (
        weights.get("silma", {}).get("sha256") != model_sha
        or weights.get("vocos", {}).get("sha256") != vocoder_sha
        or weights.get("silma", {}).get("verifiedBeforeInference") is not True
        or weights.get("vocos", {}).get("verifiedBeforeInference") is not True
    ):
        raise RuntimeError("RESUME_MODEL_FINGERPRINT_MISMATCH")
    old_chunks = {
        item.get("chunkId"): item for item in checkpoint.get("completedChunks", [])
        if isinstance(item, dict) and item.get("chunkId")
    }
    restored: list[dict[str, Any]] = []
    source_root = checkpoint_file.parent
    for index, chunk in enumerate(CHUNKS, start=1):
        if chunk not in active_chunks:
            continue
        old = old_chunks.get(chunk["chunkId"])
        if old is None:
            continue
        speaker = chunk["speakerId"]
        if old.get("speakerId") != speaker or old.get("text") != chunk["text"]:
            raise RuntimeError("RESUME_CHUNK_CONTENT_MISMATCH")
        if checkpoint.get("references", {}).get(speaker, {}).get("pcmSha256") != reference_details[speaker]["pcmSha256"]:
            raise RuntimeError("RESUME_REFERENCE_PCM_MISMATCH")
        media: dict[str, dict[str, Any]] = {}
        for kind in ("wav", "mp3"):
            item = old.get(kind, {})
            relative = Path(str(item.get("path", "")))
            if relative.is_absolute() or ".." in relative.parts or not relative.parts:
                raise RuntimeError("RESUME_MEDIA_PATH_REJECTED")
            source = source_root / relative
            expected_hash = item.get("sha256")
            if not source.is_file() or not isinstance(expected_hash, str) or sha256_file(source) != expected_hash:
                raise RuntimeError("RESUME_MEDIA_SHA256_MISMATCH")
            suffix = ".wav" if kind == "wav" else ".mp3"
            target_relative = Path("chunks") / f"{index:02d}-{speaker}{suffix}"
            target = root / target_relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            if sha256_file(target) != expected_hash:
                raise RuntimeError("RESUME_COPY_SHA256_MISMATCH")
            media[kind] = {**item, "path": target_relative.as_posix()}
        restored.append({**old, "wav": media["wav"], "mp3": media["mp3"], "resumedCheckpoint": True})
        print("RESUME_COMPLETED " + json.dumps({
            "chunkId": chunk["chunkId"],
            "wavSha256": media["wav"]["sha256"][:12],
            "mp3Sha256": media["mp3"]["sha256"][:12],
        }, ensure_ascii=True, sort_keys=True), flush=True)
    return restored


def restore_rejected_seed_checkpoints(
    resume_dir: Path | None,
    root: Path,
    chunk: dict[str, Any],
    candidate_seeds: list[int],
    reference_details: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], str | None]:
    if resume_dir is None or not Path(resume_dir).is_dir():
        return [], None
    matches: list[tuple[Path, dict[str, Any]]] = []
    for manifest_path in Path(resume_dir).rglob("manifest.json"):
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if (
            payload.get("episodeId") == EPISODE_ID
            and payload.get("episodeScriptSha256") == SCRIPT_MANIFEST_SHA256
            and (
                payload.get("selectedChunkId") == chunk["chunkId"]
                or chunk["chunkId"] in payload.get("selectedChunkIds", [])
            )
            and payload.get("autoSeed") is True
            and isinstance(payload.get("autoSeedTrials", {}).get(chunk["chunkId"]), list)
        ):
            matches.append((manifest_path, payload))
    if not matches:
        return [], None
    if len(matches) != 1:
        raise RuntimeError("RESUME_REJECTED_MULTIPLE_CHECKPOINTS")
    checkpoint_path, checkpoint = matches[0]
    weights = checkpoint.get("weights", {})
    if (
        weights.get("silma", {}).get("sha256") != EXPECTED_MODEL_SHA256
        or weights.get("vocos", {}).get("sha256") != EXPECTED_VOCODER_SHA256
        or weights.get("silma", {}).get("verifiedBeforeInference") is not True
        or weights.get("vocos", {}).get("verifiedBeforeInference") is not True
    ):
        raise RuntimeError("RESUME_REJECTED_MODEL_IDENTITY")
    speaker = chunk["speakerId"]
    if checkpoint.get("references", {}).get(speaker, {}).get("pcmSha256") != reference_details[speaker]["pcmSha256"]:
        raise RuntimeError("RESUME_REJECTED_REFERENCE_IDENTITY")
    trials = checkpoint["autoSeedTrials"][chunk["chunkId"]]
    if len(trials) > len(candidate_seeds) or [row.get("seed") for row in trials] != candidate_seeds[:len(trials)]:
        raise RuntimeError("RESUME_REJECTED_SEED_SEQUENCE")
    if any(row.get("pass") is True for row in trials):
        raise RuntimeError("RESUME_REJECTED_PASSING_CANDIDATE")
    return [dict(row) for row in trials], sha256_file(checkpoint_path)


def run_real(
    root: Path,
    references_dir: Path,
    started: float,
    selected_chunk_id: str | None = None,
    seed_override: int | None = None,
    auto_seed: bool = False,
    max_seeds: int = DEFAULT_MAX_SEEDS,
    time_budget_seconds: int = DEFAULT_TIME_BUDGET_SECONDS,
    resume_dir: Path | None = None,
    selected_chunk_ids: list[str] | None = None,
) -> int:
    selection = selected_chunk_ids if selected_chunk_ids is not None else selected_chunk_id
    active_chunks = select_chunks(CHUNKS, selection)
    if len(active_chunks) > AUTO_SEED_MAX_CHUNKS_PER_RUN:
        raise RuntimeError("SELECTED_CHUNK_LIMIT_EXCEEDED")
    manifest: dict[str, Any] = {
        "schemaVersion": 1,
        "episodeId": EPISODE_ID,
        "status": "running",
        "dryRun": False,
        "method": "A",
        "nfeStep": NFE_STEP,
        "modelInferenceInvoked": False,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "runPolicy": {
            "event": os.environ.get("GITHUB_EVENT_NAME", ""),
            "branch": os.environ.get("GITHUB_REF", ""),
            "attempt": int(os.environ.get("GITHUB_RUN_ATTEMPT", "0")),
            "runId": os.environ.get("GITHUB_RUN_ID", ""),
            "automaticRetry": False,
            "timeoutMinutes": 35,
        },
        "scriptedWords": sum(len(item["text"].split()) for item in active_chunks),
        "episodeScriptSha256": SCRIPT_MANIFEST_SHA256,
        "targetWords": sum(len(item["text"].split()) for item in active_chunks),
        "chunksPlanned": len(active_chunks),
        "totalChunksInScript": len(CHUNKS),
        "selectedChunkId": selected_chunk_id,
        "selectedChunkIds": list(selected_chunk_ids or ([] if selected_chunk_id is None else [selected_chunk_id])),
        "sourceProvenance": SCRIPT_SOURCE_RECORD,
        "seedOverride": seed_override,
        "autoSeed": auto_seed,
        "maxSeeds": max_seeds,
        "timeBudgetSeconds": time_budget_seconds,
        "autoSeedPolicy": {
            "attemptsPerChunk": max_seeds,
            "maxSeeds": max_seeds,
            "maximumChunksPerRun": AUTO_SEED_MAX_CHUNKS_PER_RUN,
            "maximumEstimatedInferenceCalls": max_seeds * AUTO_SEED_MAX_CHUNKS_PER_RUN,
            "maximumSilenceSecondsExclusive": AUTO_SEED_MAX_INTERNAL_SILENCE_SECONDS,
            "maximumPeakAmplitudeExclusive": AUTO_SEED_MAX_PEAK_AMPLITUDE,
            "durationToleranceSeconds": AUTO_SEED_DURATION_TOLERANCE_SECONDS,
            "timeBudgetSeconds": time_budget_seconds,
        },
        "completedChunks": [],
        "weights": {},
    }
    save_progress(root, manifest)
    try:
        guard_seed = seed_override
        if auto_seed and selected_chunk_id is not None and selected_chunk_ids is None:
            selected_index = next(i for i, item in enumerate(CHUNKS, start=1) if item["chunkId"] == selected_chunk_id)
            guard_seed = resolve_seed(selected_index, None)
        selected_for_guard = selected_chunk_ids if selected_chunk_ids is not None else selected_chunk_id
        manifest["runPolicy"]["request"] = authorize_run_event(
            os.environ.get("GITHUB_EVENT_NAME", ""),
            os.environ.get("GITHUB_RUN_ATTEMPT", ""),
            selected_for_guard,
            guard_seed,
            auto_seed,
            max_seeds,
        )

        import numpy as np
        import soundfile as sf
        import torch
        import torchaudio

        if torch.cuda.is_available() or torch.version.cuda is not None:
            raise RuntimeError("CPU-only guard rejected CUDA-enabled runtime")
        versions = {
            "python": platform.python_version(),
            "silma-tts": importlib.metadata.version("silma-tts"),
            "torch": torch.__version__,
            "torchaudio": torchaudio.__version__,
            "numpy": np.__version__,
        }
        if versions["silma-tts"] != EXPECTED_SILMA_TTS:
            raise RuntimeError("SILMA_TTS_VERSION_MISMATCH")
        if versions["torch"].split("+", 1)[0] != EXPECTED_TORCH or versions["torchaudio"].split("+", 1)[0] != EXPECTED_TORCH:
            raise RuntimeError("TORCH_VERSION_MISMATCH")
        torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
        try:
            torch.set_num_interop_threads(1)
        except RuntimeError:
            pass
        torchaudio.load = load_audio_via_soundfile

        _, reference_details = validate_reference_manifest(references_dir)
        manifest["references"] = reference_details
        manifest["runtime"] = versions
        save_progress(root, manifest)

        runner_temp = Path(os.environ.get("RUNNER_TEMP", "/tmp"))
        cache_root = runner_temp / "silma-letter-card-hf-cache"
        hub_cache = cache_root / "hub"
        hub_cache.mkdir(parents=True, exist_ok=True)
        os.environ["HF_HOME"] = str(cache_root)
        os.environ["HUGGINGFACE_HUB_CACHE"] = str(hub_cache)
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

        from cached_path import cached_path

        download_started = time.perf_counter()
        model_path = Path(cached_path(f"hf://{MODEL_REPO}/model.pt", cache_dir=str(hub_cache))).resolve(strict=True)
        vocoder_path = Path(cached_path(f"hf://{VOCODER_REPO}/pytorch_model.bin", cache_dir=str(hub_cache))).resolve(strict=True)
        download_wall = time.perf_counter() - download_started
        model_sha = sha256_file(model_path)
        vocoder_sha = sha256_file(vocoder_path)
        weights = {
            "silma": {
                "repository": MODEL_REPO, "file": model_path.name,
                "sizeBytes": model_path.stat().st_size, "sha256": model_sha,
                "expectedSha256": EXPECTED_MODEL_SHA256,
                "verifiedBeforeInference": model_sha == EXPECTED_MODEL_SHA256,
            },
            "vocos": {
                "repository": VOCODER_REPO, "file": vocoder_path.name,
                "sizeBytes": vocoder_path.stat().st_size, "sha256": vocoder_sha,
                "expectedSha256": EXPECTED_VOCODER_SHA256,
                "verifiedBeforeInference": vocoder_sha == EXPECTED_VOCODER_SHA256,
            },
        }
        manifest["weights"] = weights
        manifest["downloadWallSeconds"] = round(download_wall, 6)
        write_json_atomic(root / "weight-preflight.json", {
            "status": "PASS" if all(item["verifiedBeforeInference"] for item in weights.values()) else "FAIL",
            "weights": weights, "downloadWallSeconds": round(download_wall, 6),
        })
        save_progress(root, manifest)
        if not all(item["verifiedBeforeInference"] for item in weights.values()):
            raise RuntimeError("SILMA_VOCOS_FINGERPRINT_MISMATCH")

        restored_completed = restore_completed_chunks(
            resume_dir, root, active_chunks, model_sha, vocoder_sha, reference_details
        )
        manifest["completedChunks"].extend(restored_completed)
        resumed_ids = {item["chunkId"] for item in restored_completed}
        if restored_completed:
            save_progress(root, manifest)

        seed_cache_dir = Path(os.environ.get(
            "ARNOB_SEED_CACHE_DIR",
            str(Path.home() / ".cache" / "arnob-studio" / "silma-seed-cache"),
        ))
        seed_cache_dir.mkdir(parents=True, exist_ok=True)

        from silma_tts.api import SilmaTTS

        init_cpu_started = time.process_time()
        init_wall_started = time.perf_counter()
        tts = SilmaTTS(
            device="cpu", hf_cache_dir=str(hub_cache),
            enable_normalizer=False, force_tashkeel=False,
        )
        manifest["modelInitialization"] = {
            "cpuSeconds": round(time.process_time() - init_cpu_started, 6),
            "wallSeconds": round(time.perf_counter() - init_wall_started, 6),
        }
        manifest["runtime"]["device"] = "cpu"
        manifest["runtime"]["cudaAvailable"] = False
        save_progress(root, manifest)

        for index, chunk in enumerate(CHUNKS, start=1):
            if selected_chunk_id is not None and chunk["chunkId"] != selected_chunk_id:
                continue
            if selected_chunk_ids is not None and chunk["chunkId"] not in selected_chunk_ids:
                continue
            if chunk["chunkId"] in resumed_ids:
                continue
            speaker = chunk["speakerId"]
            voice = PERSONAS[speaker]
            reference_path = references_dir / voice["reference"]
            stem = f"{index:02d}-{speaker}"
            final_wav, final_mp3 = root / "chunks" / f"{stem}.wav", root / "chunks" / f"{stem}.mp3"
            final_wav.parent.mkdir(parents=True, exist_ok=True)

            trial_records: list[dict[str, Any]] = []
            successful_durations: list[float] = []
            if auto_seed:
                candidate_seeds = auto_seed_candidates(index, max_seeds)
                restored, resume_sha = restore_rejected_seed_checkpoints(
                    resume_dir, root, chunk, candidate_seeds, reference_details
                )
                trial_records.extend(restored)
                if restored:
                    manifest.setdefault("autoSeedTrials", {})[chunk["chunkId"]] = trial_records
                    manifest["resumeSourceManifestSha256"] = resume_sha
                    save_progress(root, manifest)
            else:
                candidate_seeds = [resolve_seed(index, seed_override)]
                restored = []
            resumed_by_seed = {item["seed"]: item for item in restored}
            chosen: dict[str, Any] | None = None
            chunk_cache_hit = False

            for attempt_number, inference_seed in enumerate(candidate_seeds, start=1):
                if time.perf_counter() - started >= time_budget_seconds:
                    manifest["status"] = "paused-time-budget"
                    manifest["pausedAt"] = datetime.now(timezone.utc).isoformat()
                    manifest.setdefault("autoSeedTrials", {})[chunk["chunkId"]] = trial_records
                    save_progress(root, manifest)
                    print("AUTO_SEED_PAUSED " + json.dumps({
                        "chunkId": chunk["chunkId"],
                        "completedSeeds": [item["seed"] for item in trial_records],
                        "nextSeed": inference_seed,
                        "timeBudgetSeconds": time_budget_seconds,
                        "jobElapsedSeconds": round(time.perf_counter() - started, 3),
                    }, ensure_ascii=True), flush=True)
                    return 0
                if inference_seed in resumed_by_seed:
                    continue
                trial_dir = root / "auto-seed-trials" / chunk["chunkId"]
                trial_dir.mkdir(parents=True, exist_ok=True)
                candidate_wav = trial_dir / f"seed-{inference_seed}.wav"
                candidate_mp3 = trial_dir / f"seed-{inference_seed}.mp3"
                pending_wav = trial_dir / f"seed-{inference_seed}.pending.wav"
                if pending_wav.exists():
                    pending_wav.unlink()
                seed_key = make_seed_cache_key(
                    chunk["text"], reference_details[speaker]["pcmSha256"],
                    inference_seed, model_sha, vocoder_sha,
                )
                if auto_seed:
                    rejected_cache = load_rejection(seed_cache_dir, seed_key)
                    if rejected_cache is not None:
                        chunk_cache_hit = True
                        trial = {
                            "attempt": attempt_number, "seed": inference_seed,
                            "durationSeconds": rejected_cache.get("durationSeconds"),
                            "longestInternalSilenceSeconds": rejected_cache.get("longestInternalSilenceSeconds"),
                            "peakAmplitude": rejected_cache.get("peakAmplitude"),
                            "rmsAmplitude": rejected_cache.get("rmsAmplitude"),
                            "passesDuration": rejected_cache.get("passesDuration"),
                            "passesInternalSilence": rejected_cache.get("passesInternalSilence"),
                            "passesPeakAmplitude": rejected_cache.get("passesPeakAmplitude"),
                            "passesRms": rejected_cache.get("passesRms"),
                            "pass": False, "cacheHit": True,
                            "cacheStatus": "rejected", "cacheKeyPrefix": seed_key[:12],
                        }
                        trial_records.append(trial)
                        manifest.setdefault("autoSeedTrials", {})[chunk["chunkId"]] = trial_records
                        manifest.setdefault("seedCache", {}).setdefault(chunk["chunkId"], []).append({
                            "seed": inference_seed, "keyPrefix": seed_key[:12], "status": "rejected_hit",
                        })
                        save_progress(root, manifest)
                        print("SEED_CACHE_REJECT_HIT " + json.dumps({
                            "segment": chunk["chunkId"], "seed": inference_seed,
                            "key": seed_key[:12], "silence": rejected_cache.get("longestInternalSilenceSeconds"),
                            "peak": rejected_cache.get("peakAmplitude"),
                        }, ensure_ascii=True, sort_keys=True), flush=True)
                        continue

                def generate_candidate():
                    cpu_start, wall_start = time.process_time(), time.perf_counter()
                    manifest["modelInferenceInvoked"] = True
                    save_progress(root, manifest)
                    tts.infer(
                        ref_file=str(reference_path),
                        ref_text=ARABIC_REFERENCE_TEXT,
                        gen_text=chunk["text"],
                        file_wave=str(pending_wav),
                        seed=inference_seed,
                        speed=1.0,
                        nfe_step=NFE_STEP,
                        normalize_numbers=False,
                        force_tashkeel=False,
                    )
                    cpu_seconds, wall_seconds = time.process_time() - cpu_start, time.perf_counter() - wall_start
                    wav_meta = validate_wav(pending_wav, sf)
                    os.replace(pending_wav, candidate_wav)
                    wav_meta["path"] = str(candidate_wav.relative_to(root))
                    mp3_meta, encode_wall = make_mp3(candidate_wav, candidate_mp3, root)
                    mp3_meta["path"] = str(candidate_mp3.relative_to(root))
                    candidate_manifest = trial_dir / f"seed-{inference_seed}.manifest.json"
                    write_json_atomic(candidate_manifest, {
                        "status": "complete", "dryRun": False, "modelInferenceInvoked": True,
                        "completedChunks": [{
                            "chunkId": chunk["chunkId"], "speakerId": speaker,
                            "text": chunk["text"], "settings": {"seed": inference_seed},
                            "wav": wav_meta, "mp3": mp3_meta,
                        }],
                    })
                    command = [
                        sys.executable, str(Path(__file__).with_name("evaluate_silma_seed.py")),
                        "--mp3", str(candidate_mp3), "--wav", str(candidate_wav),
                        "--manifest", str(candidate_manifest), "--chunk-id", chunk["chunkId"],
                        "--maximum-internal-silence", str(AUTO_SEED_MAX_INTERNAL_SILENCE_SECONDS),
                        "--duration-tolerance", str(AUTO_SEED_DURATION_TOLERANCE_SECONDS),
                        "--source-text", chunk["text"],
                    ]
                    for duration in successful_durations:
                        command.extend(["--successful-duration", str(duration)])
                    result = subprocess.run(command, capture_output=True, text=True, check=False)
                    if result.returncode not in (0, 1):
                        raise RuntimeError("SEED_EVALUATOR_EXECUTION_FAILED")
                    evaluation = json.loads(result.stdout)
                    return {
                        "cpuSeconds": cpu_seconds, "wallSeconds": wall_seconds,
                        "encodeWallSeconds": encode_wall, "wav": wav_meta, "mp3": mp3_meta,
                        "evaluation": evaluation, "candidateWav": candidate_wav,
                        "candidateMp3": candidate_mp3,
                    }

                cache_hit, candidate = cached_success_or_call(seed_cache_dir, seed_key, generate_candidate)
                chunk_cache_hit = chunk_cache_hit or cache_hit
                if cache_hit:
                    candidate_wav_cached, candidate_mp3_cached = candidate["wavPath"], candidate["mp3Path"]
                    shutil.copy2(candidate_wav_cached, candidate_wav)
                    shutil.copy2(candidate_mp3_cached, candidate_mp3)
                    wav_meta = validate_wav(candidate_wav, sf)
                    wav_meta["path"] = str(candidate_wav.relative_to(root))
                    mp3_meta = probe_audio(candidate_mp3)
                    mp3_meta["sha256"] = sha256_file(candidate_mp3)
                    mp3_meta["path"] = str(candidate_mp3.relative_to(root))
                    candidate_manifest = trial_dir / f"seed-{inference_seed}.manifest.json"
                    candidate_item = {
                        "chunkId": chunk["chunkId"], "speakerId": speaker, "text": chunk["text"],
                        "settings": {"seed": inference_seed}, "wav": wav_meta, "mp3": mp3_meta,
                    }
                    write_json_atomic(candidate_manifest, {
                        "status": "complete", "dryRun": False, "modelInferenceInvoked": False,
                        "completedChunks": [candidate_item],
                    })
                    command = [
                        sys.executable, str(Path(__file__).with_name("evaluate_silma_seed.py")),
                        "--mp3", str(candidate_mp3), "--wav", str(candidate_wav),
                        "--manifest", str(candidate_manifest), "--chunk-id", chunk["chunkId"],
                        "--maximum-internal-silence", str(AUTO_SEED_MAX_INTERNAL_SILENCE_SECONDS),
                        "--duration-tolerance", str(AUTO_SEED_DURATION_TOLERANCE_SECONDS),
                        "--source-text", chunk["text"],
                    ]
                    for duration in successful_durations:
                        command.extend(["--successful-duration", str(duration)])
                    result = subprocess.run(command, capture_output=True, text=True, check=False)
                    if result.returncode not in (0, 1):
                        raise RuntimeError("CACHED_SEED_EVALUATION_FAILED")
                    evaluation = json.loads(result.stdout)
                    cpu_seconds = wall_seconds = encode_wall = 0.0
                else:
                    cpu_seconds, wall_seconds, encode_wall = candidate["cpuSeconds"], candidate["wallSeconds"], candidate["encodeWallSeconds"]
                    wav_meta, mp3_meta, evaluation = candidate["wav"], candidate["mp3"], candidate["evaluation"]

                if evaluation.get("pass") is True:
                    store_success(seed_cache_dir, seed_key, candidate_wav, candidate_mp3, extra={"evaluation": evaluation})
                    cache_status = "success_hit" if cache_hit else "success_stored"
                else:
                    rejectable = evaluation.get("passesInternalSilence") is False or evaluation.get("passesPeakAmplitude") is False
                    if auto_seed and rejectable:
                        store_rejection(seed_cache_dir, seed_key, evaluation)
                    cache_status = "rejection_stored" if auto_seed and rejectable else "uncached_failure"
                manifest.setdefault("seedCache", {}).setdefault(chunk["chunkId"], []).append({
                    "seed": inference_seed, "keyPrefix": seed_key[:12], "status": cache_status,
                })
                save_progress(root, manifest)
                trial = {
                    "attempt": attempt_number, "seed": inference_seed,
                    "durationSeconds": evaluation.get("durationSeconds"),
                    "longestInternalSilenceSeconds": evaluation.get("longestInternalSilenceSeconds"),
                    "peakAmplitude": evaluation.get("peakAmplitude"),
                    "rmsAmplitude": evaluation.get("rmsAmplitude"),
                    "passesDuration": evaluation.get("passesDuration"),
                    "passesInternalSilence": evaluation.get("passesInternalSilence"),
                    "passesPeakAmplitude": evaluation.get("passesPeakAmplitude"),
                    "passesRms": evaluation.get("passesRms"),
                    "pass": evaluation.get("pass") is True, "cacheHit": cache_hit,
                    "cacheKeyPrefix": seed_key[:12],
                    "candidateWav": str(candidate_wav.relative_to(root)),
                    "candidateMp3": str(candidate_mp3.relative_to(root)),
                }
                trial_records.append(trial)
                manifest.setdefault("autoSeedTrials", {})[chunk["chunkId"]] = trial_records
                manifest["lastCompletedSeedCheckpoint"] = {
                    "chunkId": chunk["chunkId"], "seed": inference_seed,
                    "candidateWavSha256": wav_meta["sha256"], "candidateMp3Sha256": mp3_meta["sha256"],
                }
                save_progress(root, manifest)
                print("AUTO_SEED_TRIAL " + json.dumps({
                    "chunkId": chunk["chunkId"], **trial
                }, ensure_ascii=True), flush=True)
                if evaluation.get("pass") is True:
                    chosen = {
                        "seed": inference_seed, "candidateWav": candidate_wav,
                        "candidateMp3": candidate_mp3, "wav": wav_meta, "mp3": mp3_meta,
                        "cpuSeconds": cpu_seconds, "wallSeconds": wall_seconds,
                        "encodeWallSeconds": encode_wall, "evaluation": evaluation,
                    }
                    successful_durations.append(float(evaluation["durationSeconds"]))
                    break

            if chosen is None:
                failure = {
                    "chunkId": chunk["chunkId"], "decision": "REJECTED_NEEDS_SCRIPT_EDIT",
                    "message": "no_seed_pass_for_chunk",
                    "bestRejectedSeed": trial_records[0]["seed"],
                    "triedSeeds": trial_records,
                }
                manifest.setdefault("failedChunks", []).append(failure)
                manifest.setdefault("autoSeedTrials", {})[chunk["chunkId"]] = trial_records
                save_progress(root, manifest)
                print("AUTO_SEED_REJECTED " + json.dumps(failure, ensure_ascii=True), file=sys.stderr, flush=True)
                raise RuntimeError("NO_SEED_PASSED")

            shutil.copy2(chosen["candidateWav"], final_wav)
            shutil.copy2(chosen["candidateMp3"], final_mp3)
            wav_meta = dict(chosen["wav"])
            wav_meta["path"], wav_meta["sha256"] = str(final_wav.relative_to(root)), sha256_file(final_wav)
            mp3_meta = dict(chosen["mp3"])
            mp3_meta["path"], mp3_meta["sha256"] = str(final_mp3.relative_to(root)), sha256_file(final_mp3)
            duration = wav_meta["durationSeconds"]
            timing = {
                "cpuSeconds": round(chosen["cpuSeconds"], 6),
                "wallSeconds": round(chosen["wallSeconds"], 6),
                "audioDurationSeconds": duration,
                "rtf": round(chosen["wallSeconds"] / duration, 6),
                "cpuRtf": round(chosen["cpuSeconds"] / duration, 6),
                "nfeStep": NFE_STEP, "encodeWallSeconds": round(chosen["encodeWallSeconds"], 6),
                "synthetic": False,
            }
            entry = {
                "chunkId": chunk["chunkId"], "speakerId": speaker,
                "speakerArabic": voice["labelArabic"], "text": chunk["text"],
                "wordCount": len(chunk["text"].split()),
                "settings": {
                    "method": "A", "voice": voice["voice"],
                    "referenceSpeed": voice["speed"], "referencePitch": voice["pitch"],
                    "synthesisSpeed": 1.0, "nfeStep": NFE_STEP, "seed": chosen["seed"],
                    "seedSelection": "auto-first-passing" if auto_seed else "explicit-or-default",
                },
                "reference": reference_details[speaker], "timing": timing,
                "wav": wav_meta, "mp3": mp3_meta, "synthetic": False,
                "cacheHit": chunk_cache_hit,
            }
            if auto_seed:
                entry["autoSeedTrials"] = trial_records
                manifest.setdefault("autoSeedTrials", {})[chunk["chunkId"]] = trial_records
            manifest["completedChunks"].append(entry)
            save_progress(root, manifest)
            print(json.dumps({
                "checkpoint": index, "total": len(CHUNKS), "chunkId": chunk["chunkId"],
                "speaker": speaker, "chosenSeed": chosen["seed"], "trials": trial_records,
                "cpuSeconds": timing["cpuSeconds"], "wallSeconds": timing["wallSeconds"],
                "durationSeconds": duration, "rtf": timing["rtf"],
                "wavSha256": wav_meta["sha256"][:12], "mp3Sha256": mp3_meta["sha256"][:12],
            }, ensure_ascii=True), flush=True)

        if len(manifest["completedChunks"]) != len(active_chunks):
            raise RuntimeError("COMPLETED_CHUNK_COUNT_MISMATCH")
        if selected_chunk_id is None and selected_chunk_ids is None:
            manifest["episode"] = make_episode_mix(root, manifest["completedChunks"])
        total_cpu = sum(float(item["timing"]["cpuSeconds"]) for item in manifest["completedChunks"])
        total_wall = sum(float(item["timing"]["wallSeconds"]) for item in manifest["completedChunks"])
        total_audio = sum(float(item["timing"]["audioDurationSeconds"]) for item in manifest["completedChunks"])
        manifest["measurementSummary"] = {
            "scope": "episode" if selected_chunk_id is None and selected_chunk_ids is None else "selected-chunks",
            "totalInferenceCpuSeconds": round(total_cpu, 6),
            "totalInferenceWallSeconds": round(total_wall, 6),
            "totalSpeechAudioSeconds": round(total_audio, 6),
            "aggregateWallRtf": round(total_wall / total_audio, 6),
            "aggregateCpuRtf": round(total_cpu / total_audio, 6),
        }
        if selected_chunk_id is not None or selected_chunk_ids is not None:
            manifest["partialGeneration"] = {
                "chunkId": selected_chunk_id,
                "chunkIds": list(selected_chunk_ids or ([] if selected_chunk_id is None else [selected_chunk_id])),
                "seed": seed_override,
                "fullEpisodeRebuildRequired": True,
            }
        manifest["jobElapsedSeconds"] = round(time.perf_counter() - started, 6)
        manifest["status"] = "complete"
        manifest["completedAt"] = datetime.now(timezone.utc).isoformat()
        save_progress(root, manifest)
        print(json.dumps({
            "status": "complete", "chunks": len(manifest["completedChunks"]),
            "totalInferenceCpuSeconds": manifest["measurementSummary"]["totalInferenceCpuSeconds"],
            "totalInferenceWallSeconds": manifest["measurementSummary"]["totalInferenceWallSeconds"],
            "actualGeneratedSpeechSeconds": manifest["measurementSummary"]["totalSpeechAudioSeconds"],
            "weights": {"silma": model_sha[:12], "vocos": vocoder_sha[:12]},
        }, ensure_ascii=True, indent=2), flush=True)
        return 0
    except Exception as exc:
        manifest["status"] = "failed"
        manifest["failedAt"] = datetime.now(timezone.utc).isoformat()
        manifest["error"] = f"{type(exc).__name__}: {exc}"
        manifest["jobElapsedSeconds"] = round(time.perf_counter() - started, 6)
        try:
            save_progress(root, manifest)
            (root / "failure.txt").write_text(manifest["error"] + "\n\n" + traceback.format_exc(), encoding="utf-8")
        except Exception as persist_error:
            print(f"FAILED_TO_PERSIST_FAILURE={type(persist_error).__name__}", file=sys.stderr)
        print(f"EPISODE_PILOT_FAILURE={manifest['error']}", file=sys.stderr, flush=True)
        print(f"COMPLETED_CHUNKS={len(manifest.get('completedChunks', []))}/{len(CHUNKS)}", file=sys.stderr, flush=True)
        return 1


def run_dry(root: Path, started: float) -> int:
    root.mkdir(parents=True, exist_ok=True)
    save_progress(root, {
        "episodeId": EPISODE_ID, "status": "dry-run-complete", "dryRun": True,
        "modelInferenceInvoked": False, "jobElapsedSeconds": round(time.perf_counter() - started, 6),
    })
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="artifacts/silma-letter-card")
    parser.add_argument("--references-dir", default="artifacts/silma-letter-card/references")
    parser.add_argument("--dry-run", action="store_true", help="Synthetic media plumbing test; no weights or SILMA.")
    parser.add_argument("--episode-manifest", required=True)
    parser.add_argument("--episode-id", default="letter-alif")
    parser.add_argument("--only-chunk-id")
    parser.add_argument("--chunk-ids", nargs="+")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--auto-seed", action="store_true")
    parser.add_argument("--max-seeds", type=int, default=DEFAULT_MAX_SEEDS)
    parser.add_argument("--time-budget-seconds", type=int, default=DEFAULT_TIME_BUDGET_SECONDS)
    parser.add_argument("--resume-from")
    args = parser.parse_args()

    global CHUNKS, EPISODE_ID, SCRIPT_MANIFEST_SHA256, SCRIPT_SOURCE_RECORD
    script_path = Path(args.episode_manifest).resolve(strict=True)
    script_data = json.loads(script_path.read_text(encoding="utf-8"))
    errors = validate_episode_manifest(script_data, args.episode_id)
    if errors:
        raise RuntimeError("INPUT_REJECT codes=" + ",".join(errors))
    if args.only_chunk_id is not None and args.chunk_ids is not None:
        raise RuntimeError("SELECTION_REJECT code=G008")
    selection: str | list[str] | None = args.chunk_ids if args.chunk_ids is not None else args.only_chunk_id
    if args.chunk_ids is not None and not args.auto_seed:
        raise RuntimeError("SELECTION_REJECT code=G009")
    if args.chunk_ids is not None and args.seed is not None:
        raise RuntimeError("SELECTION_REJECT code=G010")
    if not 1 <= args.max_seeds <= 32:
        raise RuntimeError("SELECTION_REJECT code=G011")
    if not 1 <= args.time_budget_seconds <= MAX_TIME_BUDGET_SECONDS:
        raise RuntimeError("SELECTION_REJECT code=G012")
    if args.resume_from is not None and (not args.auto_seed or selection is None):
        raise RuntimeError("SELECTION_REJECT code=G013")
    if args.seed is not None and selection is None:
        raise RuntimeError("SELECTION_REJECT code=G014")
    if args.seed is not None and args.auto_seed:
        raise RuntimeError("SELECTION_REJECT code=G015")
    if args.only_chunk_id is not None and args.seed is None and not args.auto_seed:
        raise RuntimeError("SELECTION_REJECT code=G016")
    if args.seed is not None and not 0 <= args.seed <= 2**31 - 1:
        raise RuntimeError("SELECTION_REJECT code=G017")
    if selection is not None:
        select_chunks(script_data["chunks"], selection)
    if args.dry_run and selection is not None:
        raise RuntimeError("SELECTION_REJECT code=G018")
    if args.dry_run and args.auto_seed:
        raise RuntimeError("SELECTION_REJECT code=G019")

    CHUNKS = script_data["chunks"]
    EPISODE_ID = script_data["episodeId"]
    SCRIPT_MANIFEST_SHA256 = sha256_file(script_path)
    SCRIPT_SOURCE_RECORD = script_data.get("source", {})
    root = Path(args.output_dir).resolve()
    if args.dry_run and root.exists() and any(root.iterdir()):
        raise RuntimeError("DRY_RUN_OUTPUT_DIRECTORY_NOT_EMPTY")
    if not args.dry_run:
        prepare_output_dir(root)
    else:
        root.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    if args.dry_run:
        return run_dry(root, started)
    return run_real(
        root, Path(args.references_dir).resolve(), started,
        args.only_chunk_id, args.seed, args.auto_seed, args.max_seeds,
        args.time_budget_seconds, Path(args.resume_from).resolve() if args.resume_from else None,
        args.chunk_ids,
    )


if __name__ == "__main__":
    raise SystemExit(main())
