from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from studio.validate_contracts import validate_document  # noqa: E402
from studio.validate_research_brief import validate_brief  # noqa: E402
from studio.validate_script import validate_script_document  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode-id", required=True)
    parser.add_argument("--brief", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--shot-list", type=Path, required=True)
    parser.add_argument("--bundle-manifest", type=Path, required=True)
    parser.add_argument("--approval", type=Path, required=True)
    parser.add_argument("--licenses", type=Path, default=ROOT / "LICENSES.json")
    args = parser.parse_args()
    errors: list[str] = []
    contract_inputs = [
        (args.brief, "research-brief", "L101"),
        (args.script, "script", "L201"),
        (args.shot_list, "shot-list", "L301"),
    ]
    for path, contract_type, code in contract_inputs:
        if not path.is_file():
            errors.append(code)
            continue
        document = json.loads(path.read_text(encoding="utf-8"))
        if validate_document(contract_type, document):
            errors.append(f"{code}-INVALID")
            continue
        if contract_type == "research-brief" and validate_brief(document):
            errors.append(f"{code}-SEMANTIC")
        if contract_type == "script" and validate_script_document(document):
            errors.append(f"{code}-SEMANTIC")

    if not args.licenses.is_file():
        errors.append("L401")
    if not args.bundle_manifest.is_file():
        errors.append("L501")
    elif args.licenses.is_file():
        licenses = json.loads(args.licenses.read_text(encoding="utf-8"))
        allowed = set(licenses.get("policy", {}).get("allowed", []))
        bundle = json.loads(args.bundle_manifest.read_text(encoding="utf-8"))
        for asset in bundle.get("assets", []):
            if asset.get("license") not in allowed:
                errors.append("L402")
            path = ROOT / asset.get("path", "")
            if not path.is_file():
                errors.append("L502")
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != asset.get("sha256"):
                errors.append("L503")

    approval_ok = False
    if args.approval.is_file():
        approval_doc = json.loads(args.approval.read_text(encoding="utf-8"))
        approval_ok = any(
            record.get("episodeId") == args.episode_id
            and record.get("approved_by_owner") is True
            and record.get("approvalId")
            and record.get("approvedAt")
            for record in approval_doc.get("records", [])
        )
    if not approval_ok:
        errors.append("L601")

    unique_errors = sorted(set(errors))
    state = "PASS" if not unique_errors else "FAIL"
    print(f"LAUNCH_GATE_{state} checks=6 reasons={len(unique_errors)}")
    for code in unique_errors:
        print(f"LAUNCH_GATE_REASON code={code}")
    return 0 if not unique_errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
