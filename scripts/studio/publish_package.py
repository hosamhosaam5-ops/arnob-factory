#!/usr/bin/env python3
"""Build a local, owner-review-only publish package from rendered episode evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_ROOT = ROOT / "scripts"
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

REPOSITORY_URL = "https://github.com/hosamhosaam5-ops/arnob-factory"
AUDIENCE_URL = "https://support.google.com/youtube/answer/9527654"
AI_DISCLOSURE_URL = "https://support.google.com/youtube/answer/14328491"
HOW_MADE_URL = "https://support.google.com/youtube/answer/15447836"
READ_DATE = "2026-12-01"
BANNED_BRANDS = (
    "disney", "pixar", "ghibli", "netflix", "marvel", "mickey",
    "doraemon", "barbie", "pokemon", "peppa pig",
)
UNSUPPORTED_CLAIMS = (
    "guaranteed", "100%", "scientifically proven", "official", "best ever",
    "مضمون", "الأفضل", "الأول عالمياً", "معتمد رسمياً", "نتيجة مضمونة",
)


class PublishPackageError(ValueError):
    def __init__(self, code: str, **metrics: float | int | str) -> None:
        super().__init__(code)
        self.code = code
        self.metrics = metrics


EPISODE_DURATION_RANGES = {
    "mini": (30.0, 120.0),
    "full": (240.0, 420.0),
}


def validate_episode_durations(
    episode_type: str,
    video_seconds: float,
    audio_seconds: float,
    *,
    expected_video_seconds: float | None = None,
) -> float:
    bounds = EPISODE_DURATION_RANGES.get(episode_type)
    if bounds is None:
        raise PublishPackageError("P201")
    minimum, maximum = bounds
    if not minimum <= video_seconds <= maximum:
        raise PublishPackageError(
            "P206", video_seconds=video_seconds,
            minimum_seconds=minimum, maximum_seconds=maximum,
        )
    delta = abs(video_seconds - audio_seconds)
    if delta > 0.15:
        raise PublishPackageError(
            "P207", video_seconds=video_seconds,
            audio_seconds=audio_seconds, delta_seconds=delta,
            tolerance_seconds=0.15,
        )
    if expected_video_seconds is not None and abs(video_seconds - expected_video_seconds) > 0.001:
        raise PublishPackageError(
            "P208", video_seconds=video_seconds,
            request_measured_seconds=expected_video_seconds,
            tolerance_seconds=0.001,
        )
    return delta

def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON_OBJECT_REQUIRED")
    return value


def validate_metadata(metadata: dict[str, Any]) -> list[str]:
    errors = []
    title = metadata.get("title")
    description = metadata.get("description")
    tags = metadata.get("tags")
    if not isinstance(title, str) or not 3 <= len(title) <= 100:
        errors.append("P101")
    if not isinstance(description, str) or not 10 <= len(description) <= 5000:
        errors.append("P102")
    if not isinstance(tags, list) or not 1 <= len(tags) <= 30:
        errors.append("P103")
    elif any(not isinstance(tag, str) or not 1 <= len(tag) <= 40 for tag in tags):
        errors.append("P104")
    text = " ".join(value for value in (title, description) if isinstance(value, str)).casefold()
    if any(brand in text for brand in BANNED_BRANDS):
        errors.append("P105")
    if any(claim.casefold() in text for claim in UNSUPPORTED_CLAIMS):
        errors.append("P106")
    return errors


def srt_time(seconds: float) -> str:
    milliseconds = int(round(seconds * 1000))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    whole_seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{milliseconds:03d}"


def build_srt(scenes: list[dict[str, Any]]) -> str:
    rows = []
    for index, scene in enumerate(scenes, start=1):
        start = float(scene["startSeconds"])
        end = float(scene["endSeconds"])
        text = scene.get("text")
        previous_end = float(scenes[index - 2]["endSeconds"]) if index > 1 else 0.0
        if not (0 <= start < end) or not isinstance(text, str) or not text.strip():
            raise ValueError("P201")
        if index == 1 and abs(start) > 0.001:
            raise ValueError("P202")
        if index > 1 and start < previous_end - 0.001:
            raise ValueError("P203")
        rows.append(f"{index}\n{srt_time(start)} --> {srt_time(end)}\n{text.strip()}")
    if not rows:
        raise ValueError("P204")
    return "\n\n".join(rows) + "\n"


def resolve_licenses(license_file: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    data = read_json(license_file)
    entries = data.get("entries", [])
    required_names = {
        "ARNOB authored Python/JavaScript/SVG source",
        "SILMA TTS source code",
        "SILMA model weights",
        "Vocos model weights",
        "Noto Arabic font family",
        "whisper.cpp source",
        "whisper.cpp multilingual Tiny model",
    }
    selected = [item for item in entries if item.get("name") in required_names]
    by_name = {item.get("name"): item for item in selected}
    errors = []
    for name in sorted(required_names):
        item = by_name.get(name)
        if item is None or item.get("allowed") is not True:
            errors.append({"code": "P301", "asset": name})
    licenses = []
    attributions = []
    toolchain = []
    for item in entries:
        if item.get("name") not in {
            "FFmpeg system binary", "librsvg / rsvg-convert", "Pillow", "eSpeak NG"
        }:
            continue
        source = item.get("source")
        toolchain.append({
            "name": str(item.get("name")),
            "license": str(item.get("license")),
            "sourceUrl": source if isinstance(source, str) and source.startswith("https://") else REPOSITORY_URL,
            "separateExecutable": item.get("name") in {"FFmpeg system binary", "librsvg / rsvg-convert", "eSpeak NG"},
            "readDate": item.get("readDate", READ_DATE),
        })
    for item in selected:
        source = item.get("source")
        if not isinstance(source, str) or not source.startswith("https://"):
            source = REPOSITORY_URL
        row = {
            "asset": str(item.get("name", "unknown")),
            "license": str(item.get("license", "unknown")),
            "sourceUrl": source,
            "author": item.get("author"),
            "readDate": item.get("readDate", READ_DATE),
            "separateExecutable": item.get("license") in {"LGPL-2.1-or-later", "GPL-3.0-or-later"},
        }
        licenses.append({key: value for key, value in row.items() if value is not None})
        if item.get("license") in {"CC-BY-3.0", "CC-BY-4.0"}:
            attributions.append({
                "asset": item.get("name"),
                "author": item.get("author", "unknown"),
                "license": item.get("license"),
                "sourceUrl": source,
                "licenseUrl": item.get("licenseUrl", ""),
            })
    return licenses, attributions + errors, toolchain


def build_chapters(script: dict[str, Any], scenes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Create ordered, >=10-second chapter starts; retain an initial zero timestamp."""
    segments = script.get("segments", [])
    stage_titles = {
        "listen": "Listen",
        "distinguish": "Explore",
        "pronounce": "Practice",
        "compose": "Review",
    }
    chapters = []
    last_start = -100.0
    for index, scene in enumerate(scenes):
        start = max(0, int(float(scene["startSeconds"])))
        if not chapters or start - last_start >= 10:
            stage = segments[index].get("learningStage", "compose") if index < len(segments) else "compose"
            chapters.append({
                "startSeconds": start,
                "title": f"{stage_titles.get(stage, 'Activity')} {len(chapters) + 1:02d}",
            })
            last_start = start
    if chapters and chapters[0]["startSeconds"] != 0:
        raise ValueError("P205")
    return chapters


def acknowledgment_rows() -> list[dict[str, str]]:
    return [
        {
            "topic": "audience-classification",
            "url": AUDIENCE_URL,
            "readDate": READ_DATE,
            "decision": "owner-review-required",
            "summary": "Creators must set the audience for existing and future videos. Content made for children must be designated Made for Kids; the owner selects the setting in YouTube Studio.",
            "reasonCode": "YOUTUBE_AUDIENCE_SELECTION_REQUIRED",
        },
        {
            "topic": "synthetic-content-disclosure",
            "url": AI_DISCLOSURE_URL,
            "readDate": READ_DATE,
            "decision": "owner-review-required",
            "summary": "Disclosure is required for AI-generated or meaningfully altered content that appears realistic. Non-realistic animation and minor production assistance are listed as examples that do not require this disclosure by themselves.",
            "reasonCode": "YOUTUBE_AI_DISCLOSURE_OWNER_REVIEW",
        },
        {
            "topic": "how-content-was-made",
            "url": HOW_MADE_URL,
            "readDate": READ_DATE,
            "decision": "owner-review-required",
            "summary": "The Made with AI information may originate from creator disclosure, YouTube generative AI tools, or valid Content Credentials.",
            "reasonCode": "YOUTUBE_CONTENT_ORIGIN_LABEL_REVIEW",
        },
    ]


def ffprobe_duration(path: Path) -> tuple[float, int, int]:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_type,width,height,duration:format=duration",
            "-of", "json", str(path),
        ],
        check=True, capture_output=True, text=True, timeout=60,
    )
    data = json.loads(result.stdout)
    video = next(item for item in data["streams"] if item.get("codec_type") == "video")
    duration = float(video.get("duration") or data["format"]["duration"])
    return duration, int(video["width"]), int(video["height"])

def ffprobe_audio_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_type,duration:format=duration",
            "-of", "json", str(path),
        ],
        check=True, capture_output=True, text=True, timeout=60,
    )
    data = json.loads(result.stdout)
    audio = next(item for item in data["streams"] if item.get("codec_type") == "audio")
    duration = float(audio.get("duration") or data["format"]["duration"])
    if duration <= 0:
        raise PublishPackageError("P209")
    return duration


def make_thumbnail(render_dir: Path, output_path: Path) -> None:
    from PIL import Image, ImageOps

    candidates = sorted((render_dir / "preview-scenes").glob("scene-*.png"))
    if not candidates:
        raise ValueError("P401")
    with Image.open(candidates[0]) as image:
        source = image.convert("RGB")
        canvas = Image.new("RGB", (1280, 720), "#FFF5E6")
        fitted = ImageOps.contain(source, (1200, 660))
        canvas.paste(fitted, ((1280 - fitted.width) // 2, (720 - fitted.height) // 2))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output_path, format="JPEG", quality=92, optimize=False)


def dry_run(request_path: Path, script_path: Path, output_dir: Path) -> int:
    request = read_json(request_path)
    script = read_json(script_path)
    errors = validate_metadata(request.get("metadataDraft", {}))
    if request.get("approved_by_owner") is not False:
        errors.append("P501")
    if request.get("externalUpload") is not False or request.get("spendLimitUsd") != 0:
        errors.append("P502")
    if request.get("format") != script.get("format"):
        errors.append("P503")
    try:
        planned = float(request.get("planningTargetDurationSeconds", request["targetDurationSeconds"]))
        if abs(planned - float(script["targetDurationSeconds"])) > 0.25:
            errors.append("P504")
    except (TypeError, ValueError, KeyError):
        errors.append("P505")
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "schemaVersion": 1,
        "episodeId": request.get("episodeId"),
        "requestSha256": sha256_file(request_path),
        "scriptSha256": sha256_file(script_path),
        "metadataChecks": "pass" if not validate_metadata(request.get("metadataDraft", {})) else "fail",
        "video": "not-rendered-in-dry-run",
        "subtitle": "timing-not-available-in-dry-run",
        "thumbnail": "not-generated-in-dry-run",
        "passed": not errors,
        "status": "pass" if not errors else "fail",
        "reasonCodes": sorted(set(errors)),
        "externalUpload": False,
        "approved_by_owner": False,
    }
    (output_dir / "publish-dry-run.json").write_text(
        json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
    )
    print(
        f"PUBLISH_PACKAGE_DRY_RUN_{report['status'].upper()} "
        f"episode={report['episodeId']} reasons={len(report['reasonCodes'])}"
    )
    for code in report["reasonCodes"]:
        print(f"PUBLISH_PACKAGE_REASON code={code}")
    return 0 if report["passed"] else 2


def build_package(
    request_path: Path,
    script_path: Path,
    render_report_path: Path,
    video_path: Path,
    audio_path: Path,
    output_dir: Path,
    license_file: Path,
) -> dict[str, Any]:
    from studio.validate_contracts import validate_document

    request = read_json(request_path)
    script = read_json(script_path)
    render_report = read_json(render_report_path)
    metadata = request.get("metadataDraft", {})
    if validate_metadata(metadata):
        raise PublishPackageError("P101")
    try:
        planned_duration = float(request.get("planningTargetDurationSeconds", script["targetDurationSeconds"]))
        script_duration = float(script["targetDurationSeconds"])
        measured_request_duration = float(request["targetDurationSeconds"])
    except (TypeError, ValueError, KeyError):
        raise PublishPackageError("P505")
    if abs(planned_duration - script_duration) > 0.25:
        raise PublishPackageError("P504")
    duration, width, height = ffprobe_duration(video_path)
    audio_duration = ffprobe_audio_duration(audio_path)
    episode_type = request.get("episodeType")
    validate_episode_durations(
        episode_type, duration, audio_duration,
        expected_video_seconds=measured_request_duration,
    )
    if request.get("format") == "16:9" and (width, height) != (1280, 720):
        raise PublishPackageError("P202")
    if request.get("format") == "9:16" and (width, height) != (1080, 1920):
        raise PublishPackageError("P202")
    duration_source = request.get("durationSource")
    if not isinstance(duration_source, dict) or duration_source.get("videoSha256") != sha256_file(video_path):
        raise PublishPackageError("P209")
    if render_report.get("status") not in {"rendered-awaiting-qa", "pass"}:
        raise PublishPackageError("P203")
    scenes = render_report.get("scenes", [])
    segments = script.get("segments", [])
    if len(scenes) != len(segments):
        raise PublishPackageError("P204")
    previous_end = 0.0
    for segment, scene in zip(segments, scenes):
        if scene.get("text") != segment.get("diacritizedText"):
            raise PublishPackageError("P205")
        start = float(scene["startSeconds"])
        end = float(scene["endSeconds"])
        if start < previous_end - 0.001 or not (start < end) or end > duration + 0.15:
            raise PublishPackageError("P205")
        previous_end = end
    srt = build_srt(scenes)
    output_dir.mkdir(parents=True, exist_ok=True)
    srt_path = output_dir / "subtitles-ar.srt"
    srt_path.write_text(srt, encoding="utf-8")
    thumbnail_path = output_dir / "thumbnail.jpg"
    make_thumbnail(render_report_path.parent, thumbnail_path)
    licenses, attribution_or_errors, toolchain = resolve_licenses(license_file)
    attribution_errors = [row for row in attribution_or_errors if row.get("code")]
    attributions = [row for row in attribution_or_errors if not row.get("code")]
    if attribution_errors:
        raise PublishPackageError("P301")
    run_auth = request.get("run_authorization", {})
    run_authorization = {
        "runAuthorized": True,
        "publishAuthorized": False,
        "runAuthorizationRef": run_auth.get("authorizationRef", ""),
    }
    if isinstance(run_auth.get("prNumber"), int):
        run_authorization["runAuthorizationPr"] = run_auth["prNumber"]
    package = {
        "schemaVersion": 1,
        "episodeId": request["episodeId"],
        "episodeType": episode_type,
        "durationBasis": "measured-render",
        "durationSource": {
            "runId": int(duration_source["runId"]),
            "artifactId": int(duration_source["artifactId"]),
            "artifactZipSha256": duration_source["artifactZipSha256"],
            "videoSha256": duration_source["videoSha256"],
        },
        "status": "ready-for-owner-review",
        "video": {
            "fileName": video_path.name,
            "sha256": sha256_file(video_path),
            "durationSeconds": duration,
            "format": request["format"],
            "width": width,
            "height": height,
        },
        "audio": {
            "fileName": audio_path.name,
            "sha256": sha256_file(audio_path),
            "durationSeconds": audio_duration,
            "format": "mp3",
        },
        "metadata": metadata,
        "chapters": build_chapters(script, scenes),
        "subtitles": {
            "fileName": srt_path.name,
            "sha256": sha256_file(srt_path),
            "language": "ar",
            "segmentCount": len(scenes),
        },
        "thumbnail": {
            "fileName": thumbnail_path.name,
            "sha256": sha256_file(thumbnail_path),
            "width": 1280,
            "height": 720,
        },
        "licenses": licenses,
        "attributions": attributions,
        "toolchain": toolchain,
        "platformAcknowledgments": acknowledgment_rows(),
        "audienceReview": "owner-review-required",
        "aiDisclosureReview": "owner-review-required",
        "ownerReviewStatus": "awaiting-owner",
        "approved_by_owner": False,
        "externalUpload": False,
        "runAuthorization": run_authorization,
    }
    failures = validate_document("publish-package", package)
    if failures:
        raise PublishPackageError("P303")
    package_path = output_dir / "publish-package.json"
    package_path.write_text(
        json.dumps(package, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
    )
    return package


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--render-report", type=Path)
    parser.add_argument("--video", type=Path)
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--licenses", type=Path, default=ROOT / "LICENSES.json")
    args = parser.parse_args()
    try:
        if args.dry_run:
            return dry_run(args.request, args.script, args.output_dir)
        if args.render_report is None or args.video is None or args.audio is None:
            raise PublishPackageError("P200")
        package = build_package(
            args.request, args.script, args.render_report, args.video, args.audio,
            args.output_dir, args.licenses,
        )
        print(
            f"PUBLISH_PACKAGE_READY episode={package['episodeId']} "
            f"chapters={len(package['chapters'])} subtitles={package['subtitles']['segmentCount']} "
            f"approved_by_owner=false external_upload=false"
        )
        return 0
    except PublishPackageError as exc:
        metrics = " ".join(
            f"{key}={value:.6f}" if isinstance(value, float) else f"{key}={value}"
            for key, value in sorted(exc.metrics.items())
        )
        print(f"PUBLISH_PACKAGE_FAIL code={exc.code}" + (f" {metrics}" if metrics else ""))
        return 2
    except subprocess.TimeoutExpired as exc:
        print(f"PUBLISH_PACKAGE_FAIL code=P906 timeout_seconds={int(exc.timeout or 0)}")
        return 2
    except subprocess.CalledProcessError as exc:
        print(f"PUBLISH_PACKAGE_FAIL code=P907 exit_code={int(exc.returncode)}")
        return 2
    except OSError:
        print("PUBLISH_PACKAGE_FAIL code=P901")
        return 2
    except json.JSONDecodeError as exc:
        print(f"PUBLISH_PACKAGE_FAIL code=P905 line={int(exc.lineno)} column={int(exc.colno)}")
        return 2
    except KeyError:
        print("PUBLISH_PACKAGE_FAIL code=P903")
        return 2
    except TypeError:
        print("PUBLISH_PACKAGE_FAIL code=P904")
        return 2
    except ValueError as exc:
        reason = str(exc)
        code = reason if len(reason) == 4 and reason.startswith("P") and reason[1:].isdigit() else "P902"
        print(f"PUBLISH_PACKAGE_FAIL code={code}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
