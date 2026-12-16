#!/usr/bin/env python3
"""Writer-segment to SILMA-chunk adapter; supports legacy ALIF input unchanged."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import wave
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from studio.validate_script import validate_script_document, validate_spoken_chunks  # noqa: E402

REFERENCE_TEXT = "مَرْحَبًا، هَذَا صَوْتٌ تَجْرِيبِيٌّ لِشَخْصِيَّةٍ كَرْتُونِيَّةٍ."
PERSONAS = {
    "fistak": {"speakerId": "pistachio", "speakerArabic": "فستق", "voice": "ar+f3", "speed": 160, "pitch": 68, "reference": "pistachio-reference.wav"},
    "bondoq": {"speakerId": "hazelnut", "speakerArabic": "بندق", "voice": "ar+m3", "speed": 140, "pitch": 43, "reference": "hazelnut-reference.wav"},
}
PINS = {
    "pistachio": {
        "file": "pistachio-reference.wav",
        "fileSha256": "f5318de003d2a9d41852478cddcf9439be976132f1d420aab72a10c78c97389f",
        "pcmSha256": "724b5f6020aef1f87d0942d15cb2f6aa78a70fbbfbf86d2800cd2b99972a49cb",
        "voice": "ar+f3", "speed": 160, "pitch": 68,
    },
    "hazelnut": {
        "file": "hazelnut-reference.wav",
        "fileSha256": "d8bc7d163a0ece3c4b885619473ddf8ac2cd4894672227aaa5d141bd82108e5d",
        "pcmSha256": "225479707276b3947c1e453da4074798b968183a2a969ceae0869ca69e14e9da",
        "voice": "ar+m3", "speed": 140, "pitch": 43,
    },
}
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,63}\Z")


class AdapterReject(ValueError):
    def __init__(self, code: str, index: int = 0, detail_codes: list[str] | None = None):
        super().__init__(code)
        self.code, self.index, self.detail_codes = code, index, detail_codes or []


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _reference_details(path: Path) -> dict[str, Any]:
    with wave.open(str(path), "rb") as wav:
        channels, rate, width, samples = wav.getnchannels(), wav.getframerate(), wav.getsampwidth(), wav.getnframes()
        pcm = wav.readframes(samples)
    return {
        "sha256": _sha(path),
        "pcmSha256": hashlib.sha256(pcm).hexdigest(),
        "sizeBytes": path.stat().st_size,
        "durationSeconds": round(samples / rate, 6),
        "sampleRate": rate,
        "channels": channels,
        "sampleWidthBytes": width,
        "samples": samples,
    }


def build_reference_manifest(reference_dir: Path) -> dict[str, Any]:
    files, personas = {}, {}
    for persona, pin in PINS.items():
        path = Path(reference_dir) / pin["file"]
        if not path.is_file():
            raise ValueError("R001")
        actual = _reference_details(path)
        if (
            actual["sha256"] != pin["fileSha256"]
            or actual["pcmSha256"] != pin["pcmSha256"]
            or actual["sampleRate"] != 24000
            or actual["channels"] != 1
            or actual["sampleWidthBytes"] != 2
            or actual["samples"] <= 0
        ):
            raise ValueError("R002")
        files[persona] = {
            "path": pin["file"],
            "sha256": actual["sha256"],
            "fileSha256": actual["sha256"],
            "pcmSha256": actual["pcmSha256"],
            "sizeBytes": actual["sizeBytes"],
            "durationSeconds": actual["durationSeconds"],
            "sampleRate": actual["sampleRate"],
            "channels": actual["channels"],
            "sampleWidthBytes": actual["sampleWidthBytes"],
            "samples": actual["samples"],
        }
        personas[persona] = {
            "voice": pin["voice"], "speed": pin["speed"],
            "pitch": pin["pitch"], "file": pin["file"],
        }
    return {
        "method": "A",
        "engine": "eSpeak NG",
        "referenceText": REFERENCE_TEXT,
        "license": "GPL-3.0-or-later",
        "personas": personas,
        "files": files,
    }


def _direct_chunks(document: dict[str, Any], episode_id: str) -> list[dict[str, Any]]:
    chunks = document.get("chunks")
    if not isinstance(chunks, list) or not 1 <= len(chunks) <= 48:
        raise AdapterReject("E020")
    seen = set()
    for index, item in enumerate(chunks, start=1):
        if not isinstance(item, dict):
            raise AdapterReject("E021", index)
        if item.get("speakerId") not in {"pistachio", "hazelnut"}:
            raise AdapterReject("E022", index)
        if item.get("chunkId") != f"chunk-{index:02d}" or item["chunkId"] in seen:
            raise AdapterReject("E023", index)
        if not isinstance(item.get("text"), str) or not item["text"].strip():
            raise AdapterReject("E024", index)
        if not isinstance(item.get("reference"), dict) or not isinstance(item.get("settings"), dict):
            raise AdapterReject("E025", index)
        seen.add(item["chunkId"])
    # Direct chunks bypass the writer validator, so the voice gate runs here:
    # no unverified, unvocalized, out-of-lexicon, digit or Latin token may
    # reach TTS outside an exact preserved legacy scope (e.g. letter-alif).
    failures = validate_spoken_chunks(chunks, episode_id, ROOT)
    if failures:
        raise AdapterReject("E026", 0, failures)
    return [dict(item) for item in chunks]


def _segments_to_chunks(document: dict[str, Any]) -> list[dict[str, Any]]:
    segments = document.get("segments")
    if not isinstance(segments, list) or not 1 <= len(segments) <= 48:
        raise AdapterReject("E030")
    failures = validate_script_document(document, ROOT)
    if failures:
        raise AdapterReject("E100", 0, failures)
    chunks = []
    for index, segment in enumerate(segments, start=1):
        if not isinstance(segment, dict):
            raise AdapterReject("E031", index)
        if segment.get("order") != index:
            raise AdapterReject("E032", index)
        persona = PERSONAS.get(segment.get("speakerId"))
        if persona is None:
            raise AdapterReject("E033", index)
        text = segment.get("diacritizedText")
        if not isinstance(text, str) or not text.strip():
            raise AdapterReject("E034", index)
        chunks.append({
            "chunkId": f"chunk-{index:02d}",
            "speakerId": persona["speakerId"],
            "speakerArabic": persona["speakerArabic"],
            "text": text,
            "reference": {
                "persona": persona["speakerId"],
                "method": "A",
                "generatedAtRuntime": True,
                "generatedFile": f"references/{persona['reference']}",
            },
            "settings": {
                "method": "A",
                "voice": persona["voice"],
                "referenceSpeed": persona["speed"],
                "referencePitch": persona["pitch"],
                "synthesisSpeed": 1,
                "nfeStep": 16,
            },
        })
    return chunks


def adapt_script(document: dict[str, Any], input_sha256: str) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise AdapterReject("E001")
    if document.get("schemaVersion") != 1:
        raise AdapterReject("E002")
    episode_id = document.get("episodeId")
    if not isinstance(episode_id, str) or SLUG.fullmatch(episode_id) is None:
        raise AdapterReject("E003")
    if not isinstance(input_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", input_sha256):
        raise AdapterReject("E004")
    if "segments" in document:
        chunks = _segments_to_chunks(document)
    elif "chunks" in document:
        chunks = _direct_chunks(document, episode_id)
    else:
        raise AdapterReject("E005")
    script_id = document.get("scriptId", episode_id)
    if not isinstance(script_id, str) or not script_id.isascii() or not script_id:
        raise AdapterReject("E006")
    return {
        "schemaVersion": 1,
        "status": "approved-script",
        "episodeId": episode_id,
        "title": document.get("title", ""),
        "chunks": chunks,
        "source": {"scriptId": script_id, "inputSha256": input_sha256},
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--script", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--build-reference-manifest", action="store_true")
    parser.add_argument("--references-dir", type=Path, default=Path("assets/references"))
    args = parser.parse_args()
    try:
        if args.build_reference_manifest:
            manifest = build_reference_manifest(args.references_dir)
            output = args.output or args.references_dir / "reference-manifest.json"
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(manifest, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
            print("REFERENCE_MANIFEST_PASS files=2 method=A")
            return 0
        if args.script is None or args.output is None:
            raise AdapterReject("E007")
        raw = args.script.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        result = adapt_script(json.loads(raw.decode("utf-8")), digest)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
        print(f"ADAPTER_PASS episode={result['episodeId']} chunks={len(result['chunks'])} input_sha256={digest}")
        return 0
    except AdapterReject as exc:
        extra = ",".join(exc.detail_codes)
        suffix = f" reason_codes={extra}" if extra else ""
        print(f"ADAPTER_REJECT code={exc.code} index={exc.index}{suffix}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, wave.Error):
        print("ADAPTER_REJECT code=E900 index=0", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
