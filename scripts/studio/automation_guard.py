from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE_SUFFIXES = {".py", ".js", ".mjs", ".sh", ".yml", ".yaml"}


def violations(paths: list[Path]) -> list[str]:
    errors: list[str] = []
    for path in paths:
        source = path.read_text(encoding="utf-8")
        if path.suffix == ".py":
            try:
                tree = ast.parse(source)
            except SyntaxError:
                errors.append("A001")
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    for target in targets:
                        is_owner_field = (
                            isinstance(target, ast.Subscript)
                            and isinstance(target.slice, ast.Constant)
                            and target.slice.value == "approved_by_owner"
                        )
                        if is_owner_field:
                            errors.append("A002")
                if isinstance(node, ast.Dict):
                    for key, value in zip(node.keys, node.values):
                        is_status_key = (
                            isinstance(key, ast.Constant) and key.value == "status"
                        )
                        is_ready_value = (
                            isinstance(value, ast.Constant)
                            and value.value == "جاهزة للنشر"
                        )
                        if is_status_key and is_ready_value:
                            errors.append("A003")
        else:
            if re.search(
                r"approved_by_owner\s*(?:=|:)\s*(?:true|false|True|False)",
                source,
            ):
                errors.append("A004")
            if re.search(
                r"status\s*:\s*['\"]جاهزة للنشر['\"]",
                source,
            ):
                errors.append("A005")
    return sorted(set(errors))


def main() -> int:
    roots = [ROOT / "scripts", ROOT / ".github" / "workflows"]
    paths = [
        path
        for root in roots
        for path in root.rglob("*")
        if path.is_file() and path.suffix in CODE_SUFFIXES
    ]
    errors = violations(paths)
    state = "PASS" if not errors else "FAIL"
    print(f"AUTOMATION_GUARD_{state} files={len(paths)} reasons={len(errors)}")
    for code in errors:
        print(f"AUTOMATION_GUARD_REASON code={code}")
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
