"""Vertical 9:16 layout plan for daily shorts (1080x1920).

Pure layout math, no rendering: the current renderer is 16:9 only, so this
module defines the safe zones a future vertical renderer must honor and
validates a short plan against them. No network, no upload.
"""

from __future__ import annotations

WIDTH, HEIGHT = 1080, 1920
# YouTube Shorts UI overlays: keep text/characters inside the safe box.
SAFE = {"x": 60, "y": 220, "width": 900, "height": 1400}
TITLE_ZONE = {"x": 60, "y": 220, "width": 900, "height": 260}
CHARACTER_ZONE = {"x": 90, "y": 560, "width": 900, "height": 900}
CAPTION_ZONE = {"x": 60, "y": 1500, "width": 900, "height": 220}
MAX_DURATION_SECONDS = 60


def _inside(zone: dict, box: dict) -> bool:
    return (
        box["x"] >= zone["x"]
        and box["y"] >= zone["y"]
        and box["x"] + box["width"] <= zone["x"] + zone["width"]
        and box["y"] + box["height"] <= zone["y"] + zone["height"]
    )


def plan_short(duration_seconds: float, scenes: list[dict]) -> dict:
    if duration_seconds <= 0 or duration_seconds > MAX_DURATION_SECONDS:
        raise ValueError(f"short duration must be 1..{MAX_DURATION_SECONDS}s")
    if not scenes:
        raise ValueError("short needs at least one scene")
    total = sum(float(s.get("durationSeconds", 0)) for s in scenes)
    if abs(total - duration_seconds) > 0.5:
        raise ValueError("scene durations must add up to the short duration")
    return {
        "format": "9:16",
        "width": WIDTH,
        "height": HEIGHT,
        "durationSeconds": duration_seconds,
        "safeZone": SAFE,
        "titleZone": TITLE_ZONE,
        "characterZone": CHARACTER_ZONE,
        "captionZone": CAPTION_ZONE,
        "scenes": scenes,
        "externalUpload": False,
    }


def validate_box(box: dict) -> bool:
    return _inside(SAFE, box)
