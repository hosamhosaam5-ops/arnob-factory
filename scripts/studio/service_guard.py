from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def validate(workflows: list[Path], policy: dict) -> list[str]:
    allowed_actions = set(policy["allowedActions"])
    allowed_actions.update(policy.get("allowedLocalActions", []))
    allowed_runners = set(policy["allowedRunnerLabels"])
    blocked_tokens = policy.get("blockedTokens", [])
    errors: list[str] = []
    for workflow in workflows:
        source = workflow.read_text(encoding="utf-8")
        if re.search(r"(?m)^\s*schedule\s*:", source):
            errors.append("C001")
        uses_values = re.findall(r"(?m)^\s*uses:\s*([^\s#]+)", source)
        if any(value not in allowed_actions for value in uses_values):
            errors.append("C002")
        runners = re.findall(r"(?m)^\s*runs-on:\s*([^\s]+)", source)
        if any(runner not in allowed_runners for runner in runners):
            errors.append("C003")
        if any(token in source for token in blocked_tokens):
            errors.append("C004")
    return sorted(set(errors))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    policy_path = args.root / "studio" / "free-services.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    workflows = sorted((args.root / ".github" / "workflows").glob("*.yml"))
    errors = validate(workflows, policy)
    state = "PASS" if not errors else "FAIL"
    print(f"SERVICE_GUARD_{state} workflows={len(workflows)} reasons={len(errors)}")
    for code in errors:
        print(f"SERVICE_GUARD_REASON code={code}")
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
