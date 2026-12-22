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

# environment.py imports bpy at module level; stub it so the pure
# fallback logic is testable outside Blender.
import types as _types  # noqa: E402

sys.modules.setdefault("bpy", _types.ModuleType("bpy"))
import environment  # noqa: E402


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
    def test_render_fps_defaults_to_cue_track(self):
        # Proof 1 regression: 12 fps cues + no --fps must stay 12,
        # not the Proof 1.5 timeline default of 24.
        self.assertEqual(lipsync.resolve_render_fps(None, {"fps": 12}), 12)
        self.assertEqual(lipsync.resolve_render_fps(None, {"fps": 24}), 24)
        self.assertEqual(lipsync.resolve_render_fps(24, {"fps": 12}), 24)
        self.assertEqual(lipsync.resolve_render_fps(None, {}), 12)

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

    def test_bilabial_closure_is_held_for_mbp_cue(self):
        # "a-ba-a": wide open, bilabial closure (ب), wide open again.
        cues = [
            {"start": 0.0, "end": 0.5, "value": "D"},
            {"start": 0.5, "end": 0.9, "value": "A"},
            {"start": 0.9, "end": 1.4, "value": "D"},
        ]
        frames = lipsync.viseme_weights(cues, fps=24, duration=1.4)
        closure = frames[12:22]  # frame centres inside 0.5-0.9 s
        self.assertTrue(closure)
        for frame in closure:
            self.assertGreater(frame["MBP"], 0.9)
            self.assertLess(frame["A"], 0.1)
            self.assertLess(frame["E"], 0.1)
        # Anticipation: lips already start closing before the cue starts.
        self.assertGreater(frames[11]["MBP"], 0.3)
        self.assertGreater(frames[11]["MBP"], frames[9]["MBP"])

    def test_coarticulation_blends_neighbouring_shapes(self):
        # Wide open (ا) into rounded (و): no hard cut at the boundary.
        cues = [
            {"start": 0.0, "end": 0.6, "value": "D"},
            {"start": 0.6, "end": 1.2, "value": "F"},
        ]
        frames = lipsync.viseme_weights(cues, fps=24, duration=1.2)
        before = frames[13]  # last frame centred before 0.6 s
        after = frames[15]  # first frames centred after 0.6 s
        # Anticipation: rounding starts while still mostly wide open.
        self.assertGreater(before["U"], 0.08)
        self.assertGreater(before["A"], 0.3)
        # Carry-over: rounded shape dominates but the previous wide
        # shape has not vanished in a single frame.
        self.assertGreater(after["U"], 0.7)
        self.assertGreater(after["A"], 0.03)
        self.assertLess(after["A"], before["A"])

    def test_rounded_u_and_wide_ae_are_held(self):
        cues = [
            {"start": 0.0, "end": 0.5, "value": "D"},
            {"start": 0.5, "end": 1.0, "value": "F"},
        ]
        frames = lipsync.viseme_weights(cues, fps=24, duration=1.0)
        wide = frames[6]  # inside the D (alif-like) cue
        self.assertGreater(wide["A"], 0.85)
        self.assertGreater(wide["E"], 0.2)
        rounded = frames[18]  # inside the F (waw-like) cue
        self.assertGreater(rounded["U"], 0.85)
        self.assertLess(rounded["A"], 0.25)
        self.assertLess(rounded["MBP"], 0.1)

    def test_saccade_and_emphasis_tracks_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "voice.wav"
            write_wav(wav)
            track = lipsync.build_cue_track(wav, fps=12, duration=5.0, rhubarb_json_text=None)
        # Proof 1 keys are untouched; the new tracks match frame count.
        self.assertEqual(track["fps"], 12)
        self.assertEqual(len(track["blink"]), track["frameCount"])
        self.assertEqual(len(track["saccade"]), track["frameCount"])
        self.assertEqual(len(track["emphasis"]), track["frameCount"])
        for offset in track["saccade"]:
            self.assertLessEqual(abs(offset["x"]), 0.45)
            self.assertLessEqual(abs(offset["y"]), 0.3)
        self.assertTrue(all(0.0 <= value <= 1.0 for value in track["emphasis"]))
        self.assertGreater(max(track["emphasis"]), 0.3)

    def test_saccade_has_quick_jumps_and_drift(self):
        track = lipsync.saccade_track(10.0, 24)
        deltas = [
            abs(track[index]["x"] - track[index - 1]["x"])
            for index in range(1, len(track))
        ]
        # Some frame-to-frame steps are real jumps, most are near-still
        # fixation/drift -- eyes step, they do not glide constantly.
        self.assertGreater(max(deltas), 0.04)
        self.assertGreater(sum(1 for delta in deltas if delta < 0.01), len(deltas) // 2)
        self.assertGreater(len({offset["x"] for offset in track}), 20)

    def test_emphasis_peaks_on_envelope_peaks(self):
        envelope = [0.0, 0.0, 0.2, 0.9, 1.0, 0.9, 0.2, 0.0, 0.0]
        emphasis = lipsync.emphasis_track(envelope, fps=12)
        self.assertEqual(len(emphasis), len(envelope))
        peak = max(range(len(emphasis)), key=lambda index: emphasis[index])
        self.assertIn(peak, (3, 4, 5))
        self.assertGreater(emphasis[peak], 0.6)
        self.assertLess(emphasis[0], 0.1)
        self.assertLess(emphasis[-1], 0.1)
        self.assertEqual(lipsync.emphasis_track([0.0] * 12, fps=12), [0.0] * 12)

    def test_blink_variety_lengths_and_double_blinks(self):
        events = lipsync.blink_events(60.0, 24)
        self.assertGreater(len(events), 10)
        lengths = {event["lengthSeconds"] for event in events}
        self.assertGreater(len(lengths), 5)  # varied, not one fixed length
        self.assertTrue(any(event["double"] for event in events))
        amplitudes = {event["amplitude"] for event in events}
        self.assertGreater(len(amplitudes), 5)
        blink = lipsync.blink_schedule(60.0, 24)
        self.assertEqual(len(blink), 60 * 24)
        self.assertTrue(all(0.0 <= value <= 1.0 for value in blink))
        self.assertGreater(max(blink), 0.8)

    def test_render_survives_missing_openimagedenoise(self):
        # Regression (PR #96): the apt Blender build compiles
        # OpenImageDenoise out; assigning the denoiser succeeds and the
        # failure only surfaces at render time, and Blender swallows
        # script exceptions (exit 0), so the render step stayed green
        # with zero frames and assemble failed with ffmpeg code=254.
        root = Path(__file__).resolve().parents[1] / "scripts/studio/arnob3d"
        blender = (root / "zaatar_blender.py").read_text(encoding="utf-8")
        self.assertIn("ARNOB3D_RENDER_FALLBACK", blender)
        self.assertIn("os._exit(1)", blender)
        self.assertIn("render wrote no file for frames", blender)
        for name in ("assemble_proof1.mjs", "assemble_proof15.mjs"):
            assemble = (root / name).read_text(encoding="utf-8")
            self.assertIn("no frame_####.png sequence", assemble)
            self.assertIn("reason=${detail}", assemble)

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


class ApplyGradeFallbackTests(unittest.TestCase):
    def test_missing_node_tree_falls_back_without_raising(self):
        # apt Blender 4.0.2 (Proof 1 workflow) has no compositor:
        # scene.node_tree raises AttributeError. apply_grade must
        # report applied=False instead of crashing the render.
        class AptScene:
            use_nodes = False
            # no node_tree attribute at all

        result = environment.apply_grade(AptScene())
        self.assertFalse(result["applied"])
        self.assertEqual(result["nodes"], [])
        self.assertFalse(result["vignette"])

    def test_none_node_tree_falls_back_without_raising(self):
        class NoneTreeScene:
            use_nodes = True
            node_tree = None

        scene = NoneTreeScene()
        result = environment.apply_grade(scene)
        self.assertFalse(result["applied"])
        self.assertFalse(scene.use_nodes)
