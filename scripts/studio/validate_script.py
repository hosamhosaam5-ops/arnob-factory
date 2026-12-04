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
from studio.validate_research_brief import validate_brief  # noqa: E402
from studio.script_exceptions import word_limit_exception_status, word_limit_warning_segments  # noqa: E402
from studio.letter_b_engagement import engagement_summary, validate_letter_b_engagement  # noqa: E402

MARKS = {chr(value) for value in range(0x064B, 0x0660)} | {chr(0x0670)}
WORD_RE = re.compile(r"[\u0621-\u064A\u066E-\u06D3][\u0621-\u064A\u066E-\u06D3\u064B-\u065F\u0670]*")
ALIF_SECONDS_PER_WORD = 0.504843296460177
MAX_WORDS = {"3-5": 5, "6-8": 8, "9-12": 12}


def normalize_arabic(value: str) -> str:
    base = "".join(char for char in value if char not in MARKS and char != "\u0640")
    return base.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "ئ": "ي", "ى": "ي"})).strip()


def tokens(value: str) -> list[str]:
    return WORD_RE.findall(value)


def load_lexicon(root: Path) -> dict[str, set[str]]:
    data = json.loads((root / "studio" / "lexicon" / "ar-pronunciation.json").read_text(encoding="utf-8"))
    return {
        normalize_arabic(row["word"]): {
            value for value in [row.get("diacritizedForm"), *row.get("diacritizedAlternatives", [])]
            if isinstance(value, str)
        }
        for row in data["entries"]
    }


def load_lexicon_status(root: Path) -> dict[str, str]:
    data = json.loads((root / "studio" / "lexicon" / "ar-pronunciation.json").read_text(encoding="utf-8"))
    return {
        normalize_arabic(row["word"]): row.get("verificationStatus", "verified")
        for row in data["entries"]
    }


def load_lexicon_rows(root: Path) -> dict[str, dict[str, Any]]:
    data = json.loads((root / "studio" / "lexicon" / "ar-pronunciation.json").read_text(encoding="utf-8"))
    return {
        normalize_arabic(row["word"]): row
        for row in data["entries"]
    }


def _is_preserved_unvocalized_use(
    row: dict[str, Any] | None,
    script: dict[str, Any],
    segment: dict[str, Any],
    raw_word: str,
    voiced_word: str,
) -> bool:
    if not isinstance(row, dict) or raw_word != voiced_word:
        return False
    uses = row.get("preservedUnvocalizedUses", [])
    if not isinstance(uses, list):
        return False
    return any(
        isinstance(use, dict)
        and use.get("episodeId") == script.get("episodeId")
        and use.get("segmentOrder") == segment.get("order")
        and use.get("token") == raw_word
        for use in uses
    )


SCRIPT_SOURCE_BY_EPISODE = {
    "letter-b-mini-20261130": "studio/writer/letter-b-mini.json",
    "letter-b-rewrite-20261130": "studio/writer/letter-b.json",
    "letter-t-writer": "studio/writer/letter-t.json",
    "letter-th-writer": "studio/writer/letter-th.json",
    "story-template-6-8": "studio/writer/template-story-6-8.json",
    "story-template-9-12": "studio/writer/template-story-9-12.json",
    "comedy-template-9-12": "studio/writer/template-comedy-9-12.json",
}


def _is_preserved_unverified_use(
    row: dict[str, Any] | None,
    script: dict[str, Any],
    segment: dict[str, Any],
    raw_word: str,
    voiced_word: str,
) -> bool:
    if not isinstance(row, dict):
        return False
    source_script = SCRIPT_SOURCE_BY_EPISODE.get(script.get("episodeId"))
    if not source_script:
        return False
    uses = row.get("preservedUnverifiedUses", [])
    if not isinstance(uses, list):
        return False
    return any(
        isinstance(use, dict)
        and use.get("episodeId") == script.get("episodeId")
        and use.get("sourceScript") == source_script
        and use.get("segmentOrders") is not None
        and segment.get("order") in use.get("segmentOrders", [])
        and use.get("rawToken") == raw_word
        and use.get("diacritizedToken") == voiced_word
        for use in uses
    )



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

def validate_script_document(script: dict[str, Any], root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    if validate_document("script", script):
        errors.append("S001")
        return errors
    lexicon = load_lexicon(root)
    lexicon_status = load_lexicon_status(root)
    lexicon_rows = load_lexicon_rows(root)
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
            if word not in lexicon:
                errors.append("S005")
        for raw_word, voiced_word, normalized in zip(raw, voiced, voiced_norm):
            if normalized not in lexicon:
                continue
            status = lexicon_status.get(normalized)
            if status == "unverified":
                # Keep pre-existing script token pairs only in their exact legacy scope.
                if raw_word != voiced_word and not _is_preserved_unverified_use(
                    lexicon_rows.get(normalized), script, segment, raw_word, voiced_word
                ):
                    errors.append("S020")
                continue
            row = lexicon_rows.get(normalized)
            preserved = _is_preserved_unvocalized_use(
                row, script, segment, raw_word, voiced_word
            )
            if not any(mark in voiced_word for mark in MARKS):
                if not preserved:
                    errors.append("S004")
                    errors.append("S016")
            elif voiced_word not in lexicon[normalized]:
                errors.append("S016")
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
