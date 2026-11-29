from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from studio.validate_contracts import validate_document  # noqa: E402

ALLOWED_LICENSES = {"CC0-1.0", "MIT", "CC-BY-4.0"}
MARKS = {chr(value) for value in range(0x064B, 0x0660)} | {chr(0x0670)}
TRANSLATION = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ؤ": "و", "ئ": "ي", "ى": "ي", "ـ": "",
})


def normalize_arabic(value: str) -> str:
    base = "".join(char for char in value if char not in MARKS)
    return base.translate(TRANSLATION).strip()


def age_words(root: Path, age_group: str) -> set[str]:
    path = root / "studio" / "vocab" / f"{age_group}.json"
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {normalize_arabic(row.get("word", "")) for row in data.get("entries", [])}


def validate_brief(brief: dict[str, Any], root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    if validate_document("research-brief", brief):
        errors.append("R001")
    letter = normalize_arabic(str(brief.get("letter", "")))
    if len(letter) != 1:
        errors.append("R002")
    source_ids = {row.get("id") for row in brief.get("sources", [])}
    source_by_id = {row.get("id"): row for row in brief.get("sources", [])}
    for source in brief.get("sources", []):
        if source.get("license") not in ALLOWED_LICENSES:
            errors.append("R003")
    for fact in brief.get("facts", []):
        ids = fact.get("sourceIds", [])
        if fact.get("status") == "confirmed" and not ids:
            errors.append("R004")
        if any(source_id not in source_ids for source_id in ids):
            errors.append("R005")
    blocked = json.loads(
        (root / "studio" / "vocab" / "blocked-terms.json").read_text(encoding="utf-8")
    )
    blocked_words = {normalize_arabic(word) for word in blocked["blockedTerms"]}
    for word in brief.get("vocabulary", []):
        normalized = normalize_arabic(word.get("word", ""))
        if normalized not in age_words(root, word.get("ageGroup", "")):
            errors.append("R006")
        if not normalized or normalized[0] != letter:
            errors.append("R007")
        ids = word.get("sourceIds", [])
        if not ids or any(source_id not in source_ids for source_id in ids):
            errors.append("R008")
        if any(
            source_by_id.get(source_id, {}).get("license") not in ALLOWED_LICENSES
            for source_id in ids
        ):
            errors.append("R009")
        if normalized in blocked_words:
            errors.append("R010")
    required = {"violence", "fear", "brands", "politics", "sectarian_religion"}
    if not required.issubset(set(brief.get("blockedCategories", []))):
        errors.append("R011")
    return sorted(set(errors))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--brief", type=Path, required=True)
    args = parser.parse_args()
    brief = json.loads(args.brief.read_text(encoding="utf-8"))
    errors = validate_brief(brief)
    if errors:
        print(
            f"RESEARCH_BRIEF_FAIL id={brief.get('episodeId', 'unknown')} "
            f"reasons={len(errors)} codes={','.join(errors)}"
        )
        return 2
    print(
        f"RESEARCH_BRIEF_PASS id={brief.get('episodeId', 'unknown')} "
        f"facts={len(brief.get('facts', []))} "
        f"vocabulary={len(brief.get('vocabulary', []))}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
