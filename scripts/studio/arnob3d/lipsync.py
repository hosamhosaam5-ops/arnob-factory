"""Lip-sync cue generation for ARNOB 3D (Proof 1).

Two approaches are implemented and compared honestly:

1. Viseme cues from Rhubarb Lip Sync (MIT licensed, run as a separate
   executable; its phonetic recognizer is language independent and is the
   documented choice for non-English recordings such as Arabic).
2. Amplitude-only jaw drive from the WAV RMS envelope.

Both produce the same per-frame weight format consumed by the Blender
scene script: weights for the shape keys ``A``, ``E``, ``O``, ``U`` and
``MBP`` (closed lips), each in [0, 1].  ``rest`` is implicit (all zero).
"""

from __future__ import annotations

import json
import math
import random
import struct
import wave
from pathlib import Path

VISEMES = ("A", "E", "O", "U", "MBP")

# Rhubarb mouth shapes (A-H, X) mapped onto our five shape keys.
# A = closed (M/B/P), B = slightly open teeth, C = open, D = wide open,
# E = slightly rounded, F = puckered (U/W), G = F/V teeth on lip,
# H = L tongue up, X = rest.
RHUBARB_TO_VISEME = {
    "A": {"MBP": 1.0},
    "B": {"E": 0.55},
    "C": {"A": 0.65, "E": 0.25},
    "D": {"A": 1.0},
    "E": {"O": 0.8},
    "F": {"U": 1.0},
    "G": {"MBP": 0.55, "E": 0.3},
    "H": {"E": 0.7, "A": 0.2},
    "X": {},
}


def read_wav_mono(path: str | Path) -> tuple[list[float], int]:
    """Read a PCM16 WAV as mono floats in [-1, 1]."""
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    if width != 2:
        raise ValueError(f"expected PCM16 wav, got sample width {width}")
    samples = struct.unpack(f"<{len(frames) // 2}h", frames)
    mono: list[float] = []
    for index in range(0, len(samples), channels):
        chunk = samples[index : index + channels]
        mono.append(sum(chunk) / (len(chunk) * 32768.0))
    return mono, rate


def rms_envelope(samples: list[float], rate: int, fps: int, duration: float) -> list[float]:
    """Per-frame RMS amplitude, normalized against the 95th percentile."""
    frame_count = int(round(duration * fps))
    per_frame = rate / fps
    raw: list[float] = []
    for frame in range(frame_count):
        start = int(frame * per_frame)
        end = min(len(samples), int((frame + 1) * per_frame))
        window = samples[start:end]
        if not window:
            raw.append(0.0)
            continue
        raw.append(math.sqrt(sum(value * value for value in window) / len(window)))
    ordered = sorted(raw)
    reference = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))] if ordered else 0.0
    if reference <= 0:
        return [0.0] * frame_count
    return [min(1.0, value / reference) for value in raw]


def smooth(values: list[float], attack: float = 0.65, release: float = 0.35) -> list[float]:
    """One-pole smoothing with faster attack than release (mouth opens fast)."""
    out: list[float] = []
    current = 0.0
    for value in values:
        rate = attack if value > current else release
        current += (value - current) * rate
        out.append(current)
    return out


def amplitude_weights(envelope: list[float]) -> list[dict[str, float]]:
    """Amplitude-only approach: jaw openness follows loudness, no visemes."""
    opened = smooth([max(0.0, (value - 0.08) / 0.92) for value in envelope])
    frames = []
    for value in opened:
        frames.append(
            {
                "A": round(min(1.0, value * 1.15), 4),
                "E": round(value * 0.35, 4),
                "O": 0.0,
                "U": 0.0,
                "MBP": 0.0,
            }
        )
    return frames


def parse_rhubarb_json(text: str) -> list[dict]:
    data = json.loads(text)
    cues = data.get("mouthCues")
    if not isinstance(cues, list) or not cues:
        raise ValueError("rhubarb output has no mouthCues")
    for cue in cues:
        if cue.get("value") not in RHUBARB_TO_VISEME:
            raise ValueError(f"unknown rhubarb mouth shape {cue.get('value')!r}")
        if float(cue["end"]) < float(cue["start"]):
            raise ValueError("rhubarb cue ends before it starts")
    return cues


def viseme_weights(cues: list[dict], fps: int, duration: float) -> list[dict[str, float]]:
    """Sample Rhubarb cues per frame and smooth transitions between shapes."""
    frame_count = int(round(duration * fps))
    columns: dict[str, list[float]] = {name: [0.0] * frame_count for name in VISEMES}
    for frame in range(frame_count):
        moment = (frame + 0.5) / fps
        active: dict[str, float] = {}
        for cue in cues:
            if float(cue["start"]) <= moment < float(cue["end"]):
                active = RHUBARB_TO_VISEME[cue["value"]]
                break
        for name in VISEMES:
            columns[name][frame] = active.get(name, 0.0)
    smoothed = {name: smooth(values, attack=0.8, release=0.55) for name, values in columns.items()}
    return [
        {name: round(smoothed[name][frame], 4) for name in VISEMES}
        for frame in range(frame_count)
    ]


def blink_schedule(duration: float, fps: int, seed: int = 7) -> list[float]:
    """Random blinks every 2-5 s; each blink is a ~0.22 s raised cosine."""
    rng = random.Random(seed)
    weights = [0.0] * int(round(duration * fps))
    moment = rng.uniform(0.6, 1.4)
    while moment < duration - 0.3:
        length = max(2, int(round(0.22 * fps)))
        start = int(round(moment * fps))
        for offset in range(length):
            index = start + offset
            if 0 <= index < len(weights):
                phase = offset / max(1, length - 1)
                weights[index] = max(weights[index], math.sin(math.pi * phase))
        moment += rng.uniform(2.0, 5.0)
    return [round(value, 4) for value in weights]


def build_cue_track(
    wav_path: str | Path,
    fps: int,
    duration: float,
    rhubarb_json_text: str | None,
) -> dict:
    """Build the full cue track consumed by the Blender scene script."""
    samples, rate = read_wav_mono(wav_path)
    envelope = rms_envelope(samples, rate, fps, duration)
    track: dict = {
        "fps": fps,
        "durationSeconds": duration,
        "frameCount": int(round(duration * fps)),
        "envelope": [round(value, 4) for value in envelope],
        "blink": blink_schedule(duration, fps),
        "amplitude": amplitude_weights(envelope),
        "viseme": None,
    }
    if rhubarb_json_text is not None:
        cues = parse_rhubarb_json(rhubarb_json_text)
        track["viseme"] = viseme_weights(cues, fps, duration)
        track["rhubarbCueCount"] = len(cues)
    return track
