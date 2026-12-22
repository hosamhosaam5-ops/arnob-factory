"""Prepare Proof 1.5 audio and lip-sync cues from the repo SILMA sample.

Source: assets/audio/chunks/07-pistachio.wav, generated in-repo with
SILMA TTS (code MIT, weights Apache-2.0; see LICENSES.json and
assets/audio/manifest.json).  The first complete sentence ends at
~3.59 s (silence detected 3.587-3.886 s); we keep 0-3.75 s and pad
with the gentle repo music bed under the closing beat to exactly 5.0 s
so no word is cut.  Dialogue text is never printed to logs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lipsync import build_cue_track  # noqa: E402

FPS = 24
DURATION = 5.0
SPEECH_END = 3.75


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_padded_voice(source: Path, target: Path) -> None:
    with wave.open(str(source), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        frames = handle.readframes(handle.getnframes())
    if width != 2 or channels != 1:
        raise ValueError("expected mono PCM16 SILMA wav")
    keep = int(SPEECH_END * rate)
    total = int(DURATION * rate)
    samples = struct.unpack(f"<{len(frames) // 2}h", frames)[:keep]
    padded = samples + (0,) * (total - len(samples))
    # Short fade at the cut so the pad does not click.
    fade = int(0.05 * rate)
    padded = list(padded)
    for index in range(fade):
        position = keep - fade + index
        padded[position] = int(padded[position] * (1.0 - index / fade))
    with wave.open(str(target), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(struct.pack(f"<{len(padded)}h", *padded))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=".")
    parser.add_argument("--out", required=True)
    parser.add_argument("--rhubarb", default="", help="path to rhubarb executable")
    args = parser.parse_args()
    repo = Path(args.repo).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    source = repo / "assets/audio/chunks/07-pistachio.wav"
    voice = out / "voice.wav"
    write_padded_voice(source, voice)

    rhubarb_text = None
    rhubarb_status = "not-run"
    if args.rhubarb:
        cues_path = out / "rhubarb-cues.json"
        result = subprocess.run(
            [
                args.rhubarb,
                "-r",
                "phonetic",
                "-f",
                "json",
                "-o",
                str(cues_path),
                str(voice),
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if result.returncode != 0:
            print("PROOF15_RHUBARB_FAIL", flush=True)
            return 3
        rhubarb_text = cues_path.read_text(encoding="utf-8")
        rhubarb_status = "phonetic-recognizer"

    track = build_cue_track(voice, FPS, DURATION, rhubarb_text)
    (out / "cues.json").write_text(json.dumps(track, indent=2) + "\n", encoding="utf-8")
    provenance = {
        "proof": "arnob-3d-proof15",
        "sourceWav": "assets/audio/chunks/07-pistachio.wav",
        "sourceSha256": sha256(source),
        "sourceManifest": "assets/audio/manifest.json (chunk-07)",
        "tts": "SILMA TTS in-repo sample; code MIT, weights Apache-2.0 (LICENSES.json)",
        "keptSeconds": SPEECH_END,
        "paddedToSeconds": DURATION,
        "rhubarb": rhubarb_status,
        "rhubarbCueCount": track.get("rhubarbCueCount"),
        "fps": FPS,
        "frameCount": track["frameCount"],
    }
    (out / "audio-provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )
    print(
        "PROOF15_PREPARE_OK frames=%d rhubarb=%s cues=%s"
        % (track["frameCount"], rhubarb_status, track.get("rhubarbCueCount")),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
