#!/usr/bin/env python3
"""Deterministic script-to-shot-list, timing sheet and low-cost storyboard."""
from __future__ import annotations

import argparse
import csv
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.validate_script import validate_script_document  # noqa: E402
import render_character_episode as engine  # noqa: E402

FORMAT_SIZE = {"16:9": (1280, 720), "9:16": (1080, 1920)}
MAX_FLASHES_PER_SECOND = 3
FLASH_LUMA_DELTA = 0.20
FOREGROUND = "#29483B"
BACKGROUND = "#FFF8EA"
BACKGROUND_BY_STAGE = {
    "listen": "warm-garden-morning",
    "distinguish": "cream-word-card",
    "pronounce": "soft-closeup-garden",
    "compose": "sunlit-garden-story",
}
EXPRESSION = {
    "calm": "neutral",
    "happy": "smile",
    "curious": "curious",
    "surprised": "surprised",
    "thinking": "thinking",
    "encouraging": "encouraging",
}


def rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def luminance(color: tuple[int, int, int]) -> float:
    values = []
    for item in color:
        channel = item / 255
        values.append(
            channel / 12.92
            if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
        )
    return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2]


def contrast_ratio(
    foreground: str = FOREGROUND, background: str = BACKGROUND
) -> float:
    first, second = sorted(
        (luminance(rgb(foreground)), luminance(rgb(background))), reverse=True
    )
    return round((first + 0.05) / (second + 0.05), 3)


def max_flash_events_per_second(
    luma: list[float], fps: int, threshold: float = FLASH_LUMA_DELTA
) -> int:
    if fps < 1 or threshold <= 0:
        raise ValueError("fps and threshold must be positive")
    events = [
        index
        for index in range(1, len(luma))
        if abs(luma[index] - luma[index - 1]) >= threshold
    ]
    return max(
        (
            sum(start < event <= start + fps for event in events)
            for start in range(max(1, len(luma) - fps + 1))
        ),
        default=0,
    )


def is_flash_safe(luma: list[float], fps: int) -> bool:
    return max_flash_events_per_second(luma, fps) <= MAX_FLASHES_PER_SECOND


def build_shot_list(
    script: dict, audio_durations: dict[str, float] | None = None
) -> tuple[dict, list[dict]]:
    audio_durations = audio_durations or {}
    format_name = script.get("format", "16:9")
    if format_name not in FORMAT_SIZE:
        raise ValueError("unsupported format")

    width, height = FORMAT_SIZE[format_name]
    safe_area = (
        {"top": 0.12, "right": 0.08, "bottom": 0.18, "left": 0.08}
        if format_name == "9:16"
        else {"top": 0.06, "right": 0.06, "bottom": 0.12, "left": 0.06}
    )
    ratio = contrast_ratio()
    shots: list[dict] = []
    scenes: dict[str, dict] = {}
    timing: list[dict] = []
    cursor = 0.0

    for index, segment in enumerate(script["segments"]):
        segment_id = segment["segmentId"]
        duration = float(
            audio_durations.get(segment_id, segment["durationSeconds"])
        )
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("invalid segment timing")

        stage = segment.get("learningStage", "compose")
        scene_id = segment.get("sceneId", f"scene-{index // 6 + 1:02d}")
        if scene_id not in scenes:
            scene_number = len(scenes)
            transition = (
                "cut"
                if scene_number == 0
                else ("dissolve" if scene_number % 2 else "wipe-right")
            )
            scenes[scene_id] = {
                "sceneId": scene_id,
                "background": BACKGROUND_BY_STAGE.get(
                    stage, "warm-garden-morning"
                ),
                "transitionIn": transition,
                "shotIds": [],
            }

        shot_id = f"shot-{index + 1:03d}"
        shots.append(
            {
                "shotId": shot_id,
                "segmentId": segment_id,
                "durationSeconds": round(duration, 6),
                "scale": ("wide", "medium", "close-up")[index % 3],
                "camera": ("static", "slow-push", "pan-left", "pan-right")[
                    index % 4
                ],
                "speakerExpression": EXPRESSION[segment["emotion"]],
                "action": f"{segment['speakerId']} segment {index + 1}; stage {stage}",
                "background": BACKGROUND_BY_STAGE.get(
                    stage, "warm-garden-morning"
                ),
                "caption": segment["diacritizedText"],
                "captionContrastRatio": ratio,
                "safeArea": safe_area,
                "mouthSync": "rms-driven",
                "transition": scenes[scene_id]["transitionIn"],
                "learningStage": stage,
            }
        )
        scenes[scene_id]["shotIds"].append(shot_id)
        timing.append(
            {
                "segmentId": segment_id,
                "startSeconds": round(cursor, 6),
                "durationSeconds": round(duration, 6),
                "endSeconds": round(cursor + duration, 6),
                "source": (
                    "measured_wav"
                    if segment_id in audio_durations
                    else "estimated"
                ),
            }
        )
        render_pause = script.get("renderPauseSeconds")
        gap = (
            float(render_pause)
            if render_pause is not None and index < len(script["segments"]) - 1
            else float(segment.get("pauseAfterSeconds", 0))
        )
        cursor += duration + gap

    return (
        {
            "schemaVersion": 1,
            "episodeId": script["episodeId"],
            "format": format_name,
            "width": width,
            "height": height,
            "scenes": list(scenes.values()),
            "shots": shots,
        },
        timing,
    )


def probe_wav(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    value = float(result.stdout.strip())
    if not math.isfinite(value) or value <= 0:
        raise ValueError("invalid wav duration")
    return value


def audio_durations_for(
    script: dict, wav_dir: Path | None
) -> dict[str, float]:
    found = {}
    if wav_dir is None:
        return found
    for segment in script["segments"]:
        path = wav_dir / f"{segment['segmentId']}.wav"
        if path.is_file():
            found[segment["segmentId"]] = probe_wav(path)
    return found


def render_storyboard(
    script: dict, shot_list: dict, output_dir: Path
) -> list[dict]:
    from PIL import Image, ImageOps

    output_dir.mkdir(parents=True, exist_ok=True)
    count = len(script["segments"])
    indexes = sorted(
        set((0, (count - 1) // 3, (2 * (count - 1)) // 3, count - 1))
    )
    output = []

    for frame_number, index in enumerate(indexes, 1):
        segment = script["segments"][index]
        scene = {
            "speakerId": (
                "pistachio"
                if segment["speakerId"] == "fistak"
                else "hazelnut"
            ),
            "text": segment["diacritizedText"],
        }
        svg = engine.svg_frame(
            scene,
            index,
            float(index) * 2.5,
            0.25,
            include_text=True,
            local_time=0.5,
            scene_duration=2.5,
        )
        svg = svg.replace(
            "حِكَايَةُ الْبَذْرَةِ الصَّغِيرَةِ", "حَرْفُ الْبَاءِ"
        )
        svg_path = output_dir / f"frame-{frame_number:02d}.svg"
        png_path = output_dir / f"frame-{frame_number:02d}.png"
        svg_path.write_text(svg, encoding="utf-8")
        engine.rasterize(svg_path, png_path)

        if script.get("format") == "9:16":
            source = Image.open(png_path).convert("RGB")
            contained = ImageOps.contain(source, (960, 540))
            canvas = Image.new("RGB", (1080, 1920), rgb(BACKGROUND))
            canvas.paste(
                contained,
                ((1080 - contained.width) // 2, 640),
            )
            canvas.save(png_path, format="PNG", optimize=False)

        output.append(
            {
                "index": frame_number,
                "segmentIndex": index + 1,
                "file": png_path.name,
                "width": shot_list["width"],
                "height": shot_list["height"],
            }
        )
    return output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--wav-dir", type=Path)
    parser.add_argument("--no-storyboard", action="store_true")
    parser.add_argument(
        "--evidence-only-no-tts",
        action="store_true",
        help="Render planning from existing verified audio only; no TTS is "
        "invoked, so the spoken-token voice gate is not applied. Restricted "
        "to the letter-b lesson episode with preserved evidence.",
    )
    args = parser.parse_args()

    try:
        script = json.loads(args.script.read_text(encoding="utf-8"))
        if args.evidence_only_no_tts and script.get("episodeId") != "letter-b-lesson-20261204":
            print("DIRECTOR_FAIL errors=1 codes=EVIDENCE_ONLY_EPISODE_REJECT")
            return 2
        errors = validate_script_document(
            script, include_voice_gate=not args.evidence_only_no_tts
        )
        if errors:
            print(
                f"DIRECTOR_FAIL errors={len(errors)} codes={','.join(errors)}"
            )
            return 2

        measured = audio_durations_for(script, args.wav_dir)
        shot_list, timing = build_shot_list(script, measured)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "shot-list.json").write_text(
            json.dumps(shot_list, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        with (args.output_dir / "timing.csv").open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "segmentId",
                    "startSeconds",
                    "durationSeconds",
                    "endSeconds",
                    "source",
                ],
            )
            writer.writeheader()
            writer.writerows(timing)

        frames = (
            []
            if args.no_storyboard
            else render_storyboard(
                script, shot_list, args.output_dir / "storyboard"
            )
        )
        print(
            f"DIRECTOR_PASS shots={len(shot_list['shots'])} "
            f"scenes={len(shot_list['scenes'])} measured={len(measured)} "
            f"estimated={len(timing)-len(measured)} frames={len(frames)} "
            f"format={shot_list['format']} width={shot_list['width']} "
            f"height={shot_list['height']} contrast={contrast_ratio():.3f} "
            f"flash_limit={MAX_FLASHES_PER_SECOND}"
        )
        return 0
    except (OSError, ValueError, KeyError, TypeError):
        print("DIRECTOR_FAIL reason=invalid_input")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
