# DevOps workflow guard

`scripts/studio/workflow_policy.py` checks every repository workflow against `studio/free-services.json` before the existing unit-test suite completes.

The static guard fails closed when a workflow:
- invokes an action or runner outside the explicit allowlist;
- omits an explicit permissions block or grants a write permission;
- defines a scheduled trigger; or
- contains Arabic-range characters in workflow source, protecting the ASCII-only workflow/log convention.

The guard is read-only. It does not dispatch workflows, change repository settings, contact external services, or modify any production input. Action references are compared exactly with the allowlist; an allowed version tag such as `actions/setup-python@v6` is not represented as a commit-SHA pin.
