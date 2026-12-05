#!/usr/bin/env python3
"""Fetch and verify an exact GitHub Actions shard artifact before safe extraction."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

API = "https://api.github.com"
PRESERVED_SOURCE_RUN_ID = "47314717547"
PRESERVATION_RUN_ID = "47541386807"
PRESERVATION_RUN_SHA = "361363561ca0db1743507f1f8e4c4acfb1d27691"
PRESERVATION_BRANCH = "tmp/review-video-docs-20261204"
PRESERVATION_ARTIFACT_ID = 15941970200
PRESERVATION_ARTIFACT_NAME = "b-lesson-shards-preserved"
PRESERVATION_ARTIFACT_SIZE = 7558919
PRESERVATION_ARTIFACT_SHA256 = "51918dfe07ea0af51bf4a3b625255ed5041d83ba06345001dd65af68b96c90a8"
PRESERVATION_ARTIFACT_EXPIRES = "2027-03-05T16:19:59Z"
PRESERVED_REQUEST_ID = "letter-b-lesson-20261204"

EXPECTED_IDS = {
    "shard-01": [f"chunk-{index:02d}" for index in range(1, 8)],
    "shard-02": [f"chunk-{index:02d}" for index in range(8, 15)],
    "shard-03": [f"chunk-{index:02d}" for index in range(15, 21)],
}
EXPECTED_COMPLETED_IDS = [
    *(f"chunk-{index:02d}" for index in range(1, 8)),
    *(f"chunk-{index:02d}" for index in range(15, 21)),
]


class NoAuthRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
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
    with opener.open(request, timeout=180) as response:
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
            file_type = (entry.external_attr >> 16) & 0o170000
            if (
                not name or "\\" in name or path.is_absolute()
                or any(part in ("", ".", "..") for part in path.parts)
                or file_type == 0o120000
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


def verify_preservation_inventory(
    root: Path, source_run_id: str, request_id: str, shard: str
) -> Path:
    if source_run_id != PRESERVED_SOURCE_RUN_ID or request_id != PRESERVED_REQUEST_ID:
        raise ValueError("PRESERVATION_SOURCE_SCOPE_REJECT")
    if shard not in EXPECTED_IDS:
        raise ValueError("PRESERVATION_SHARD_ID_REJECT")
    manifest_path = root / "PRESERVATION.json"
    if not manifest_path.is_file():
        raise ValueError("PRESERVATION_MANIFEST_MISSING")
    preservation = json.loads(manifest_path.read_text(encoding="ascii"))
    if (
        preservation.get("schemaVersion") != 1
        or preservation.get("sourceRunId") != int(source_run_id)
        or preservation.get("requestId") != request_id
        or preservation.get("expectedChunkIdsByShard") != EXPECTED_IDS
        or preservation.get("archiveSha256AndSizesVerifiedByDownloader") is not True
        or preservation.get("mediaSha256AndSizesVerified") is not True
        or preservation.get("referencesFileAndPcmFingerprintsVerified") is not True
        or preservation.get("weightsAndReferenceFingerprintsConsistentAcrossShards") is not True
        or preservation.get("sourceArtifactNames") != [
            f"episode-shard-{name}-47314717547" for name in EXPECTED_IDS
        ]
    ):
        raise ValueError("PRESERVATION_MANIFEST_IDENTITY_REJECT")
    completed = preservation.get("completedChunkIds")
    if completed != EXPECTED_COMPLETED_IDS:
        raise ValueError("PRESERVATION_COMPLETED_CHUNK_SET_REJECT")

    records = preservation.get("files")
    if not isinstance(records, list) or len(records) != preservation.get("fileCount"):
        raise ValueError("PRESERVATION_FILE_INVENTORY_REJECT")
    seen: set[str] = set()
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("PRESERVATION_FILE_ROW_REJECT")
        raw = item.get("path")
        digest = item.get("sha256")
        size = item.get("sizeBytes")
        relative = PurePosixPath(str(raw or ""))
        if (
            not raw or "\\" in raw or relative.is_absolute()
            or any(part in ("", ".", "..") for part in relative.parts)
            or relative.parts[0] not in EXPECTED_IDS
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not isinstance(size, int) or isinstance(size, bool) or size < 0
        ):
            raise ValueError("PRESERVATION_FILE_ROW_REJECT")
        name = relative.as_posix()
        if name in seen:
            raise ValueError("PRESERVATION_DUPLICATE_FILE")
        seen.add(name)
        source = root.joinpath(*relative.parts)
        payload = source.read_bytes()
        if len(payload) != size or hashlib.sha256(payload).hexdigest() != digest:
            raise ValueError("PRESERVATION_FILE_FINGERPRINT_REJECT")

    actual: set[str] = set()
    for expected_shard in EXPECTED_IDS:
        folder = root / expected_shard
        if not (folder / "manifest.json").is_file():
            raise ValueError("PRESERVATION_SHARD_MANIFEST_MISSING")
        actual.update(
            path.relative_to(root).as_posix()
            for path in folder.rglob("*") if path.is_file()
        )
    if actual != seen:
        raise ValueError("PRESERVATION_FILE_SET_DIVERGENCE")
    return root / shard


def download_preserved_source(
    repository: str, token: str, source_run_id: str, request_id: str, shard: str,
    destination: Path,
) -> None:
    original = api_json(f"{API}/repos/{repository}/actions/runs/{source_run_id}", token)
    if (
        str(original.get("id")) != source_run_id
        or original.get("status") != "completed"
        or original.get("conclusion") != "failure"
        or original.get("path") != ".github/workflows/run-episode.yml"
        or original.get("head_sha") != "ae98f266a8615c2766fe362db637c5605866cac5"
        or original.get("head_branch") != "run/execute/retry-1/letter-b-lesson-20261204"
    ):
        raise ValueError("ORIGINAL_SOURCE_RUN_IDENTITY_REJECT")

    preservation_run = api_json(
        f"{API}/repos/{repository}/actions/runs/{PRESERVATION_RUN_ID}", token
    )
    if (
        str(preservation_run.get("id")) != PRESERVATION_RUN_ID
        or preservation_run.get("status") != "completed"
        or preservation_run.get("conclusion") != "success"
        or preservation_run.get("path") != ".github/workflows/_preserve-b-lesson-shards.yml"
        or preservation_run.get("head_branch") != PRESERVATION_BRANCH
        or preservation_run.get("head_sha") != PRESERVATION_RUN_SHA
        or preservation_run.get("run_attempt") != 1
    ):
        raise ValueError("PRESERVATION_RUN_IDENTITY_REJECT")

    listing = api_json(
        f"{API}/repos/{repository}/actions/runs/{PRESERVATION_RUN_ID}/artifacts?per_page=100",
        token,
    )
    matches = [
        item for item in listing.get("artifacts", [])
        if item.get("id") == PRESERVATION_ARTIFACT_ID
        and item.get("name") == PRESERVATION_ARTIFACT_NAME
    ]
    if len(matches) != 1:
        raise ValueError("PRESERVATION_ARTIFACT_CARDINALITY_REJECT")
    artifact = matches[0]
    if (
        artifact.get("expired") is not False
        or artifact.get("size_in_bytes") != PRESERVATION_ARTIFACT_SIZE
        or artifact.get("digest") != "sha256:" + PRESERVATION_ARTIFACT_SHA256
        or artifact.get("expires_at") != PRESERVATION_ARTIFACT_EXPIRES
    ):
        raise ValueError("PRESERVATION_ARTIFACT_METADATA_REJECT")

    archive = api_open(
        f"{API}/repos/{repository}/actions/artifacts/{PRESERVATION_ARTIFACT_ID}/zip",
        token,
    )
    if (
        len(archive) != PRESERVATION_ARTIFACT_SIZE
        or hashlib.sha256(archive).hexdigest() != PRESERVATION_ARTIFACT_SHA256
    ):
        raise ValueError("PRESERVATION_ARCHIVE_FINGERPRINT_REJECT")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("DESTINATION_NOT_EMPTY")

    with tempfile.TemporaryDirectory(prefix="arnob-preserved-shards-") as temp:
        root = Path(temp) / "archive"
        safe_extract(archive, root)
        source = verify_preservation_inventory(root, source_run_id, request_id, shard)
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, destination, dirs_exist_ok=True)
    print(
        f"RESUME_PRESERVED_ARTIFACT_VERIFIED source_run_id={source_run_id} "
        f"preservation_run_id={PRESERVATION_RUN_ID} artifact_id={PRESERVATION_ARTIFACT_ID} "
        f"shard={shard} expires_at={PRESERVATION_ARTIFACT_EXPIRES} "
        f"archive_sha256={PRESERVATION_ARTIFACT_SHA256}"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--request-id", required=True)
    parser.add_argument(
        "--shard", choices=("shard-01", "shard-02", "shard-03"), required=True
    )
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()

    try:
        if not re.fullmatch(r"[0-9]{6,}", args.run_id):
            raise ValueError("RUN_ID_INVALID")
        token = os.environ.get("GH_TOKEN", "")
        if not token:
            raise ValueError("TOKEN_MISSING")
        if args.run_id == PRESERVED_SOURCE_RUN_ID:
            download_preserved_source(
                args.repository, token, args.run_id, args.request_id,
                args.shard, args.destination,
            )
            return 0

        run = api_json(f"{API}/repos/{args.repository}/actions/runs/{args.run_id}", token)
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
        matches = [item for item in listing.get("artifacts", []) if item.get("name") == expected_name]
        if len(matches) != 1:
            raise ValueError("ARTIFACT_CARDINALITY_REJECT")
        artifact = matches[0]
        if artifact.get("expired") is not False:
            raise ValueError("ARTIFACT_EXPIRED_REJECT")
        digest = artifact.get("digest", "")
        if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise ValueError("ARTIFACT_DIGEST_MISSING")
        artifact_id = artifact.get("id")
        if not isinstance(artifact_id, int):
            raise ValueError("ARTIFACT_ID_INVALID")
        payload = api_open(
            f"{API}/repos/{args.repository}/actions/artifacts/{artifact_id}/zip", token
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
            f"RESUME_ARTIFACT_VERIFIED run_id={args.run_id} shard={args.shard} "
            f"artifact_id={artifact_id} bytes={len(payload)} files={file_count} sha256={actual_digest}"
        )
        return 0
    except (
        OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
        urllib.error.URLError, zipfile.BadZipFile,
    ) as exc:
        code = re.sub(r"[^A-Za-z0-9_.:-]", "_", str(exc) or type(exc).__name__)[:96]
        print(f"RESUME_ARTIFACT_REJECT code={code}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
