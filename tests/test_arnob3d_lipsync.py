import json
import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "scripts" / "studio" / "arnob3d")
)
import lipsync  # noqa: E402


def write_wav(path: Path, seconds: float = 5.0, rate: int = 24000) -> None:
    frames = []
    for index in range(int(seconds * rate)):
        moment = index / rate
        value = 0.6 * math.sin(2 * math.pi * 220 * moment) if moment < 3.5 else 0.0
        frames.append(int(value * 32767))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(struct.pack(f"<{len(frames)}h", *frames))


class LipSyncTests(unittest.TestCase):
    def test_amplitude_opens_during_speech_and_rests_after(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "voice.wav"
            write_wav(wav)
            track = lipsync.build_cue_track(wav, fps=12, duration=5.0, rhubarb_json_text=None)
        self.assertEqual(track["frameCount"], 60)
        self.assertGreater(track["amplitude"][12]["A"], 0.5)
        self.assertLess(track["amplitude"][58]["A"], 0.1)
        self.assertIsNone(track["viseme"])

    def test_viseme_mapping_closes_lips_for_mbp(self):
        cues = json.dumps(
            {
                "mouthCues": [
                    {"start": 0.0, "end": 0.5, "value": "A"},
                    {"start": 0.5, "end": 1.0, "value": "D"},
                    {"start": 1.0, "end": 1.5, "value": "F"},
                    {"start": 1.5, "end": 5.0, "value": "X"},
                ]
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "voice.wav"
            write_wav(wav)
            track = lipsync.build_cue_track(wav, fps=12, duration=5.0, rhubarb_json_text=cues)
        self.assertGreater(track["viseme"][3]["MBP"], 0.7)
        self.assertGreater(track["viseme"][9]["A"], 0.7)
        self.assertGreater(track["viseme"][15]["U"], 0.7)
        self.assertLess(track["viseme"][58]["A"], 0.05)

    def test_unknown_rhubarb_shape_rejected(self):
        with self.assertRaises(ValueError):
            lipsync.parse_rhubarb_json(
                json.dumps({"mouthCues": [{"start": 0, "end": 1, "value": "Z"}]})
            )

    def test_empty_cues_rejected(self):
        with self.assertRaises(ValueError):
            lipsync.parse_rhubarb_json(json.dumps({"mouthCues": []}))

    def test_blink_schedule_has_blinks_and_bounds(self):
        blink = lipsync.blink_schedule(5.0, 12)
        self.assertEqual(len(blink), 60)
        self.assertTrue(all(0.0 <= value <= 1.0 for value in blink))
        self.assertGreater(max(blink), 0.8)

    def test_shots_cover_full_duration(self):
        shots = json.loads(
            (
                Path(__file__).resolve().parents[1]
                / "scripts/studio/arnob3d/shots.json"
            ).read_text(encoding="utf-8")
        )["shots"]
        self.assertEqual(shots[0]["start"], 0.0)
        self.assertEqual(shots[-1]["end"], 5.0)
        for previous, current in zip(shots, shots[1:]):
            self.assertAlmostEqual(previous["end"], current["start"], places=4)


if __name__ == "__main__":
    unittest.main()
