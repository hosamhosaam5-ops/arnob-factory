from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
# validate_contracts / validate_research_brief pull in jsonschema and are
# imported lazily inside validate_script_document, so the spoken-token voice
# gate below stays importable with the standard library only (silma_episode.py
# runs in a runtime without jsonschema and must gate before inference).
from studio.script_exceptions import word_limit_exception_status, word_limit_warning_segments  # noqa: E402
from studio.letter_b_engagement import engagement_summary, validate_letter_b_engagement  # noqa: E402

MARKS = {chr(value) for value in range(0x064B, 0x0660)} | {chr(0x0670)}
WORD_RE = re.compile(r"[\u0621-\u064A\u066E-\u06D3][\u0621-\u064A\u066E-\u06D3\u064B-\u065F\u0670]*")
# Digits (ASCII, Arabic-Indic, Extended Arabic-Indic) and Latin letters are
# never spoken as-is; WORD_RE alone would silently skip them.
NON_ARABIC_SPOKEN_RE = re.compile(r"[0-9\u0660-\u0669\u06F0-\u06F9A-Za-z\u00C0-\u024F]")
LEXICON_STATUSES = {"verified", "verified-source", "owner-approved", "unverified"}
# Voice-gate codes: S005 token outside the lexicon, S004/S016 unvocalized or
# non-lexicon vocalization, S021 unverified token without an exact preserved
# scope (retires S020), S022 digit/Latin in spoken text, S023 no spoken
# Arabic token, S024 lexicon integrity failure at load.
ALIF_SECONDS_PER_WORD = 0.504843296460177
MAX_WORDS = {"3-5": 5, "6-8": 8, "9-12": 12}


def normalize_arabic(value: str) -> str:
    base = "".join(char for char in value if char not in MARKS and char != "\u0640")
    return base.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "ئ": "ي", "ى": "ي"})).strip()


def tokens(value: str) -> list[str]:
    return WORD_RE.findall(value)


def load_lexicon_rows(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    """Load the pronunciation lexicon, failing loudly on integrity errors.

    A duplicate normalized key, an unknown verification status, a verified
    entry without a vocalized form, or an unverified entry carrying a form
    all raise ValueError instead of being silently overwritten or ignored.
    """
    data = json.loads((root / "studio" / "lexicon" / "ar-pronunciation.json").read_text(encoding="utf-8"))
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise ValueError("LEXICON_ENTRIES_INVALID")
    rows: dict[str, dict[str, Any]] = {}
    for row in entries:
        if not isinstance(row, dict) or not isinstance(row.get("word"), str) or not row["word"].strip():
            raise ValueError("LEXICON_ENTRY_INVALID")
        key = normalize_arabic(row["word"])
        if not key:
            raise ValueError("LEXICON_ENTRY_INVALID")
        if key in rows:
            raise ValueError("LEXICON_DUPLICATE_NORMALIZED_KEY")
        status = row.get("verificationStatus", "verified")
        if status not in LEXICON_STATUSES:
            raise ValueError("LEXICON_STATUS_INVALID")
        alternatives = row.get("diacritizedAlternatives", [])
        if not isinstance(alternatives, list):
            raise ValueError("LEXICON_ALTERNATIVE_INVALID")
        forms = [row.get("diacritizedForm"), *alternatives]
        if status == "unverified":
            if any(isinstance(form, str) and form for form in forms):
                raise ValueError("LEXICON_UNVERIFIED_WITH_FORM")
        else:
            for form in forms:
                if (
                    not isinstance(form, str)
                    or not any(mark in form for mark in MARKS)
                    or normalize_arabic(form) != key
                ):
                    raise ValueError("LEXICON_VERIFIED_WITHOUT_VOCALIZED_FORM")
        for field in ("preservedUnverifiedUses", "preservedFormUses", "preservedUnvocalizedUses"):
            uses = row.get(field, [])
            if not isinstance(uses, list) or not all(isinstance(use, dict) for use in uses):
                raise ValueError("LEXICON_PRESERVED_USE_INVALID")
        rows[key] = row
    return rows


def load_lexicon(root: Path = ROOT) -> dict[str, set[str]]:
    return {
        key: {
            value for value in [row.get("diacritizedForm"), *row.get("diacritizedAlternatives", [])]
            if isinstance(value, str)
        }
        for key, row in load_lexicon_rows(root).items()
    }


def load_lexicon_status(root: Path = ROOT) -> dict[str, str]:
    return {
        key: row.get("verificationStatus", "verified")
        for key, row in load_lexicon_rows(root).items()
    }


SCRIPT_SOURCE_BY_EPISODE = {
    "letter-alif": "assets/episodes/letter-alif.json",
    "letter-b-mini-20261130": "studio/writer/letter-b-mini.json",
    "letter-b-rewrite-20261130": "studio/writer/letter-b.json",
    "letter-t-writer": "studio/writer/letter-t.json",
    "letter-th-writer": "studio/writer/letter-th.json",
    "story-template-6-8": "studio/writer/template-story-6-8.json",
    "story-template-9-12": "studio/writer/template-story-9-12.json",
    "comedy-template-9-12": "studio/writer/template-comedy-9-12.json",
}


def _is_preserved_spoken_use(
    row: dict[str, Any],
    episode_id: Any,
    position: Any,
    token: str,
    raw_token: str | None,
) -> bool:
    """Exact legacy scope only: same episode, source, position and token.

    Any change to the episode, the segment/chunk position, or the token
    itself falls outside the scope and is rejected by the voice gate.
    """
    if not isinstance(episode_id, str) or not isinstance(position, int):
        return False
    source = SCRIPT_SOURCE_BY_EPISODE.get(episode_id)
    for use in row.get("preservedUnverifiedUses", []):
        if (
            source is not None
            and use.get("episodeId") == episode_id
            and use.get("sourceScript") == source
            and position in use.get("segmentOrders", [])
            and use.get("diacritizedToken") == token
            and (raw_token is None or use.get("rawToken") == raw_token)
        ):
            return True
    for use in row.get("preservedFormUses", []):
        if (
            source is not None
            and use.get("episodeId") == episode_id
            and use.get("sourceScript") == source
            and position in use.get("segmentOrders", [])
            and use.get("token") == token
            and (raw_token is None or use.get("rawToken", token) == raw_token)
        ):
            return True
    for use in row.get("preservedUnvocalizedUses", []):
        if (
            use.get("episodeId") == episode_id
            and use.get("segmentOrder") == position
            and use.get("token") == token
            and raw_token in (None, token)
        ):
            return True
    return False


def validate_spoken_text(
    text: Any,
    *,
    episode_id: Any,
    position: Any,
    lexicon_rows: dict[str, dict[str, Any]],
    raw_tokens: list[str] | None = None,
) -> list[str]:
    """The single voice gate for every token that reaches TTS.

    Each Arabic token must be in the lexicon and appear literally in its
    documented vocalized form. Unverified entries are rejected (S021)
    unless an exact preserved legacy scope covers this episode, position
    and token. Digits and Latin letters are rejected (S022) instead of
    being skipped by the Arabic token pattern.
    """
    errors: list[str] = []
    if not isinstance(text, str):
        return ["S023"]
    if NON_ARABIC_SPOKEN_RE.search(text):
        errors.append("S022")
    spoken = tokens(text)
    if not spoken:
        errors.append("S023")
    for index, token in enumerate(spoken):
        raw_token = raw_tokens[index] if raw_tokens is not None and index < len(raw_tokens) else None
        row = lexicon_rows.get(normalize_arabic(token))
        if row is None:
            errors.append("S005")
            continue
        if _is_preserved_spoken_use(row, episode_id, position, token, raw_token):
            continue
        if row.get("verificationStatus", "verified") == "unverified":
            errors.append("S021")
            continue
        forms = {row.get("diacritizedForm"), *row.get("diacritizedAlternatives", [])}
        if token in forms:
            continue
        if not any(mark in token for mark in MARKS):
            errors.extend(["S004", "S016"])
        else:
            errors.append("S016")
    return sorted(set(errors))


def validate_spoken_chunks(
    chunks: list[dict[str, Any]],
    episode_id: Any,
    root: Path = ROOT,
) -> list[str]:
    """Voice-gate direct TTS chunks; position is the chunk number."""
    try:
        lexicon_rows = load_lexicon_rows(root)
    except (OSError, ValueError, KeyError, TypeError):
        return ["S024"]
    errors: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        if not isinstance(chunk, dict):
            continue
        match = re.fullmatch(r"chunk-([0-9]+)", str(chunk.get("chunkId") or ""))
        position = int(match.group(1)) if match else index
        errors.extend(validate_spoken_text(
                chunk.get("text"),
                episode_id=episode_id,
                position=position,
                lexicon_rows=lexicon_rows,
            ))
    return sorted(set(errors))


def repeated_segment_blocks(script: dict[str, Any], minimum_block_segments: int = 4, root: Path = ROOT) -> list[dict[str, int]]:
    """Find maximal repeated contiguous blocks; never emit or log segment text."""
    target = ""
    if script.get("targetLetter"):
        brief_path = root / script.get("sourceResearchBrief", "")
        if brief_path.is_file():
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
            if brief.get("vocabulary"):
                target = normalize_arabic(brief["vocabulary"][0].get("word", ""))
    signatures = []
    for segment in script.get("segments", []):
        words = [normalize_arabic(word) for word in tokens(segment.get("rawText", ""))]
        if target:
            words = ["<TARGET>" if word == target else word for word in words]
        signatures.append((segment.get("speakerId", ""), tuple(words)))
    candidates = []
    for length in range(len(signatures) // 2, minimum_block_segments - 1, -1):
        for first in range(0, len(signatures) - 2 * length + 1):
            for repeat in range(first + length, len(signatures) - length + 1):
                if signatures[first:first + length] == signatures[repeat:repeat + length]:
                    candidates.append((length, first, repeat))
        if candidates:
            break
    blocks, used = [], []
    for length, first, repeat in sorted(candidates, key=lambda item: (-item[0], item[1], item[2])):
        intervals = [(first, first + length), (repeat, repeat + length)]
        if any(a < d and c < b for a, b in intervals for c, d in used):
            continue
        blocks.append({"startIndex": first + 1, "endIndex": first + length,
                       "repeatStartIndex": repeat + 1, "length": length})
        used.extend(intervals)
    return blocks

def validate_script_document(
    script: dict[str, Any], root: Path = ROOT, *, include_voice_gate: bool = True
) -> list[str]:
    """Validate a script document.

    include_voice_gate=False is only for evidence-only rendering of audio
    that already exists: no token reaches TTS on that path, and every TTS
    entry point keeps calling the gate. All other checks still run.
    """
    from studio.validate_contracts import validate_document
    from studio.validate_research_brief import validate_brief

    errors: list[str] = []
    if validate_document("script", script):
        errors.append("S001")
        return errors
    try:
        lexicon_rows = load_lexicon_rows(root)
    except (OSError, ValueError, KeyError, TypeError):
        return ["S024"]
    blocked_data = json.loads((root / "studio" / "vocab" / "blocked-terms.json").read_text(encoding="utf-8"))
    blocked = {normalize_arabic(term) for term in blocked_data.get("blockedTerms", [])}
    maximum = MAX_WORDS.get(script.get("ageGroup", ""), 0)
    exception_status = word_limit_exception_status(script, root)
    exception_valid = exception_status == "valid"
    target, all_words = "", []
    target_letter = script.get("targetLetter")
    if target_letter:
        brief_path = root / script.get("sourceResearchBrief", "")
        if not brief_path.is_file():
            errors.append("S010")
        else:
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
            if validate_brief(brief, root):
                errors.append("S011")
            if brief.get("letter") != target_letter or brief.get("ageGroup") != script.get("ageGroup"):
                errors.append("S012")
            if brief.get("vocabulary"):
                target = normalize_arabic(brief["vocabulary"][0].get("word", ""))
    for segment in script.get("segments", []):
        raw = tokens(segment.get("rawText", ""))
        voiced = tokens(segment.get("diacritizedText", ""))
        raw_norm = [normalize_arabic(word) for word in raw]
        voiced_norm = [normalize_arabic(word) for word in voiced]
        all_words.extend(raw_norm)
        if script.get("ageGroup") == "3-5":
            if len(raw) > 8:
                errors.append("S002")
            elif len(raw) > maximum and not exception_valid:
                errors.append("S002")
                if exception_status == "invalid":
                    errors.append("S019")
        elif len(raw) > maximum:
            errors.append("S002")
        if raw_norm != voiced_norm:
            errors.append("S003")
        for word in raw_norm:
            if word in blocked:
                errors.append("S009")
        # One voice gate for the spoken (diacritized) text of every segment.
        if include_voice_gate:
            errors.extend(validate_spoken_text(
                segment.get("diacritizedText", ""),
                episode_id=script.get("episodeId"),
                position=segment.get("order"),
                lexicon_rows=lexicon_rows,
                raw_tokens=raw if len(raw) == len(voiced) else None,
            ))
        if segment.get("pauseAfterSeconds", 0) > 0.35:
            errors.append("S006")
        duration = segment.get("durationSeconds", 0)
        if not 2.0 <= duration <= 4.0:
            errors.append("S007")
        if abs(duration - len(raw) * ALIF_SECONDS_PER_WORD) > 0.35:
            errors.append("S008")
        if target and target in raw_norm:
            cue = segment.get("interaction") or {}
            if cue.get("kind") not in {"visual", "sfx"}:
                errors.append("S013")
            if cue.get("kind") == "sfx":
                licenses = json.loads((root / "LICENSES.json").read_text(encoding="utf-8"))
                if not any(row.get("assetPath") == cue.get("cue") and row.get("license") in licenses.get("policy", {}).get("allowed", []) for row in licenses.get("entries", [])):
                    errors.append("S014")
    if target and all_words.count(target) < 2:
        errors.append("S015")
    if target_letter and repeated_segment_blocks(script, root=root):
        errors.append("S017")
    stages = [segment.get("learningStage") for segment in script.get("segments", []) if "learningStage" in segment]
    if stages and any(stage not in {"listen", "distinguish", "pronounce", "compose"} for stage in stages):
        errors.append("S018")
    if script.get("episodeId") == "letter-b-lesson-20261204":
        errors.extend(validate_letter_b_engagement(script))
    return sorted(set(errors))

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--script", type=Path, required=True)
    args = parser.parse_args()
    try:
        script = json.loads(args.script.read_text(encoding="utf-8"))
        errors = validate_script_document(script)
    except (OSError, ValueError, KeyError, TypeError):
        errors, script = ["S900"], {}
    for block in repeated_segment_blocks(script):
        print(f"SCRIPT_REPEAT_BLOCK start={block['startIndex']} end={block['endIndex']} repeat={block['repeatStartIndex']} length={block['length']}")
    warning_rows = word_limit_warning_segments(script, ROOT)
    if warning_rows:
        indexes = ",".join(str(index) for index, _ in warning_rows)
        max_words = max(count for _, count in warning_rows)
        print(f"SCRIPT_WARNING code=W002 segments={indexes} max_words={max_words} soft_limit=5 absolute_limit=8")
    if script.get("segments") and any("segmentRole" in segment for segment in script["segments"]):
        summary = engagement_summary(script)
        print(f"LETTER_B_LINKAGE segments={summary['segmentCount']} linked={summary['linkedCount']} percent={summary['percent']} roles={summary['roleCount']}")
        if summary["unlinkedIndices"]:
            print("LETTER_B_LINKAGE_INDICES=" + ",".join(str(value) for value in summary["unlinkedIndices"]))
        if summary["invalidRoleIndices"]:
            print("LETTER_B_ROLE_INDICES=" + ",".join(str(value) for value in summary["invalidRoleIndices"]))
        if summary["missingExampleIndices"]:
            print("LETTER_B_EXAMPLE_MISSING_INDICES=" + ",".join(str(value) for value in summary["missingExampleIndices"]))
        if summary["invalidExampleIndices"]:
            print("LETTER_B_EXAMPLE_INVALID_INDICES=" + ",".join(str(value) for value in summary["invalidExampleIndices"]))
    if errors:
        print(f"SCRIPT_FAIL id={script.get('episodeId', 'unknown')} reasons={len(errors)} codes={','.join(errors)}")
        return 2
    count = len(script["segments"])
    words = sum(len(tokens(segment["rawText"])) for segment in script["segments"])
    target_count = 0
    if script.get("targetLetter"):
        brief = json.loads((ROOT / script["sourceResearchBrief"]).read_text(encoding="utf-8"))
        target = normalize_arabic(brief["vocabulary"][0]["word"])
        target_count = sum(normalize_arabic(word) == target for segment in script["segments"] for word in tokens(segment["rawText"]))
    within = sum(2.0 <= segment["durationSeconds"] <= 4.0 for segment in script["segments"])
    print(f"SCRIPT_PASS id={script['episodeId']} segments={count} words={words} target_words={target_count} within_2_4={within}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
