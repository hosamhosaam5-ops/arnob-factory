from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ImmutableQaThresholdTests(unittest.TestCase):
    def test_video_qa_defaults_and_exact_silence_boundary(self) -> None:
        with tempfile.NamedTemporaryFile() as media:
            media.write(b"x")
            media.flush()
            node_script = r"""
import { DEFAULT_LIMITS, inspectVideoQuality } from "./src/production/video-qa.js";

if (DEFAULT_LIMITS.maxSilenceSegmentSeconds !== 0.5) {
  throw new Error("maxSilenceSegmentSeconds must remain 0.5");
}
if (DEFAULT_LIMITS.maxAvDurationDifferenceSeconds !== 0.15) {
  throw new Error("maxAvDurationDifferenceSeconds must remain 0.15");
}
if (DEFAULT_LIMITS.silenceNoise !== "-50dB") {
  throw new Error("silenceNoise must remain -50dB");
}

const probe = {
  streams: [
    { index: 0, codec_type: "video", codec_name: "h264", width: 1280, height: 720, duration: "1", r_frame_rate: "24/1" },
    { index: 1, codec_type: "audio", codec_name: "aac", duration: "1" }
  ],
  format: { duration: "1", size: "1" }
};
const runProcess = async (_command, args) => {
  if (args.includes("-show_entries")) return { stdout: JSON.stringify(probe), stderr: "" };
  if (args.includes("-vf")) return { stdout: "", stderr: "" };
  if (args.includes("-af")) {
    return {
      stdout: "",
      stderr: "silence_start: 0.1\nsilence_end: 0.6 | silence_duration: 0.5\n"
    };
  }
  throw new Error("Unexpected QA subprocess");
};
const report = await inspectVideoQuality({
  inputPath: process.env.QA_FIXTURE_PATH,
  runProcess
});
const silence = report.checks.find(check => check.name === "silence");
if (!silence || silence.status !== "fail" || silence.value !== 0.5) {
  throw new Error("A 0.5-second silence segment must fail the strict <0.5 gate");
}
console.log("QA_STRICT_SILENCE_BOUNDARY=PASS");
"""
            result = subprocess.run(
                ["node", "--input-type=module", "--eval", node_script],
                cwd=ROOT,
                env={**os.environ, "QA_FIXTURE_PATH": media.name},
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("QA_STRICT_SILENCE_BOUNDARY=PASS", result.stdout)

    def test_audio_mixer_uses_the_same_strict_silence_gate(self) -> None:
        source = (ROOT / "src" / "production" / "audio-mixer.js").read_text(encoding="utf-8")
        self.assertRegex(
            source,
            re.compile(
                r"status:\s*maxSilenceSegmentSeconds\s*<\s*"
                r"DEFAULT_LIMITS\.maxSilenceSegmentSeconds"
            ),
        )

    def test_seed_silence_and_peak_limits_are_immutable(self) -> None:
        seed_source = (ROOT / "scripts" / "evaluate_silma_seed.py").read_text(encoding="utf-8")
        episode_source = (ROOT / "scripts" / "silma_episode.py").read_text(encoding="utf-8")
        self.assertIn("DEFAULT_MAXIMUM_INTERNAL_SILENCE_SECONDS = 0.45", seed_source)
        self.assertIn("MAXIMUM_PEAK_AMPLITUDE_EXCLUSIVE = 0.95", seed_source)
        self.assertIn("AUTO_SEED_MAX_INTERNAL_SILENCE_SECONDS = 0.45", episode_source)
        self.assertIn("AUTO_SEED_MAX_PEAK_AMPLITUDE = 0.95", episode_source)

    def test_audio_plan_schema_locks_the_qa_and_seed_thresholds(self) -> None:
        schema = json.loads(
            (ROOT / "schemas" / "studio" / "audio-plan.schema.json").read_text(encoding="utf-8")
        )
        seed = schema["properties"]["seedSearch"]["properties"]
        policy = schema["properties"]["qaPolicy"]["properties"]
        self.assertEqual(seed["maxInternalSilenceSeconds"]["exclusiveMaximum"], 0.45)
        self.assertEqual(seed["maxPeakAmplitude"]["exclusiveMaximum"], 0.95)
        self.assertEqual(policy["maxSilenceSegmentSeconds"]["const"], 0.5)
        self.assertEqual(policy["maxAvDurationDifferenceSeconds"]["const"], 0.15)
        self.assertEqual(policy["silenceNoise"]["const"], "-50dB")


if __name__ == "__main__":
    unittest.main()
