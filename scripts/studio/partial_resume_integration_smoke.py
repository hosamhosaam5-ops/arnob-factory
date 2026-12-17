#!/usr/bin/env python3
"""Exercise the complete partial-shard resume path with deterministic local media."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import types
import wave
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import evaluate_silma_seed  # noqa: E402
import silma_episode  # noqa: E402
import validate_silma_episode  # noqa: E402
from studio import merge_silma_shards, partial_resume  # noqa: E402


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_ascii(args: list[str], label: str, *, env: dict[str, str] | None = None) -> str:
    child_env = os.environ.copy()
    child_env["PYTHONIOENCODING"] = "ascii:backslashreplace"
    if env:
        child_env.update(env)
    result = subprocess.run(
        args,
        cwd=ROOT,
        env=child_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="backslashreplace",
        timeout=300,
    )
    combined = result.stdout + result.stderr
    arabic_count = sum(1 for char in combined if "\u0600" <= char <= "\u06ff")
    if arabic_count:
        raise RuntimeError(f"{label}_ARABIC_LOG_REJECT count={arabic_count}")
    if result.returncode:
        detail = combined.encode("ascii", "backslashreplace").decode("ascii")[-1800:]
        raise RuntimeError(f"{label}_FAILED exit={result.returncode} detail={detail}")
    return combined


def write_wav(path: Path, seconds: float, frequency: float, amplitude: int = 5200) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rate = 24000
    count = max(1, int(round(rate * seconds)))
    pcm = bytearray()
    for index in range(count):
        sample = int(amplitude * math.sin(2.0 * math.pi * frequency * index / rate))
        pcm.extend(struct.pack("<h", sample))
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(bytes(pcm))


def write_mp3(wav_path: Path, mp3_path: Path) -> None:
    run_ascii(
        [
            "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
            "-i", str(wav_path), "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "24000",
            "-codec:a", "libmp3lame", "-b:a", "128k", str(mp3_path),
        ],
        "STUB_MP3",
    )


def media_row(path: Path, root: Path) -> dict:
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration,size:stream=codec_name,sample_rate,channels,bit_rate",
            "-of", "json", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    data = json.loads(probe.stdout)
    stream = data["streams"][0]
    return {
        "path": path.relative_to(root).as_posix(),
        "sha256": sha(path),
        "sizeBytes": path.stat().st_size,
        "durationSeconds": float(data["format"]["duration"]),
        "codec": stream.get("codec_name"),
        "sampleRate": int(stream.get("sample_rate", 0)),
        "channels": int(stream.get("channels", 0)),
        "bitRate": int(stream.get("bit_rate") or 0),
    }


def validate_with_pinned_stub_weights(output: Path, script: Path, pins: dict[str, str]) -> None:
    old_argv = sys.argv[:]
    capture = io.StringIO()
    try:
        sys.argv = ["validate_silma_episode.py", str(output), str(script)]
        with patch.object(validate_silma_episode, "EXPECTED_WEIGHT_SHA256", pins):
            with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
                status = validate_silma_episode.main()
    finally:
        sys.argv = old_argv
    log = capture.getvalue()
    arabic_count = sum(1 for char in log if "\u0600" <= char <= "\u06ff")
    if arabic_count:
        raise RuntimeError(f"STUB_VALIDATOR_ARABIC_LOG_REJECT count={arabic_count}")
    if status != 0:
        raise RuntimeError(
            "STUB_VALIDATOR_FAILED detail="
            + log.encode("ascii", "backslashreplace").decode("ascii")[-1600:]
        )


def source_chunk(
    root: Path,
    chunk: dict,
    references: dict,
    index: int,
) -> dict:
    speaker = chunk["speakerId"]
    stem = f"{index:02d}-{speaker}"
    wav_path = root / "chunks" / f"{stem}.wav"
    mp3_path = root / "chunks" / f"{stem}.mp3"
    write_wav(wav_path, 4.0 + index * 0.03, 390.0 + index * 31.0)
    write_mp3(wav_path, mp3_path)
    voice = silma_episode.PERSONAS[speaker]
    return {
        "chunkId": chunk["chunkId"],
        "speakerId": speaker,
        "speakerArabic": voice["labelArabic"],
        "text": chunk["text"],
        "wordCount": len(chunk["text"].split()),
        "settings": {
            "method": "A",
            "voice": voice["voice"],
            "referenceSpeed": voice["speed"],
            "referencePitch": voice["pitch"],
            "synthesisSpeed": 1.0,
            "nfeStep": 16,
            "seed": 51000 + index,
            "seedSelection": "auto-first-passing",
        },
        "reference": references[speaker],
        "timing": {
            "cpuSeconds": 0.1,
            "wallSeconds": 0.2,
            "audioDurationSeconds": 4.0 + index * 0.03,
            "rtf": 0.2 / (4.0 + index * 0.03),
            "cpuRtf": 0.1 / (4.0 + index * 0.03),
            "nfeStep": 16,
            "encodeWallSeconds": 0.01,
            "synthetic": True,
        },
        "wav": media_row(wav_path, root),
        "mp3": media_row(mp3_path, root),
        "synthetic": True,
    }


def make_source_shard(
    root: Path,
    shard_name: str,
    selected: list[dict],
    completed: list[dict],
    status: str,
    full_script_sha: str,
    source_sha: str,
    refs_dir: Path,
    weights: dict,
) -> tuple[Path, Path]:
    shard = root / shard_name
    (shard / "chunks").mkdir(parents=True)
    references = silma_episode.snapshot_method_a_references(shard, refs_dir)
    rows = [
        source_chunk(shard, item, references, index)
        for index, item in enumerate(completed, start=1)
    ]
    shard_script = {
        "schemaVersion": 1,
        "status": "approved-script",
        "episodeId": "partial-resume-smoke",
        "source": {"inputSha256": source_sha},
        "chunks": selected,
    }
    shard_script_path = root / f"{shard_name}.json"
    shard_script_path.write_text(
        json.dumps(shard_script, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
    )
    manifest = {
        "schemaVersion": 1,
        "episodeId": "partial-resume-smoke",
        "status": status,
        "dryRun": False,
        "method": "A",
        "nfeStep": 16,
        "modelInferenceInvoked": True,
        "episodeScriptSha256": sha(shard_script_path),
        "chunksPlanned": len(selected),
        "totalChunksInScript": 6,
        "sourceProvenance": {"inputSha256": source_sha},
        "selectedChunkIds": [item["chunkId"] for item in selected],
        "completedChunks": rows,
        "autoSeedTrials": {},
        "weights": weights,
        "references": references,
        "measurementSummary": {
            "totalInferenceWallSeconds": 0.2 * len(rows),
            "totalInferenceCpuSeconds": 0.1 * len(rows),
        },
        "jobElapsedSeconds": 1.0,
    }
    (shard / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
    )
    return shard, shard_script_path


def generator_stub(
    manifest_path: Path,
    output_dir: Path,
    references_dir: Path,
    runner_temp: Path,
    model_sha: str,
    vocoder_sha: str,
) -> str:
    class StubTTS:
        def __init__(self, **_kwargs):
            pass

        def infer(
            self,
            *,
            ref_file: str,
            ref_text: str,
            gen_text: str,
            file_wave: str,
            seed: int,
            **_kwargs,
        ) -> None:
            prediction = evaluate_silma_seed.calibrated_duration_prediction(gen_text)
            duration = float(prediction["expected_seconds"])
            write_wav(
                Path(file_wave),
                duration,
                430.0 + (seed % 80),
                amplitude=6500,
            )

    torch_module = types.ModuleType("torch")
    torch_module.__version__ = "2.11.0"
    torch_module.cuda = types.SimpleNamespace(is_available=lambda: False)
    torch_module.version = types.SimpleNamespace(cuda=None)
    torch_module.set_num_threads = lambda _count: None
    torch_module.set_num_interop_threads = lambda _count: None

    torchaudio_module = types.ModuleType("torchaudio")
    torchaudio_module.__version__ = "2.11.0"
    torchaudio_module.load = lambda *_args, **_kwargs: None

    cached_path_module = types.ModuleType("cached_path")

    def cached_path(uri: str, cache_dir: str | None = None) -> str:
        del cache_dir
        return str(runner_temp / ("model.pt" if "silma-ai" in uri else "vocoder.bin"))

    cached_path_module.cached_path = cached_path
    silma_package = types.ModuleType("silma_tts")
    silma_package.__path__ = []
    silma_api = types.ModuleType("silma_tts.api")
    silma_api.SilmaTTS = StubTTS

    modules = {
        "torch": torch_module,
        "torchaudio": torchaudio_module,
        "cached_path": cached_path_module,
        "silma_tts": silma_package,
        "silma_tts.api": silma_api,
    }
    old_argv = sys.argv[:]
    argv = [
        "silma_episode.py",
        "--episode-manifest", str(manifest_path),
        "--episode-id", "partial-resume-smoke",
        "--output-dir", str(output_dir),
        "--references-dir", str(references_dir),
        "--auto-seed",
        "--max-seeds", "8",
        "--chunk-ids", "chunk-04",
    ]
    if "--chunk-ids" not in argv or argv[argv.index("--chunk-ids") + 1:] != ["chunk-04"]:
        raise RuntimeError("STUB_GENERATOR_CHUNK_IDS_GUARD_REJECT")

    old_env = os.environ.copy()
    os.environ.update({
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_RUN_ID": "partial-resume-smoke",
        "RUNNER_TEMP": str(runner_temp),
        "ARNOB_SEED_CACHE_DIR": str(runner_temp / "seed-cache"),
        "PYTHONIOENCODING": "ascii:backslashreplace",
    })
    stdout = io.StringIO()
    stderr = io.StringIO()
    try:
        sys.argv = argv
        with (
            patch.dict(sys.modules, modules),
            patch.object(silma_episode, "EXPECTED_MODEL_SHA256", model_sha),
            patch.object(silma_episode, "EXPECTED_VOCODER_SHA256", vocoder_sha),
            patch.object(
                silma_episode.importlib.metadata,
                "version",
                side_effect=lambda name: {
                    "silma-tts": "1.0.5",
                    "torch": "2.11.0",
                    "torchaudio": "2.11.0",
                }.get(name, "test"),
            ),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            status = silma_episode.main()
    finally:
        sys.argv = old_argv
        os.environ.clear()
        os.environ.update(old_env)

    log = stdout.getvalue() + stderr.getvalue()
    arabic_count = sum(1 for char in log if "\u0600" <= char <= "\u06ff")
    if arabic_count:
        raise RuntimeError(f"STUB_GENERATOR_ARABIC_LOG_REJECT count={arabic_count}")
    if status != 0:
        raise RuntimeError(
            "STUB_GENERATOR_FAILED detail="
            + log.encode("ascii", "backslashreplace").decode("ascii")[-1800:]
        )
    if "COMPLETED_CHUNKS=1/1" not in log:
        raise RuntimeError("STUB_GENERATOR_COMPLETED_CHUNK_MARKER_MISSING")
    return log


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="arnob-partial-resume-smoke-") as temporary:
        root = Path(temporary)
        runner_temp = root / "runner-temp"
        runner_temp.mkdir()
        refs_dir = root / "approved-references"
        run_ascii(
            ["bash", str(ROOT / "scripts" / "prepare_silma_method_a.sh"), str(refs_dir)],
            "REFERENCE_BOOTSTRAP",
        )

        model_path = runner_temp / "model.pt"
        vocoder_path = runner_temp / "vocoder.bin"
        model_path.write_bytes(b"deterministic-test-only-model-stub")
        vocoder_path.write_bytes(b"deterministic-test-only-vocoder-stub")
        model_sha, vocoder_sha = sha(model_path), sha(vocoder_path)
        weight_pins = {"silma": model_sha, "vocos": vocoder_sha}
        weights = {
            "silma": {
                "repository": silma_episode.MODEL_REPO,
                "file": model_path.name,
                "sizeBytes": model_path.stat().st_size,
                "sha256": model_sha,
                "expectedSha256": model_sha,
                "verifiedBeforeInference": True,
            },
            "vocos": {
                "repository": silma_episode.VOCODER_REPO,
                "file": vocoder_path.name,
                "sizeBytes": vocoder_path.stat().st_size,
                "sha256": vocoder_sha,
                "expectedSha256": vocoder_sha,
                "verifiedBeforeInference": True,
            },
        }

        source_sha = hashlib.sha256(b"partial-resume-source-input").hexdigest()
        full_chunks = [
            {"chunkId": f"chunk-{index:02d}", "speakerId": "pistachio" if index % 2 else "hazelnut",
             "speakerArabic": "فستق" if index % 2 else "بندق",
             "text": "بَيْت" if index % 2 else "بَاب"}
            for index in range(1, 7)
        ]
        full_script = {
            "schemaVersion": 1,
            "status": "approved-script",
            "episodeId": "partial-resume-smoke",
            "ageGroup": "3-5",
            "format": "16:9",
            "targetDurationSeconds": 36.0,
            "sourceResearchBrief": "studio/research/letter-b.json",
            "source": {"inputSha256": source_sha},
            "chunks": full_chunks,
        }
        full_path = root / "full-script.json"
        full_path.write_text(
            json.dumps(full_script, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )
        full_sha = sha(full_path)
        specs = [
            ("shard-01", full_chunks[0:2], full_chunks[0:2], "complete"),
            ("shard-02", full_chunks[2:4], full_chunks[2:3], "failed"),
            ("shard-03", full_chunks[4:6], full_chunks[4:6], "complete"),
        ]

        restored_root = root / "restored-shards"
        restored_root.mkdir()
        source_roots: dict[str, Path] = {}
        shard_scripts: dict[str, Path] = {}
        for shard_name, selected, completed, status in specs:
            source_dir, shard_script = make_source_shard(
                root, shard_name, selected, completed, status,
                full_sha, source_sha, refs_dir, weights,
            )
            restored_dir = restored_root / shard_name
            import shutil
            shutil.copytree(source_dir, restored_dir)
            source_roots[shard_name] = restored_dir
            shard_scripts[shard_name] = shard_script

        for shard_name in ("shard-01", "shard-03"):
            validate_with_pinned_stub_weights(
                source_roots[shard_name], shard_scripts[shard_name], weight_pins
            )

        matrix = [
            {"shard": "shard-01", "ids": ["chunk-01", "chunk-02"], "count": 2},
            {"shard": "shard-02", "ids": ["chunk-03", "chunk-04"], "count": 2},
            {"shard": "shard-03", "ids": ["chunk-05", "chunk-06"], "count": 2},
        ]
        with patch.object(partial_resume, "EXPECTED_WEIGHT_SHA256", weight_pins):
            plan = partial_resume.build_resume_plan(
                full_script,
                matrix,
                source_roots,
                {},
                ["chunk-04"],
                source_run_id=47574955143,
            )
        partial_row = next(row for row in plan["shards"] if row["shard"] == "shard-02")
        if partial_row["mode"] != "partial" or partial_row["preservedChunkIds"] != ["chunk-03"] or partial_row["missingChunkIds"] != ["chunk-04"]:
            raise RuntimeError("STUB_RESUME_PLAN_REJECT")

        restored_references = source_roots["shard-02"] / "references"
        if (restored_references / "reference-manifest.json").exists():
            raise RuntimeError("STUB_REFERENCE_FIXTURE_NOT_PARTIAL")
        reference_sha_before = {
            name: sha(restored_references / name)
            for name in ("pistachio-reference.wav", "hazelnut-reference.wav")
        }
        reference_env = {
            "ARNOB_COMMITTED_REFERENCES_DIR": str(restored_references),
            "ARNOB_REFERENCE_APPROVAL_MANIFEST": str(
                ROOT / "assets" / "references" / "pistachio-method-a-approval.json"
            ),
        }
        run_ascii(
            ["bash", str(ROOT / "scripts" / "prepare_silma_method_a.sh"), str(restored_references)],
            "RESTORED_REFERENCE_MANIFEST",
            env=reference_env,
        )
        silma_episode.validate_reference_manifest(restored_references)
        if any(
            sha(restored_references / name) != digest
            for name, digest in reference_sha_before.items()
        ):
            raise RuntimeError("STUB_REFERENCE_PCM_MUTATED")

        missing_script = dict(full_script)
        missing_script["chunks"] = [next(item for item in full_chunks if item["chunkId"] == "chunk-04")]
        missing_path = root / "missing-chunk-script.json"
        missing_path.write_text(
            json.dumps(missing_script, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )
        generated_dir = root / "generated-shard-02"
        generator_stub(
            missing_path,
            generated_dir,
            restored_references,
            runner_temp,
            model_sha,
            vocoder_sha,
        )
        validate_with_pinned_stub_weights(generated_dir, missing_path, weight_pins)

        assembled_dir = root / "assembled-shard-02"
        with patch.object(partial_resume, "EXPECTED_WEIGHT_SHA256", weight_pins):
            assembled = partial_resume.assemble_partial_shard(
                source_roots["shard-02"],
                generated_dir,
                full_script,
                plan,
                "shard-02",
                assembled_dir,
            )
        if [item["chunkId"] for item in assembled["completedChunks"]] != ["chunk-03", "chunk-04"]:
            raise RuntimeError("STUB_PARTIAL_SHARD_ASSEMBLY_REJECT")
        validate_with_pinned_stub_weights(assembled_dir, shard_scripts["shard-02"], weight_pins)

        merged_dir = root / "merged-episode"
        merged = merge_silma_shards.merge_shards(
            [source_roots["shard-01"], assembled_dir, source_roots["shard-03"]],
            full_path,
            merged_dir,
            "partial-resume-smoke",
            expected_chunk_count=6,
            expected_chunks_per_shard=2,
            model_inference_invoked=True,
        )
        completed = merged.get("completedChunks", [])
        wav_paths = [item["wav"]["path"] for item in completed]
        mp3_paths = [item["mp3"]["path"] for item in completed]
        if (
            len(completed) != 6
            or len(set(wav_paths)) != 6
            or len(set(mp3_paths)) != 6
            or len({item["chunkId"] for item in completed}) != 6
        ):
            raise RuntimeError("STUB_MERGE_UNIQUE_MEDIA_REJECT")

        # Exercise the director on a synthetic writer script built only from
        # documented vocalized lexicon words (بَيْت / بَاب, owner-approved).
        # The committed letter-b lesson script intentionally contains
        # unverified words that the voice gate correctly rejects (S021), so
        # the smoke must not depend on it or weaken the gate to pass.
        director_segments = []
        for index in range(12):
            director_segments.append({
                "segmentId": f"seg-{index + 1:03d}",
                "order": index + 1,
                "speakerId": "fistak" if index % 2 == 0 else "bondoq",
                "rawText": " ".join(
                    "بيت" if (index + offset) % 2 == 0 else "باب"
                    for offset in range(5)
                ),
                "diacritizedText": " ".join(
                    "بَيْت" if (index + offset) % 2 == 0 else "بَاب"
                    for offset in range(5)
                ),
                "emotion": ("happy", "curious", "calm", "encouraging")[index % 4],
                # 5 words at the calibrated Alif rate (validate_script
                # ALIF_SECONDS_PER_WORD), matching letter-b-mini segments.
                "durationSeconds": 2.52422,
                "pauseAfterSeconds": 0.08,
                "sceneId": f"scene-{index // 6 + 1:02d}",
                "learningStage": (
                    "listen", "distinguish", "pronounce", "compose"
                )[index % 4],
            })
        director_script = {
            "schemaVersion": 1,
            "episodeId": "partial-resume-director-smoke",
            "title": "Partial resume director smoke",
            "ageGroup": "3-5",
            "format": "16:9",
            "episodeType": "mini",
            "targetDurationSeconds": round(
                sum(
                    segment["durationSeconds"] + segment["pauseAfterSeconds"]
                    for segment in director_segments
                ),
                5,
            ),
            "sourceResearchBrief": "studio/research/letter-b.json",
            "segments": director_segments,
        }
        director_script_path = root / "director-smoke-script.json"
        director_script_path.write_text(
            json.dumps(director_script, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )
        director_dir = root / "director"
        run_ascii(
            [
                sys.executable, str(ROOT / "scripts" / "director.py"),
                "--script", str(director_script_path),
                "--output-dir", str(director_dir),
                "--no-storyboard",
            ],
            "DIRECTOR",
        )
        if not (director_dir / "shot-list.json").is_file() or not (director_dir / "timing.csv").is_file():
            raise RuntimeError("STUB_DIRECTOR_OUTPUT_MISSING")

        render_dir = root / "short-render"
        run_ascii(
            [
                sys.executable, str(ROOT / "scripts" / "render_character_episode.py"),
                "--input-dir", str(merged_dir),
                "--output-dir", str(render_dir),
                "--smoke-seconds", "3",
            ],
            "SHORT_RENDER",
        )
        report_path = render_dir / "render-report.json"
        if not report_path.is_file():
            raise RuntimeError("STUB_SHORT_RENDER_REPORT_MISSING")
        render_report = json.loads(report_path.read_text(encoding="utf-8"))
        if (
            render_report.get("smokeSeconds") != 3.0
            or render_report.get("framesWritten") != 72
            or abs(float(render_report.get("audioDurationSeconds", 0)) - 3.0) > 0.03
        ):
            raise RuntimeError("STUB_SHORT_RENDER_METRICS_REJECT")

        print(
            "PARTIAL_RESUME_INTEGRATION_PASS shards=3 chunks=6 "
            "preserved=5 generated=1 unique_media=12 short_render_frames=72 "
            "inference=STUB spend_usd=0"
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, RuntimeError) as exc:
        detail = str(exc).encode("ascii", "backslashreplace").decode("ascii")[:500]
        print(f"PARTIAL_RESUME_INTEGRATION_FAIL type={type(exc).__name__} detail={detail}")
        raise SystemExit(2)
