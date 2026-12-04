from __future__ import annotations

import re
from typing import Any

ARABIC_WORD = re.compile(r"[\u0621-\u064A\u066E-\u06D3][\u0621-\u064A\u066E-\u06D3\u064B-\u065F\u0670]*")
ROLES = {"introduction", "sound-drill", "example-word", "counting", "recap", "closing"}
MARKS = {chr(value) for value in range(0x064B, 0x0660)} | {chr(0x0670)}


def normalize_arabic(value: str) -> str:
    base = "".join(char for char in value if char not in MARKS and char != "\u0640")
    return base.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
        "ؤ": "و", "ئ": "ي", "ى": "ي",
    })).strip()


def _example_candidates(text: str) -> set[str]:
    candidates: set[str] = set()
    for token in ARABIC_WORD.findall(text):
        value = normalize_arabic(token)
        candidates.add(value)
        for prefix in ("وال", "ال", "و"):
            if value.startswith(prefix) and len(value) > len(prefix):
                candidates.add(value[len(prefix):])
    return candidates


def _has_letter_sound(text: str) -> bool:
    return any(
        normalize_arabic(token) == "ب" and "َ" in token
        for token in ARABIC_WORD.findall(text)
    )


def _repeated_block_indices(segments: list[dict[str, Any]]) -> list[int]:
    signatures = [
        tuple(normalize_arabic(word) for word in ARABIC_WORD.findall(segment.get("rawText", "")))
        for segment in segments
    ]
    for length in range(len(signatures) // 2, 1, -1):
        for first in range(0, len(signatures) - 2 * length + 1):
            for repeat in range(first + length, len(signatures) - length + 1):
                if signatures[first:first + length] == signatures[repeat:repeat + length]:
                    return list(range(first + 1, first + length + 1)) + list(range(repeat + 1, repeat + length + 1))
    return []


def engagement_summary(script: dict[str, Any]) -> dict[str, Any]:
    segments = script.get("segments", [])
    linked_indices: list[int] = []
    unlinked_indices: list[int] = []
    present_roles: set[str] = set()
    invalid_examples: list[int] = []
    invalid_role_indices: list[int] = []
    missing_example_indices: list[int] = []
    for index, segment in enumerate(segments, 1):
        role = segment.get("segmentRole")
        if role in ROLES:
            present_roles.add(role)
        else:
            invalid_role_indices.append(index)
        examples = segment.get("exampleWords", [])
        candidates = _example_candidates(segment.get("rawText", ""))
        examples_valid = isinstance(examples, list)
        if role == "example-word" and not examples:
            missing_example_indices.append(index)
        for example in examples if isinstance(examples, list) else []:
            normalized = normalize_arabic(str(example))
            if not normalized.startswith("ب") or normalized not in candidates:
                examples_valid = False
                invalid_examples.append(index)
        if _has_letter_sound(segment.get("rawText", "")) or (examples_valid and bool(examples)):
            linked_indices.append(index)
        else:
            unlinked_indices.append(index)
    count = len(segments)
    linked_count = len(linked_indices)
    percent = int((linked_count * 100) // count) if count else 0
    return {
        "segmentCount": count,
        "linkedCount": linked_count,
        "percent": percent,
        "roleCount": len(present_roles),
        "missingRoles": sorted(ROLES - present_roles),
        "linkedIndices": linked_indices,
        "unlinkedIndices": unlinked_indices,
        "invalidExampleIndices": sorted(set(invalid_examples)),
        "invalidRoleIndices": sorted(set(invalid_role_indices)),
        "missingExampleIndices": sorted(set(missing_example_indices)),
        "repeatedBlockIndices": sorted(set(_repeated_block_indices(segments))),
    }


def validate_letter_b_engagement(script: dict[str, Any]) -> list[str]:
    summary = engagement_summary(script)
    errors: list[str] = []
    count = summary["segmentCount"]
    required_linked = (count * 70 + 99) // 100
    if summary["percent"] < 70 or summary["linkedCount"] < required_linked:
        errors.append("B001")
    if summary["invalidExampleIndices"]:
        errors.append("B002")
    if summary["missingRoles"]:
        errors.append("B003")
    if summary["repeatedBlockIndices"]:
        errors.append("B004")
    if summary["invalidRoleIndices"]:
        errors.append("B005")
    if summary["missingExampleIndices"]:
        errors.append("B006")
    return sorted(set(errors))
