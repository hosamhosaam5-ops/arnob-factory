#!/usr/bin/env python3
"""Validate a sourced ARNOB script without printing source text."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from studio.validate_contracts import validate_document  # noqa: E402
from studio.validate_research_brief import validate_brief, normalize_arabic  # noqa: E402

TOKEN_RE = re.compile(r"[\u0621-\u06D3]+")
MARKS = {chr(value) for value in range(0x064B, 0x0660)} | {chr(0x0670)}
MAX_WORDS_PER_SEGMENT = 8
TARGET_MIN_SECONDS = 2.0
TARGET_MAX_SECONDS = 4.0
MAX_HARD_SECONDS = 6.0
MAX_PAUSE_SECONDS = 0.35
SAFE_ID_RE = re.compile(r"[a-zA-Z0-9._-]{1,100}\Z")
ALLOWED_LICENSES = {
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC",
    "CC0-1.0", "CC-BY-3.0", "CC-BY-4.0", "OFL-1.1",
    "LGPL-2.1-or-later", "GPL-2.0", "GPL-3.0-or-later",
}


def tokenize(value: str) -> list[str]:
    return TOKEN_RE.findall(value)


def has_mark(value: str) -> bool:
    return any(char in MARKS for char in value)


def safe_id(value: Any, fallback: str = "unknown") -> str:
    candidate = str(value)
    return candidate if SAFE_ID_RE.fullmatch(candidate) else fallback


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_script(data: dict[str, Any], root: Path = ROOT) -> list[str]:
    errors: set[str] = set()
    if validate_document("script", data):
        errors.add("W001")

    lexicon_path = root / "studio" / "lexicon" / "ar-pronunciation.json"
    vocab_lexicon: dict[str, dict[str, Any]] = {}
    try:
        lexicon = read_json(lexicon_path)
        for entry in lexicon.get("entries", []):
            vocab_lexicon[normalize_arabic(str(entry.get("word", "")))] = entry
    except (OSError, ValueError, TypeError):
        errors.add("W002")
        return sorted(errors)

    licenses_by_path: dict[str, dict[str, Any]] = {}
    try:
        licenses = read_json(root / "LICENSES.json")
        for entry in licenses.get("entries", []):
            asset_path = entry.get("assetPath")
            if isinstance(asset_path, str):
                licenses_by_path[asset_path] = entry
    except (OSError, ValueError, TypeError):
        errors.add("W003")

    brief_path_value = data.get("sourceResearchBrief")
    brief: dict[str, Any] = {}
    if not isinstance(brief_path_value, str) or not brief_path_value:
        errors.add("W004")
    else:
        brief_path = (root / brief_path_value).resolve()
        try:
            brief_path.relative_to(root.resolve())
            brief = read_json(brief_path)
            if validate_brief(brief, root):
                errors.add("W005")
            if brief.get("ageGroup") != data.get("ageGroup"):
                errors.add("W006")
        except (OSError, ValueError, TypeError):
            errors.add("W004")

    blocked_terms: set[str] = set()
    try:
        blocked_document = read_json(root / "studio" / "vocab" / "blocked-terms.json")
        blocked_terms = {normalize_arabic(str(item)) for item in blocked_document.get("blockedTerms", [])}
    except (OSError, ValueError, TypeError):
        errors.add("W022")

    brief_vocabulary = {
        normalize_arabic(str(item.get("word", "")))
        for item in brief.get("vocabulary", [])
    }
    confirmed_facts = {
        str(item.get("id"))
        for item in brief.get("facts", [])
        if item.get("status") == "confirmed"
    }

    raw_all_tokens: list[str] = []
    for segment in data.get("segments", []):
        raw_text = str(segment.get("rawText", ""))
        diacritized_text = str(segment.get("diacritizedText", ""))
        raw_tokens = tokenize(raw_text)
        diacritized_tokens = tokenize(diacritized_text)
        if len(raw_tokens) > MAX_WORDS_PER_SEGMENT:
            errors.add("W007")
        if len(raw_tokens) != len(diacritized_tokens):
            errors.add("W008")
        for index, raw_token in enumerate(raw_tokens):
            normalized = normalize_arabic(raw_token)
            raw_all_tokens.append(normalized)
            if normalized in blocked_terms:
                errors.add("W023")
            entry = vocab_lexicon.get(normalized)
            if entry is None:
                errors.add("W009")
                continue
            if index >= len(diacritized_tokens):
                continue
            spoken = diacritized_tokens[index]
            if not has_mark(spoken):
                errors.add("W010")
            expected = str(entry.get("diacritizedForm", ""))
            if spoken != expected:
                errors.add("W011")
        duration = segment.get("durationSeconds")
        if isinstance(duration, (int, float)) and not 0 < duration <= MAX_HARD_SECONDS:
            errors.add("W012")
        pause = segment.get("pauseAfterSeconds")
        if isinstance(pause, (int, float)) and pause > MAX_PAUSE_SECONDS:
            errors.add("W013")

        facts = segment.get("factIds", [])
        if any(str(fact_id) not in confirmed_facts for fact_id in facts):
            errors.add("W014")

        interaction = segment.get("interaction")
        is_prompt = "؟" in raw_text or "?" in raw_text
        has_focus_word = any(normalize_arabic(str(word)) in {normalize_arabic(token) for token in raw_tokens} for word in data.get("teachingWords", []))
        if (is_prompt or has_focus_word) and not interaction:
            errors.add("W015")
        if interaction:
            kind = interaction.get("kind")
            cue = str(interaction.get("cue", ""))
            if kind == "sfx":
                paths = [asset_path for asset_path in licenses_by_path if asset_path in cue]
                if not paths:
                    errors.add("W016")
                for asset_path in paths:
                    license_entry = licenses_by_path[asset_path]
                    if (
                        license_entry.get("allowed") is not True
                        or license_entry.get("license") not in ALLOWED_LICENSES
                        or not (root / asset_path).is_file()
                    ):
                        errors.add("W017")
            elif kind == "visual":
                if not cue.strip():
                    errors.add("W018")
            else:
                errors.add("W018")

    teaching_words = data.get("teachingWords", [])
    if data.get("ageGroup") == "3-5":
        if not teaching_words:
            errors.add("W019")
        for word in teaching_words:
            normalized = normalize_arabic(str(word))
            if normalized not in brief_vocabulary:
                errors.add("W020")
            if raw_all_tokens.count(normalized) < 3:
                errors.add("W021")

    return sorted(errors)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate one ARNOB script.")
    parser.add_argument("--file", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        data = read_json(args.file)
        errors = validate_script(data)
        script_id = safe_id(data.get("episodeId"))
    except (OSError, ValueError, TypeError, KeyError):
        print("SCRIPT_FAIL script_id=unknown reasons=1 codes=W099")
        return 2
    if errors:
        print(
            f"SCRIPT_FAIL script_id={script_id} reasons={len(errors)} "
            f"codes={','.join(errors)}"
        )
        return 2
    segment_count = len(data.get("segments", []))
    word_count = sum(len(tokenize(str(item.get("rawText", "")))) for item in data.get("segments", []))
    print(
        f"SCRIPT_PASS script_id={script_id} segments={segment_count} "
        f"words={word_count} teaching_words={len(data.get('teachingWords', []))} "
        f"target_band_segments={sum(TARGET_MIN_SECONDS <= item.get('durationSeconds', 0) <= TARGET_MAX_SECONDS for item in data.get('segments', []))}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
