from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TRANSITIONS = {
    "مخططة": {"بحث"},
    "بحث": {"كتابة"},
    "كتابة": {"إخراج"},
    "إخراج": {"إنتاج"},
    "إنتاج": {"QA"},
    "QA": {"جاهزة للنشر"},
    "جاهزة للنشر": {"نُشرت يدوياً من المالك"},
    "نُشرت يدوياً من المالك": set(),
    "نُفِّذت": set(),
}


def validate_transition(
    current: str, proposed: str, approval_record: dict[str, Any] | None = None
) -> list[str]:
    errors: list[str] = []
    if proposed not in TRANSITIONS.get(current, set()):
        errors.append("P001")
    if proposed in {"جاهزة للنشر", "نُشرت يدوياً من المالك"}:
        valid_owner_record = (
            isinstance(approval_record, dict)
            and approval_record.get("approved_by_owner") is True
            and isinstance(approval_record.get("approvalId"), str)
            and bool(approval_record["approvalId"].strip())
            and isinstance(approval_record.get("approvedAt"), str)
            and bool(approval_record["approvedAt"].strip())
        )
        if not valid_owner_record:
            errors.append("P002")
    return errors


def validate_queue(queue: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    episode_ids: set[str] = set()
    if queue.get("schemaVersion") != 1 or len(queue.get("sequence", [])) != 6:
        errors.append("P010")
    for episode in queue.get("episodes", []):
        episode_id = episode.get("episodeId", "")
        if not episode_id or episode_id in episode_ids:
            errors.append("P011")
        episode_ids.add(episode_id)
        if episode.get("status") not in queue.get("allowedStates", []):
            errors.append("P012")
        if episode.get("status") == "نُفِّذت":
            valid_release = episode.get("releaseUrl", "").endswith(
                "/alif-episode-v1"
            )
            if episode_id != "letter-alif" or not valid_release:
                errors.append("P013")
            if not episode.get("runIds"):
                errors.append("P014")
    expected_counts = {
        "arabic-letters": 28,
        "english-letters": 26,
        "arabic-numbers": 10,
        "english-numbers": 10,
    }
    sequence = {item.get("series"): item for item in queue.get("sequence", [])}
    for series, expected in expected_counts.items():
        actual = len(sequence.get(series, {}).get("items", []))
        if actual != expected:
            errors.append("P015")
    return sorted(set(errors))


def validate_approvals(approvals: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for index, record in enumerate(approvals.get("records", [])):
        approved = record.get("approved_by_owner")
        approval_id = record.get("approvalId")
        approved_at = record.get("approvedAt")
        if approved is False:
            if approval_id is not None or approved_at is not None:
                errors.append(f"P{20 + index:03d}")
        elif approved is True:
            if not (
                isinstance(approval_id, str)
                and approval_id.strip()
                and isinstance(approved_at, str)
                and approved_at.strip()
            ):
                errors.append(f"P{20 + index:03d}")
        else:
            errors.append(f"P{20 + index:03d}")
    return errors


def build_status(queue: dict[str, Any], runs: list[dict[str, Any]]) -> str:
    by_id = {run.get("id"): run for run in runs}
    rows = [
        "# ARNOB STUDIO — STATUS",
        "",
        f"Episode count: {len(queue['episodes'])}",
        "",
        "| Episode | Series | State | Latest run | Conclusion | Release |",
        "|---|---|---|---:|---|---|",
    ]
    for episode in queue["episodes"]:
        latest = next(
            (
                by_id[run_id]
                for run_id in reversed(episode.get("runIds", []))
                if run_id in by_id
            ),
            {},
        )
        rows.append(
            f"| {episode['episodeId']} | {episode['series']} | "
            f"{episode['status']} | {latest.get('id', '—')} | "
            f"{latest.get('conclusion', 'UNKNOWN')} | "
            f"{episode.get('releaseUrl', '—')} |"
        )
    rows.extend(
        [
            "",
            "## Assets",
            "",
            "| Episode | Asset paths |",
            "|---|---|",
        ]
    )
    for episode in queue["episodes"]:
        assets = ", ".join(episode.get("assetPaths", [])) or "—"
        rows.append(f"| {episode['episodeId']} | {assets} |")
    rows.extend(
        [
            "",
            "## Voice gate",
            "",
            "بوابة الصوت (2026-12-17): كل رمز منطوق بصيغة مشكولة موثقة في المعجم؛ "
            "الكلمات الـ55 غير الموثقة مرفوضة (`S021`) إلا بنطاق محفوظ دقيق، "
            "والألف المنشور يمر بنطاقه دون تعديل نصه. إعادة توليد صوت الباء محظورة "
            "حتى تُشكَّل كلماته الـ55 بصيغ موثقة؛ الصوت الحالي لا يُعاد توليده. "
            "الاستماع البشري ما زال مطلوبًا قبل أي نشر. "
            "التفاصيل: `docs/studio/LEXICON-SOURCES.md`.",
        ]
    )
    return "\n".join(rows) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--runs", type=Path, default=ROOT / "studio" / "runs-snapshot.json"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "docs" / "studio" / "STATUS.md"
    )
    args = parser.parse_args()
    queue = json.loads((ROOT / "studio" / "queue.json").read_text())
    approvals = json.loads((ROOT / "studio" / "approvals.json").read_text())
    errors = validate_queue(queue) + validate_approvals(approvals)
    if errors:
        print(f"STATUS_FAIL reasons={len(errors)} codes={','.join(errors)}")
        return 2
    runs = json.loads(args.runs.read_text()) if args.runs.exists() else []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(build_status(queue, runs), encoding="utf-8")
    print(f"STATUS_PASS episodes={len(queue['episodes'])} runs={len(runs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
