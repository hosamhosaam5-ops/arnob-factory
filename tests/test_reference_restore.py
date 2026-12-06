from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import silma_episode  # noqa: E402


class MethodAReferenceRestoreTests(unittest.TestCase):
    def identity(self, root: Path) -> dict[str, tuple[str, str]]:
        result = {}
        for name in ("pistachio-reference.wav", "hazelnut-reference.wav"):
            path = root / name
            file_sha = hashlib.sha256(path.read_bytes()).hexdigest()
            with wave.open(str(path), "rb") as stream:
                pcm = stream.readframes(stream.getnframes())
            result[name] = (file_sha, hashlib.sha256(pcm).hexdigest())
        return result

    def prepare(self, destination: Path, *, source_dir: Path | None = None) -> str:
        env = os.environ.copy()
        env["ARNOB_REFERENCE_APPROVAL_MANIFEST"] = str(
            ROOT / "assets" / "references" / "pistachio-method-a-approval.json"
        )
        if source_dir is not None:
            env["ARNOB_COMMITTED_REFERENCES_DIR"] = str(source_dir)
        else:
            env.pop("ARNOB_COMMITTED_REFERENCES_DIR", None)
        result = subprocess.run(
            ["bash", str(ROOT / "scripts" / "prepare_silma_method_a.sh"), str(destination)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="backslashreplace",
            check=False,
        )
        output = result.stdout + result.stderr
        arabic = sum(1 for char in output if "\u0600" <= char <= "\u06ff")
        self.assertEqual(arabic, 0)
        self.assertEqual(
            result.returncode,
            0,
            output.encode("ascii", "backslashreplace").decode("ascii"),
        )
        self.assertIn("METHOD_A_REFERENCE_PCM_PREFLIGHT=PASS", output)
        self.assertIn("no eSpeak regeneration", output)
        return output

    def test_restored_wavs_recreate_manifest_without_changing_file_or_pcm_hashes(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "restored-references"
            destination.mkdir()
            committed_manifest = json.loads(
                (ROOT / "assets" / "references" / "reference-manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            for name in ("pistachio-reference.wav", "hazelnut-reference.wav"):
                shutil.copy2(ROOT / "assets" / "references" / name, destination / name)
            (destination / "reference-snapshot.json").write_text(
                json.dumps(
                    {
                        "method": "A",
                        "referenceText": committed_manifest["referenceText"],
                        "files": committed_manifest["files"],
                    },
                    ensure_ascii=True,
                    sort_keys=True,
                ) + "\n",
                encoding="ascii",
            )
            before = self.identity(destination)
            self.assertFalse((destination / "reference-manifest.json").exists())
            self.prepare(destination, source_dir=destination)
            after = self.identity(destination)
            self.assertEqual(after, before)
            self.assertTrue((destination / "reference-snapshot.json").is_file())
            self.assertTrue((destination / "reference-manifest.json").is_file())
            manifest, details = silma_episode.validate_reference_manifest(destination)
            self.assertEqual(manifest["method"], "A")
            self.assertEqual(set(details), {"pistachio", "hazelnut"})
            for persona in details:
                name = details[persona]["path"]
                self.assertEqual(details[persona]["sha256"], before[name][0])
                self.assertEqual(details[persona]["pcmSha256"], before[name][1])

    def test_missing_restore_source_uses_committed_method_a_wavs_without_regeneration(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "fallback-references"
            source = ROOT / "assets" / "references"
            before = self.identity(source)
            self.prepare(destination)
            self.assertEqual(self.identity(destination), before)
            self.assertTrue((destination / "reference-manifest.json").is_file())
            manifest, details = silma_episode.validate_reference_manifest(destination)
            self.assertEqual(manifest["method"], "A")
            self.assertEqual(set(details), {"pistachio", "hazelnut"})


if __name__ == "__main__":
    unittest.main()
