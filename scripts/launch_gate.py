from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("OBJECT_REQUIRED")
    return value


def inspect_dry_run(request_path: Path, script_path: Path, report_path: Path) -> int:
    request = read_json(request_path)
    script = read_json(script_path)
    report = read_json(report_path)
    reasons = list(report.get("reasonCodes", []))
    if request.get("approved_by_owner") is not False:
        reasons.append("OWNER_APPROVAL_MUST_REMAIN_FALSE")
    if request.get("externalUpload") is not False:
        reasons.append("EXTERNAL_UPLOAD_MUST_REMAIN_FALSE")
    if report.get("passed") is not True or report.get("status") != "pass":
        reasons.append("DRY_RUN_NOT_PASSING")
    if request.get("format") != script.get("format"):
        reasons.append("FORMAT_MISMATCH")
    planned_duration = request.get("planningTargetDurationSeconds", request.get("targetDurationSeconds", 0))
    if abs(float(planned_duration) - float(script.get("targetDurationSeconds", 0))) > 0.25:
        reasons.append("DURATION_MISMATCH")
    reasons = sorted(set(reasons))
    if reasons:
        print(f"LAUNCH_GATE_INSPECTION_FAIL checks=5 reasons={len(reasons)}")
        for code in reasons:
            print(f"LAUNCH_GATE_REASON code={code}")
        return 2
    print("LAUNCH_GATE_INSPECTION_PASS state=ready-for-owner-review")
    print("OWNER_APPROVAL=false PUBLISH_AUTHORIZED=false EXTERNAL_UPLOAD=false")
    return 0


def inspect_package(package_path: Path) -> int:
    from studio.validate_contracts import validate_document

    package = read_json(package_path)
    failures = validate_document("publish-package", package)
    if package.get("approved_by_owner") is not False:
        failures.append("approved_by_owner must remain false")
    if package.get("externalUpload") is not False:
        failures.append("externalUpload must remain false")
    if package.get("status") != "ready-for-owner-review":
        failures.append("package status must be ready-for-owner-review")
    if package.get("ownerReviewStatus") != "awaiting-owner":
        failures.append("owner review must remain pending")
    if package.get("audienceReview") != "owner-review-required":
        failures.append("audience review must remain owner-controlled")
    if package.get("aiDisclosureReview") != "owner-review-required":
        failures.append("AI disclosure review must remain owner-controlled")
    if failures:
        print(f"LAUNCH_GATE_FAIL checks=7 reasons={len(set(failures))}")
        print("LAUNCH_GATE_REASONS=PACKAGE_OR_OWNER_STATE_INVALID")
        return 2
    print("LAUNCH_GATE_READY state=ready-for-owner-review")
    print("OWNER_APPROVAL=false PUBLISH_AUTHORIZED=false EXTERNAL_UPLOAD=false")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inspection-only", action="store_true")
    parser.add_argument("--request", type=Path)
    parser.add_argument("--script", type=Path)
    parser.add_argument("--dry-run-report", type=Path)
    parser.add_argument("--package", type=Path)
    args = parser.parse_args()
    try:
        if args.inspection_only:
            if args.request is None or args.script is None or args.dry_run_report is None:
                raise ValueError("INSPECTION_INPUTS_REQUIRED")
            return inspect_dry_run(args.request, args.script, args.dry_run_report)
        if args.package is None:
            raise ValueError("PACKAGE_REQUIRED")
        return inspect_package(args.package)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        print("LAUNCH_GATE_FAIL code=L900")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
