from __future__ import annotations
import math
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from scripts.studio import audio_engineer as audio

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "studio" / "audio_engineer.py"


def write_tone(path, duration, rate=24000):
    count = round(duration * rate)
    values = [round(7000 * math.sin(2 * math.pi * 440 * i / rate)) for i in range(count)]
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"".join(struct.pack("<h", x) for x in values))


def write_voice_gap(path):
    rate = 24000
    data = []
    for duration in (0.4, 0.6, 0.4):
        if duration == 0.6:
            data.append(bytes(round(duration * rate) * 2))
        else:
            count = round(duration * rate)
            values = [round(7000 * math.sin(2 * math.pi * 440 * i / rate)) for i in range(count)]
            data.append(b"".join(struct.pack("<h", x) for x in values))
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"".join(data))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg required")
class AudioEngineerTests(unittest.TestCase):
    def test_voice_gap_rejected_even_if_music_fills_mixed_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            voice, music, mixed = root / "voice.wav", root / "music.wav", root / "mixed.wav"
            write_voice_gap(voice)
            write_tone(music, 1.4)
            before = audio.inspect_voice(voice)
            self.assertGreaterEqual(before["longestInternalSilenceSeconds"], .6)
            self.assertFalse(before["voiceOnlySilencePass"])
            audio.mix_audio(voice, music, mixed, 1.4)
            after = audio.inspect_voice(mixed)
            self.assertLess(after["longestInternalSilenceSeconds"], .5)
            self.assertFalse(before["voiceOnlySilencePass"])

    def test_gain_refused_if_predicted_peak_is_not_strictly_below_095(self):
        decision = audio.choose_gain(-30.0, .50)
        self.assertEqual(decision["appliedGainDb"], 0.0)
        self.assertEqual(decision["lufsWarning"], "requested_gain_would_violate_peak_gate")
        self.assertGreaterEqual(decision["predictedPeakAfterGain"], .95)
        safe = audio.choose_gain(-30.0, .40)
        self.assertAlmostEqual(safe["appliedGainDb"], 7.0, places=6)
        self.assertLess(safe["predictedPeakAfterGain"], .95)
        self.assertEqual(safe["lufsRangeStatus"], "below_range")

    def test_lufs_inside_acceptance_range_is_advisory_and_needs_no_gain(self):
        result = audio.choose_gain(-20.0, .50)
        self.assertEqual(result["appliedGainDb"], 0.0)
        self.assertEqual(result["lufsRangeStatus"], "in_range")
        self.assertIsNone(result["lufsWarning"])
        self.assertEqual(result["lufsAcceptanceRange"]["minimumInclusive"], -23.0)
        self.assertEqual(result["lufsAcceptanceRange"]["maximumInclusive"], -14.0)
        self.assertFalse(result["lufsAcceptanceRange"]["blockingGate"])

    def test_lufs_above_range_warns_without_failing_or_attenuating(self):
        result = audio.choose_gain(-12.0, .50)
        self.assertEqual(result["appliedGainDb"], 0.0)
        self.assertEqual(result["lufsRangeStatus"], "above_range")
        self.assertEqual(result["lufsWarning"], "lufs_above_acceptance_range_no_gain")

    def test_unavailable_lufs_is_a_warning_only(self):
        result = audio.choose_gain(None, .50)
        self.assertEqual(result["appliedGainDb"], 0.0)
        self.assertEqual(result["lufsRangeStatus"], "unavailable")
        self.assertEqual(result["lufsWarning"], "lufs_unavailable")

    def test_existing_audio_gate_constants_are_unchanged(self):
        self.assertEqual(audio.PEAK_LIMIT, .95)
        self.assertEqual(audio.SILENCE_LIMIT, .5)
        self.assertEqual(audio.SILENCE_NOISE, "-50dB")

    def test_source_is_unchanged_and_mixer_has_no_limiter_or_trim(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            voice, music, output = root / "voice.wav", root / "music.wav", root / "mix.wav"
            write_tone(voice, .7)
            write_tone(music, .7)
            before = audio.sha(voice)
            audio.mix_audio(voice, music, output, .7, voice_gain_db=-1.0)
            self.assertTrue(output.is_file())
            self.assertEqual(before, audio.sha(voice))
            source = MODULE_PATH.read_text(encoding="utf-8")
            self.assertIn("sidechaincompress", source)
            self.assertIn("asplit=2[v][side]", source)
            self.assertNotIn("alimiter", source)
            self.assertNotIn("silenceremove", source)

    def test_cli_output_is_ascii(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            voice, music, video = root / "voice.wav", root / "music.wav", root / "video.mp4"
            write_tone(voice, .7)
            write_tone(music, .7)
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                 "-i", "color=c=black:s=64x64:r=24:d=0.7", "-an", "-c:v", "libx264",
                 "-pix_fmt", "yuv420p", str(video)],
                check=True, capture_output=True, text=True,
            )
            result = subprocess.run(
                ["python3", str(MODULE_PATH), "--voice", str(voice), "--music", str(music),
                 "--video", str(video), "--output-dir", directory],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())


if __name__ == "__main__":
    unittest.main()
