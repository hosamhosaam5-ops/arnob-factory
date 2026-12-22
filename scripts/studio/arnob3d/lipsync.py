"""Lip-sync cue generation for ARNOB 3D (Proof 1, upgraded in Proof 1.5).

Two approaches are implemented and compared honestly:

1. Viseme cues from Rhubarb Lip Sync (MIT licensed, run as a separate
   executable; its phonetic recognizer is language independent and is the
   documented choice for non-English recordings such as Arabic).
2. Amplitude-only jaw drive from the WAV RMS envelope.

Both produce the same per-frame weight format consumed by the Blender
scene script: weights for the shape keys ``A``, ``E``, ``O``, ``U`` and
``MBP`` (closed lips), each in [0, 1].  ``rest`` is implicit (all zero).

Proof 1.5 upgrades, all backward compatible with the Proof 1 track
format (same ``fps`` parameter and ``viseme`` / ``amplitude`` /
``envelope`` / ``blink`` keys; new keys are additive only):

* Co-articulation: neighbouring mouth shapes are blended with a short
  triangular kernel whose centre is shifted slightly into the future,
  so the mouth *anticipates* the next shape (lips start rounding for
  و /w/ or closing for ب/م before the cue boundary) and carries a
  trace of the previous shape across the boundary instead of cutting.
* Bilabial hold: frames inside a Rhubarb ``A`` cue (M/B/P -- Arabic
  ب/م) are pinned to a full ``MBP`` closure with the open shapes
  suppressed, so co-articulation smoothing can never leave the lips
  visibly parted during a "ba"/"ma" closure.  A short anticipation
  ramp starts the closure one or two frames early.
* Rounded ``U`` is held for Rhubarb ``F`` (puckered U/W -- Arabic
  و /w/ and ضمة/و ū), and a wide ``A``+``E`` is held for Rhubarb
  ``D`` (wide open -- Arabic فتحة/ا ā).
* Blink variety: varied blink lengths and amplitudes, an asymmetric
  close/open profile, and occasional double blinks.
* ``saccade`` track: per-frame small look offsets ``{"x", "y"}`` in
  [-1, 1] (in practice |x| <= ~0.4, |y| <= ~0.25) -- fixations held
  with a slow drift, separated by quick 1-2 frame jumps.
* ``emphasis`` track: per-frame float in [0, 1] marking envelope
  peaks / syllable onsets, for brow, head-nod or camera emphasis.

See ``docs/studio/ARABIC-VISEMES.md`` for the Arabic phoneme-to-viseme
mapping and the honest limits of Rhubarb's phonetic recognizer on
Arabic.
"""

from __future__ import annotations

import json
import math
import random
import struct
import wave
from pathlib import Path

VISEMES = ("A", "E", "O", "U", "MBP")


def resolve_render_fps(requested_fps: int | None, track: dict) -> int:
    """Render fps: explicit flag wins, else the cue track's own fps.

    Proof 1 cue tracks are 12 fps and its workflow passes no --fps;
    Proof 1.5 tracks are 24 fps. Defaulting to a hard-coded 24 broke
    Proof 1 (120 frames assembled at 12 fps = a 10 s clip failing QA).
    """
    if requested_fps:
        return int(requested_fps)
    fps = int(track.get("fps") or 12)
    if fps <= 0:
        raise ValueError(f"invalid cue track fps: {fps}")
    return fps

# Rhubarb mouth shapes (A-H, X) mapped onto our five shape keys.
# A = closed (M/B/P), B = slightly open teeth, C = open, D = wide open,
# E = slightly rounded, F = puckered (U/W), G = F/V teeth on lip,
# H = L tongue up, X = rest.
#
# Arabic reading of the shapes (see docs/studio/ARABIC-VISEMES.md):
# A ~ ب/م bilabial closure, D ~ فتحة/ا wide open, F ~ و/ضمة rounded,
# B/H ~ كسرة/ي spread, G ~ ف labiodental (teeth on lower lip, *not* a
# full bilabial closure, hence only a partial MBP weight).
RHUBARB_TO_VISEME = {
    "A": {"MBP": 1.0},
    "B": {"E": 0.6, "A": 0.15},
    "C": {"A": 0.7, "E": 0.45},
    "D": {"A": 1.0, "E": 0.35},
    "E": {"O": 0.85, "U": 0.25},
    "F": {"U": 1.0, "O": 0.15},
    "G": {"MBP": 0.45, "E": 0.35, "A": 0.1},
    "H": {"E": 0.65, "A": 0.3},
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


def _smooth_bidirectional(
    values: list[float], attack: float = 0.75, release: float = 0.5
) -> list[float]:
    """Zero-phase smoothing: average of forward and backward one-pole passes.

    A purely causal smoother lags the audio (the mouth arrives late);
    averaging both directions keeps transitions soft without the lag,
    which matters once co-articulation anticipation is added.
    """
    if not values:
        return []
    forward = smooth(values, attack=attack, release=release)
    backward = list(reversed(smooth(list(reversed(values)), attack=attack, release=release)))
    return [(a + b) / 2.0 for a, b in zip(forward, backward)]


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


def _cue_at(cues: list[dict], moment: float) -> str:
    for cue in cues:
        if float(cue["start"]) <= moment < float(cue["end"]):
            return cue["value"]
    return "X"


def viseme_weights(cues: list[dict], fps: int, duration: float) -> list[dict[str, float]]:
    """Sample Rhubarb cues per frame with co-articulation and shape holds.

    Pipeline: raw per-frame targets -> triangular co-articulation blend
    of neighbouring frames, shifted ~0.7 frame into the future for
    anticipation -> zero-phase smoothing -> articulation holds that
    smoothing must not undo (full bilabial closure for ``A``/ب/م,
    rounded ``U`` for ``F``/و, wide ``A``+``E`` for ``D``/ا), plus a
    short anticipation ramp into bilabial closures and rounded shapes.
    """
    frame_count = int(round(duration * fps))
    if frame_count <= 0:
        return []
    shapes = [_cue_at(cues, (frame + 0.5) / fps) for frame in range(frame_count)]
    columns: dict[str, list[float]] = {name: [0.0] * frame_count for name in VISEMES}
    for frame, shape in enumerate(shapes):
        for name, weight in RHUBARB_TO_VISEME[shape].items():
            columns[name][frame] = weight

    # Co-articulation: blend neighbouring frames over ~ +/-60 ms with a
    # triangular kernel centred slightly ahead of the current frame, so
    # the next shape starts forming before its cue boundary
    # (anticipation) while the previous shape still carries over.
    radius = max(1, int(round(0.06 * fps)))
    anticipation = 0.7  # frames the kernel centre leads the current frame
    blended: dict[str, list[float]] = {}
    for name in VISEMES:
        values = columns[name]
        out = []
        for frame in range(frame_count):
            total = 0.0
            weight_sum = 0.0
            for offset in range(-radius, radius + 1):
                index = min(frame_count - 1, max(0, frame + offset))
                weight = max(0.0, 1.0 - abs(offset - anticipation) / (radius + 1.0))
                total += values[index] * weight
                weight_sum += weight
            out.append(total / weight_sum if weight_sum else 0.0)
        blended[name] = _smooth_bidirectional(out, attack=0.8, release=0.55)

    frames: list[dict[str, float]] = [
        {name: blended[name][frame] for name in VISEMES} for frame in range(frame_count)
    ]

    # Articulation holds + anticipation ramps.  These run after
    # smoothing precisely so the blend cannot dilute a closure or a
    # rounded/wide target that the audience reads clearly.
    for frame, shape in enumerate(shapes):
        weights = frames[frame]
        if shape == "A":
            # Bilabial closure (ب/م, "ba"/"ma"): lips fully shut for the
            # whole cue; open shapes are suppressed, not blended in.
            weights["MBP"] = max(weights["MBP"], 0.97)
            for name in ("A", "E", "O", "U"):
                weights[name] = min(weights[name], 0.06)
            # Anticipation: start closing one or two frames early.
            for back, floor in ((1, 0.5), (2, 0.25)):
                if frame - back >= 0 and shapes[frame - back] != "A":
                    prev = frames[frame - back]
                    prev["MBP"] = max(prev["MBP"], floor)
                    for name in ("A", "E", "O", "U"):
                        prev[name] *= 1.0 - 0.5 * floor
        elif shape == "F":
            # Rounded/puckered (و /w/, ضمة ū): hold the round shape.
            weights["U"] = max(weights["U"], 0.92)
            weights["A"] = min(weights["A"], 0.25)
            weights["E"] = min(weights["E"], 0.2)
            weights["MBP"] = min(weights["MBP"], 0.1)
            if frame - 1 >= 0 and shapes[frame - 1] != "F":
                prev = frames[frame - 1]
                prev["U"] = max(prev["U"], 0.4)  # lips pre-round for و
                prev["A"] *= 0.7
                prev["E"] *= 0.8
        elif shape == "D":
            # Wide open (فتحة/ا ā): jaw open *and* corners spread.
            weights["A"] = max(weights["A"], 0.92)
            weights["E"] = max(weights["E"], 0.3)
            weights["MBP"] = min(weights["MBP"], 0.1)
            weights["U"] = min(weights["U"], 0.2)

    return [
        {name: round(min(1.0, max(0.0, frames[frame][name])), 4) for name in VISEMES}
        for frame in range(frame_count)
    ]


def blink_events(duration: float, fps: int, seed: int = 7) -> list[dict]:
    """Blink events with varied length/amplitude and occasional doubles.

    Each event is ``{"start", "lengthSeconds", "amplitude", "double"}``
    where ``double`` marks the second blink of a double-blink pair.
    Exposed separately from :func:`blink_schedule` so variety is
    testable and a consumer can sync other motion to blink onsets.
    """
    rng = random.Random(seed)
    events: list[dict] = []
    moment = rng.uniform(0.6, 1.4)
    while moment < duration - 0.3:
        length = rng.uniform(0.14, 0.32)  # varied: quick flutter to slow blink
        events.append(
            {
                "start": round(moment, 4),
                "lengthSeconds": round(length, 4),
                "amplitude": round(rng.uniform(0.85, 1.0), 4),
                "double": False,
            }
        )
        if rng.random() < 0.25:
            # Occasional double blink: a second, usually shorter blink
            # shortly after the first one finishes.
            second = moment + length + rng.uniform(0.08, 0.22)
            second_length = rng.uniform(0.12, 0.24)
            if second + second_length < duration - 0.1:
                events.append(
                    {
                        "start": round(second, 4),
                        "lengthSeconds": round(second_length, 4),
                        "amplitude": round(rng.uniform(0.8, 1.0), 4),
                        "double": True,
                    }
                )
                moment = second + second_length
        moment += rng.uniform(1.8, 5.0)
    return events


def blink_schedule(duration: float, fps: int, seed: int = 7) -> list[float]:
    """Per-frame blink weights in [0, 1] (Proof 1 format, varied blinks).

    Each blink closes fast and opens more slowly (peak at ~35% of its
    length) instead of a symmetric raised cosine, lengths vary per
    blink, and some blinks come as a quick double.
    """
    weights = [0.0] * int(round(duration * fps))
    for event in blink_events(duration, fps, seed=seed):
        length = max(2, int(round(event["lengthSeconds"] * fps)))
        start = int(round(event["start"] * fps))
        for offset in range(length):
            index = start + offset
            if 0 <= index < len(weights):
                # Sample at frame centres so even a 2-frame blink at
                # low fps still shows a near-closed frame.
                phase = (offset + 0.5) / length
                # Asymmetric profile: fast close, slower reopen.
                shaped = phase / 0.35 if phase < 0.35 else 1.0 - (phase - 0.35) / 0.65
                weights[index] = max(
                    weights[index], event["amplitude"] * math.sin(0.5 * math.pi * shaped)
                )
    return [round(min(1.0, value), 4) for value in weights]


def saccade_track(duration: float, fps: int, seed: int = 11) -> list[dict[str, float]]:
    """Per-frame look offsets ``{"x", "y"}``: fixations, jumps and drift.

    The gaze holds a fixation target for 0.4-1.6 s with a slow drift,
    then jumps to a new nearby target over 1-2 frames (a saccade --
    eyes move in steps, they do not glide).  Offsets are small and
    normalised: |x| <= ~0.4, |y| <= ~0.25, so a consumer can scale
    them onto eye rotation / pupil translation without the character
    looking away from the audience for long.
    """
    frame_count = int(round(duration * fps))
    if frame_count <= 0:
        return []
    rng = random.Random(seed)
    # Fixation targets: (start_frame, x, y).  Mostly near centre, with
    # occasional glances toward an off-screen friend / prop.
    targets: list[tuple[int, float, float]] = [(0, 0.0, 0.0)]
    frame = 0
    while frame < frame_count:
        frame += max(2, int(round(rng.uniform(0.4, 1.6) * fps)))
        if frame >= frame_count:
            break
        glance = rng.random() < 0.3
        x = rng.uniform(-0.38, 0.38) if glance else rng.uniform(-0.16, 0.16)
        y = rng.uniform(-0.2, 0.22) if glance else rng.uniform(-0.09, 0.11)
        targets.append((frame, x, y))

    jump = max(1, int(round(0.05 * fps)))  # saccade itself: ~1-2 frames
    track: list[dict[str, float]] = []
    for index in range(frame_count):
        # Current and previous fixation for this frame.
        current = targets[0]
        previous = targets[0]
        for target in targets:
            if target[0] <= index:
                previous, current = current, target
            else:
                break
        since_jump = index - current[0]
        if since_jump < jump and current is not previous:
            phase = (since_jump + 1) / (jump + 1)
            ease = phase * phase * (3.0 - 2.0 * phase)  # smoothstep
            x = previous[1] + (current[1] - previous[1]) * ease
            y = previous[2] + (current[2] - previous[2]) * ease
        else:
            x, y = current[1], current[2]
        # Slow drift while fixating (never perfectly still).
        moment = index / fps
        x += 0.02 * math.sin(2.0 * math.pi * 0.23 * moment + seed)
        y += 0.012 * math.sin(2.0 * math.pi * 0.31 * moment + seed * 1.7)
        track.append(
            {
                "x": round(min(1.0, max(-1.0, x)), 4),
                "y": round(min(1.0, max(-1.0, y)), 4),
            }
        )
    return track


def emphasis_track(envelope: list[float], fps: int) -> list[float]:
    """Per-frame emphasis in [0, 1] from envelope peaks and onsets.

    A bump is placed on each local envelope peak above a floor (a
    stressed syllable), scaled by how far the peak rises above the
    quiet baseline, and combined with a syllable-onset component
    (positive envelope slope).  Silence yields zeros; consumers can
    drive brow raise, a small head nod, or a camera push from it.
    """
    frame_count = len(envelope)
    if frame_count == 0:
        return []
    level = _smooth_bidirectional(list(envelope), attack=0.7, release=0.45)
    ordered = sorted(level)
    baseline = ordered[min(frame_count - 1, int(0.2 * frame_count))]
    span = max(1e-6, 1.0 - baseline)

    radius = max(1, int(round(0.12 * fps)))
    bump_half = max(1, int(round(0.14 * fps)))
    emphasis = [0.0] * frame_count
    for frame in range(frame_count):
        window = level[max(0, frame - radius) : frame + radius + 1]
        is_peak = level[frame] >= max(window) and level[frame] >= 0.35
        # First frame of a flat plateau only, so a held vowel does not
        # retrigger emphasis on every frame.
        if is_peak and frame > 0 and level[frame - 1] >= level[frame]:
            is_peak = False
        if is_peak:
            amplitude = min(1.0, (level[frame] - baseline) / span)
            for offset in range(-bump_half, bump_half + 1):
                index = frame + offset
                if 0 <= index < frame_count:
                    phase = offset / (bump_half + 1)
                    bump = amplitude * math.cos(0.5 * math.pi * phase) ** 2
                    emphasis[index] = max(emphasis[index], bump)
    # Onset component: emphasis also rises as a syllable attacks.
    for frame in range(1, frame_count):
        onset = max(0.0, level[frame] - level[frame - 1]) * 2.5
        emphasis[frame] = max(emphasis[frame], min(1.0, onset))
    return [round(min(1.0, max(0.0, value)), 4) for value in emphasis]


def build_cue_track(
    wav_path: str | Path,
    fps: int,
    duration: float,
    rhubarb_json_text: str | None,
    seed: int = 7,
) -> dict:
    """Build the full cue track consumed by the Blender scene script.

    Proof 1 keys (``fps``, ``durationSeconds``, ``frameCount``,
    ``envelope``, ``blink``, ``amplitude``, ``viseme``) are unchanged;
    Proof 1.5 adds ``saccade`` and ``emphasis`` tracks of the same
    frame length.  ``seed`` only varies blink/saccade randomness.
    """
    samples, rate = read_wav_mono(wav_path)
    envelope = rms_envelope(samples, rate, fps, duration)
    track: dict = {
        "fps": fps,
        "durationSeconds": duration,
        "frameCount": int(round(duration * fps)),
        "envelope": [round(value, 4) for value in envelope],
        "blink": blink_schedule(duration, fps, seed=seed),
        "amplitude": amplitude_weights(envelope),
        "viseme": None,
        "saccade": saccade_track(duration, fps, seed=seed + 4),
        "emphasis": emphasis_track(envelope, fps),
    }
    if rhubarb_json_text is not None:
        cues = parse_rhubarb_json(rhubarb_json_text)
        track["viseme"] = viseme_weights(cues, fps, duration)
        track["rhubarbCueCount"] = len(cues)
    return track
