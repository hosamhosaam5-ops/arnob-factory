#!/usr/bin/env python3
"""Fetch and verify an exact GitHub Actions shard artifact before safe extraction."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

API = "https://api.github.com"


class NoAuthRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: Any,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> Any:
        return urllib.request.Request(
            newurl,
            headers={
                "User-Agent": "arnob-shard-resume",
                "Accept": "application/octet-stream",
            },
        )


def api_open(url: str, token: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "arnob-shard-resume",
        },
    )
    opener = urllib.request.build_opener(NoAuthRedirect())
    with opener.open(request, timeout=120) as response:
        return response.read()


def api_json(url: str, token: str) -> dict[str, Any]:
    value = json.loads(api_open(url, token).decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("API_OBJECT_REQUIRED")
    return value


def safe_extract(payload: bytes, destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    extracted = 0
    seen: set[str] = set()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            name = entry.filename
            path = PurePosixPath(name)
            if (
                not name
                or "\\" in name
                or path.is_absolute()
                or any(part in ("", ".", "..") for part in path.parts)
            ):
                raise ValueError("ZIP_PATH_REJECT")
            normalized = path.as_posix()
            if normalized in seen:
                raise ValueError("ZIP_DUPLICATE_PATH")
            seen.add(normalized)
            target = destination.joinpath(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(entry))
            extracted += 1
    return extracted


def source_branch_matches(branch_name: Any, request_id: Any) -> bool:
    if not isinstance(branch_name, str) or not isinstance(request_id, str) or not request_id:
        return False
    pattern = rf"run/execute/(?:retry-[1-9][0-9]*/)?{re.escape(request_id)}"
    return re.fullmatch(pattern, branch_name) is not None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--request-id", required=True)
    parser.add_argument(
        "--shard",
        choices=("shard-01", "shard-02", "shard-03"),
        required=True,
    )
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()

    try:
        if not re.fullmatch(r"[0-9]{6,}", args.run_id):
            raise ValueError("RUN_ID_INVALID")
        token = os.environ.get("GH_TOKEN", "")
        if not token:
            raise ValueError("TOKEN_MISSING")

        run = api_json(
            f"{API}/repos/{args.repository}/actions/runs/{args.run_id}",
            token,
        )
        if (
            str(run.get("id")) != args.run_id
            or run.get("status") != "completed"
            or run.get("path") != ".github/workflows/run-episode.yml"
            or run.get("conclusion") != "failure"
            or not source_branch_matches(run.get("head_branch"), args.request_id)
        ):
            raise ValueError("SOURCE_RUN_IDENTITY_REJECT")

        listing = api_json(
            f"{API}/repos/{args.repository}/actions/runs/{args.run_id}/artifacts?per_page=100",
            token,
        )
        expected_name = f"episode-shard-{args.shard}-{args.run_id}"
        matches = [
            item
            for item in listing.get("artifacts", [])
            if item.get("name") == expected_name
        ]
        if len(matches) != 1:
            raise ValueError("ARTIFACT_CARDINALITY_REJECT")

        artifact = matches[0]
        if artifact.get("expired") is not False:
            raise ValueError("ARTIFACT_EXPIRED_REJECT")
        digest = artifact.get("digest", "")
        if not isinstance(digest, str) or not re.fullmatch(
            r"sha256:[0-9a-f]{64}", digest
        ):
            raise ValueError("ARTIFACT_DIGEST_MISSING")
        artifact_id = artifact.get("id")
        if not isinstance(artifact_id, int):
            raise ValueError("ARTIFACT_ID_INVALID")

        payload = api_open(
            f"{API}/repos/{args.repository}/actions/artifacts/{artifact_id}/zip",
            token,
        )
        actual_digest = hashlib.sha256(payload).hexdigest()
        if actual_digest != digest.split(":", 1)[1]:
            raise ValueError("ARTIFACT_ARCHIVE_SHA256_MISMATCH")
        if len(payload) != artifact.get("size_in_bytes"):
            raise ValueError("ARTIFACT_ARCHIVE_SIZE_MISMATCH")
        if args.destination.exists() and any(args.destination.iterdir()):
            raise ValueError("DESTINATION_NOT_EMPTY")

        file_count = safe_extract(payload, args.destination)
        if not (args.destination / "manifest.json").is_file():
            raise ValueError("SHARD_MANIFEST_MISSING")
        print(
            f"RESUME_ARTIFACT_VERIFIED run_id={args.run_id} "
            f"shard={args.shard} artifact_id={artifact_id} "
            f"bytes={len(payload)} files={file_count} sha256={actual_digest}"
        )
        return 0
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        json.JSONDecodeError,
        urllib.error.URLError,
        zipfile.BadZipFile,
    ) as exc:
        code = re.sub(
            r"[^A-Za-z0-9_.:-]", "_", str(exc) or type(exc).__name__
        )[:96]
        print(f"RESUME_ARTIFACT_REJECT code={code}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
