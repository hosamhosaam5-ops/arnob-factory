#!/usr/bin/env python3
"""Content-addressed cache of successful SILMA candidate WAV/MP3 files and rejected seeds."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _valid_key(key: str) -> bool:
    return (
        isinstance(key, str) and len(key) == 64
        and all(character in "0123456789abcdef" for character in key)
    )


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def cache_key(text: str, reference_pcm_sha256: str, seed: int,
              silma_weight_sha256: str, vocoder_weight_sha256: str) -> str:
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        raise ValueError("invalid_seed")
    values = (reference_pcm_sha256, silma_weight_sha256, vocoder_weight_sha256)
    if any(
        not isinstance(value, str) or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
        for value in values
    ):
        raise ValueError("invalid_fingerprint")
    data = {
        "textSha256": _digest(text.encode("utf-8")),
        "referencePcmSha256": reference_pcm_sha256,
        "seed": seed,
        "silmaWeightSha256": silma_weight_sha256,
        "vocoderWeightSha256": vocoder_weight_sha256,
    }
    return _digest(json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii"))


def store_success(cache_dir: Path, key: str, wav_source: Path, mp3_source: Path,
                  extra: dict | None = None) -> dict:
    if not _valid_key(key):
        raise ValueError("invalid_cache_key")
    if not Path(wav_source).is_file() or not Path(mp3_source).is_file():
        raise FileNotFoundError("cache_source_missing")
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    wav, mp3 = cache_dir / f"{key}.wav", cache_dir / f"{key}.mp3"
    shutil.copy2(wav_source, wav)
    shutil.copy2(mp3_source, mp3)
    metadata = {
        "schemaVersion": 1, "key": key, "status": "success",
        "wavSha256": file_sha256(wav), "mp3Sha256": file_sha256(mp3),
        "extra": extra or {},
    }
    (cache_dir / f"{key}.json").write_text(
        json.dumps(metadata, sort_keys=True, ensure_ascii=True) + "\n", encoding="ascii"
    )
    rejected = cache_dir / f"{key}.rejected.json"
    if rejected.exists():
        rejected.unlink()
    return metadata


def load_success(cache_dir: Path, key: str):
    if not _valid_key(key):
        raise ValueError("invalid_cache_key")
    cache_dir = Path(cache_dir)
    metadata_path, wav, mp3 = (
        cache_dir / f"{key}.json", cache_dir / f"{key}.wav", cache_dir / f"{key}.mp3"
    )
    if not metadata_path.is_file() or not wav.is_file() or not mp3.is_file():
        return None
    try:
        metadata = json.loads(metadata_path.read_text(encoding="ascii"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if (
        not isinstance(metadata, dict)
        or metadata.get("schemaVersion") != 1
        or metadata.get("status") != "success"
        or metadata.get("key") != key
        or not isinstance(metadata.get("extra", {}), dict)
    ):
        return None
    if file_sha256(wav) != metadata.get("wavSha256") or file_sha256(mp3) != metadata.get("mp3Sha256"):
        return None
    return {
        "key": key, "wavPath": wav, "mp3Path": mp3,
        "wavSha256": metadata["wavSha256"], "mp3Sha256": metadata["mp3Sha256"],
        "extra": metadata.get("extra", {}),
    }


def store_rejection(cache_dir: Path, key: str, rejection: dict) -> dict:
    """Memoize a QA rejection for exactly this text/reference/seed/weights key."""
    if not _valid_key(key):
        raise ValueError("invalid_cache_key")
    if not isinstance(rejection, dict) or rejection.get("pass") is not False:
        raise ValueError("rejection_must_be_failed_evaluation")
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "schemaVersion": 1, "key": key, "status": "rejected",
        "rejection": rejection,
    }
    path = cache_dir / f"{key}.rejected.json"
    path.write_text(json.dumps(record, sort_keys=True, ensure_ascii=True) + "\n", encoding="ascii")
    return record


def load_rejection(cache_dir: Path, key: str):
    if not _valid_key(key):
        raise ValueError("invalid_cache_key")
    path = Path(cache_dir) / f"{key}.rejected.json"
    if not path.is_file():
        return None
    try:
        record = json.loads(path.read_text(encoding="ascii"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if (
        not isinstance(record, dict)
        or record.get("schemaVersion") != 1
        or record.get("key") != key
        or record.get("status") != "rejected"
        or not isinstance(record.get("rejection"), dict)
        or record["rejection"].get("pass") is not False
    ):
        return None
    return record["rejection"]


def cached_success_or_call(cache_dir: Path, key: str, generate):
    """Return an integrity-checked cache hit, or call the generator exactly once."""
    cached = load_success(cache_dir, key)
    if cached is not None:
        return True, cached
    return False, generate()
