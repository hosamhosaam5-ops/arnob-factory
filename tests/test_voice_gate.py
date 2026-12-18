"""Voice gate: no token reaches TTS without a documented vocalized form.

Unverified lexicon entries are rejected (S021) outside an exact preserved
legacy scope (same episode, source, position and token). The released
letter-alif chunks pass only inside their preserved scopes; the current
letter-b lesson voice is not regenerated here, but regenerating it is
blocked until its remaining unverified words gain documented vocalized forms.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.validate_script import (  # noqa: E402
    load_lexicon_rows,
    validate_script_document,
    validate_spoken_chunks,
    validate_spoken_text,
)


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


adapter = load_module("script_to_chunks_voice_gate", ROOT / "scripts" / "studio" / "script_to_chunks.py")
silma = load_module("silma_voice_gate", ROOT / "scripts" / "silma_episode.py")
ROWS = load_lexicon_rows(ROOT)
DIGEST = "0" * 64


def gate(text, episode_id="new-episode", position=1, raw_tokens=None):
    return validate_spoken_text(
        text,
        episode_id=episode_id,
        position=position,
        lexicon_rows=ROWS,
        raw_tokens=raw_tokens,
    )


def direct_document(episode_id, texts):
    return {
        "schemaVersion": 1,
        "episodeId": episode_id,
        "chunks": [
            {
                "chunkId": f"chunk-{index:02d}",
                "speakerId": "pistachio",
                "text": text,
                "reference": {},
                "settings": {},
            }
            for index, text in enumerate(texts, start=1)
        ],
    }


def manifest(episode_id, texts):
    return {
        "schemaVersion": 1,
        "status": "approved-script",
        "episodeId": episode_id,
        "chunks": [
            {"chunkId": f"chunk-{index:02d}", "speakerId": "pistachio", "text": text}
            for index, text in enumerate(texts, start=1)
        ],
    }


class SpokenTokenGateTests(unittest.TestCase):
    def test_documented_vocalized_form_passes(self) -> None:
        self.assertEqual(gate("بَيت"), [])
        self.assertEqual(gate("بَيْت"), [])

    def test_token_outside_lexicon_is_rejected(self) -> None:
        self.assertEqual(gate("زَرَافَة"), ["S005"])

    def test_unverified_token_in_new_episode_is_rejected(self) -> None:
        # لا is unverified; vocalizing it does not make it documented.
        self.assertEqual(gate("لَا"), ["S021"])
        self.assertEqual(gate("لا"), ["S021"])

    def test_preserved_scope_passes_only_exactly(self) -> None:
        self.assertEqual(
            gate("لَا", episode_id="letter-b-mini-20261130", position=10, raw_tokens=["لا"]),
            [],
        )
        # Same token, wrong position: outside the preserved scope.
        self.assertEqual(
            gate("لَا", episode_id="letter-b-mini-20261130", position=4, raw_tokens=["لا"]),
            ["S021"],
        )
        # Same token and position, different episode: outside the scope.
        self.assertEqual(
            gate("لَا", episode_id="letter-b-copy", position=10, raw_tokens=["لا"]),
            ["S021"],
        )
        # Changed token inside the preserved position: outside the scope.
        self.assertEqual(
            gate("لا", episode_id="letter-b-mini-20261130", position=10, raw_tokens=["لا"]),
            ["S021"],
        )

    def test_preserved_unvocalized_scope_is_exact(self) -> None:
        self.assertEqual(
            gate("هذا", episode_id="letter-b-lesson-20261204", position=3, raw_tokens=["هذا"]),
            [],
        )
        self.assertEqual(
            gate("هذا", episode_id="letter-b-lesson-20261204", position=4, raw_tokens=["هذا"]),
            ["S004", "S016"],
        )

    def test_wrong_or_partial_diacritization_is_rejected(self) -> None:
        self.assertEqual(gate("بِيت"), ["S016"])  # wrong vocalization
        self.assertEqual(gate("بيتْ"), ["S016"])  # partial vocalization
        self.assertEqual(gate("بيت"), ["S004", "S016"])  # unvocalized

    def test_digits_and_latin_are_rejected_not_skipped(self) -> None:
        self.assertEqual(gate("بَيت 3"), ["S022"])
        self.assertEqual(gate("بَيت ٣"), ["S022"])
        self.assertEqual(gate("بَيت abc"), ["S022"])

    def test_no_spoken_arabic_token_is_rejected(self) -> None:
        self.assertEqual(gate("...!"), ["S023"])


class DirectChunkAndSilmaGateTests(unittest.TestCase):
    def test_bad_direct_chunks_are_rejected_by_adapter(self) -> None:
        for texts, code in (
            (["لَا"], "S021"),
            (["زَرَافَة"], "S005"),
            (["بَيت 3"], "S022"),
            (["بيت"], "S004"),
        ):
            with self.subTest(texts=texts):
                with self.assertRaises(adapter.AdapterReject) as caught:
                    adapter.adapt_script(direct_document("new-episode", texts), DIGEST)
                self.assertEqual(caught.exception.code, "E026")
                self.assertIn(code, caught.exception.detail_codes)

    def test_good_direct_chunks_pass_adapter_and_silma(self) -> None:
        result = adapter.adapt_script(direct_document("new-episode", ["بَيت"]), DIGEST)
        self.assertEqual(silma.validate_episode_manifest(result, "new-episode"), [])

    def test_silma_manifest_gate_runs_before_inference(self) -> None:
        self.assertIn(
            "S021",
            silma.validate_episode_manifest(manifest("new-episode", ["لَا"]), "new-episode"),
        )
        self.assertIn(
            "S022",
            silma.validate_episode_manifest(manifest("new-episode", ["بَيت 3"]), "new-episode"),
        )
        self.assertEqual(
            silma.validate_episode_manifest(manifest("new-episode", ["بَيت"]), "new-episode"),
            [],
        )


class LegacyEpisodeGateTests(unittest.TestCase):
    def load_alif(self):
        raw = (ROOT / "assets" / "episodes" / "letter-alif.json").read_bytes()
        return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()

    def test_current_alif_passes_inside_its_preserved_scopes(self) -> None:
        source, digest = self.load_alif()
        result = adapter.adapt_script(source, digest)
        self.assertEqual(result["chunks"], source["chunks"])
        self.assertEqual(silma.validate_episode_manifest(result), [])
        self.assertEqual(validate_spoken_chunks(source["chunks"], "letter-alif", ROOT), [])

    def test_any_preserved_alif_token_change_fails(self) -> None:
        source, digest = self.load_alif()
        changed = copy.deepcopy(source)
        changed["chunks"][7]["text"] = changed["chunks"][7]["text"].replace("أَصْدِقائِي", "أَصْدِقَائِي")
        with self.assertRaises(adapter.AdapterReject) as caught:
            adapter.adapt_script(changed, digest)
        self.assertTrue(set(caught.exception.detail_codes) & {"S016", "S021"})

        changed = copy.deepcopy(source)
        changed["chunks"][0]["text"] = changed["chunks"][0]["text"].replace("أَهْلًا", "اهلا")
        with self.assertRaises(adapter.AdapterReject) as caught:
            adapter.adapt_script(changed, digest)
        self.assertIn("S021", caught.exception.detail_codes)

        # Identical chunks under a new episode id have no preserved scope.
        changed = copy.deepcopy(source)
        changed["episodeId"] = "letter-alif-copy"
        with self.assertRaises(adapter.AdapterReject) as caught:
            adapter.adapt_script(changed, digest)
        self.assertIn("S021", caught.exception.detail_codes)

    def test_letter_b_regeneration_is_blocked_until_words_are_documented(self) -> None:
        script = json.loads(
            (ROOT / "studio" / "writer" / "letter-b-lesson-20261204.json").read_text(encoding="utf-8")
        )
        # The existing Ba voice/evidence is untouched; only regeneration
        # through the writer adapter or the SILMA manifest is blocked.
        self.assertIn("S021", validate_script_document(script))
        # Evidence-only rendering of the existing audio invokes no TTS, so
        # the director path may skip the voice gate; all other checks pass.
        self.assertEqual(
            validate_script_document(script, include_voice_gate=False), []
        )
        with self.assertRaises(adapter.AdapterReject) as caught:
            adapter.adapt_script(script, DIGEST)
        self.assertEqual(caught.exception.code, "E100")
        self.assertIn("S021", caught.exception.detail_codes)
        texts = [segment["diacritizedText"] for segment in script["segments"]]
        self.assertIn(
            "S021",
            silma.validate_episode_manifest(
                manifest("letter-b-lesson-20261204", texts), "letter-b-lesson-20261204"
            ),
        )
        unverified = [
            row for row in ROWS.values() if row.get("verificationStatus") == "unverified"
        ]
        self.assertEqual(len(unverified), 33)
        self.assertTrue(all("diacritizedForm" not in row for row in unverified))


class LexiconIntegrityTests(unittest.TestCase):
    def load_rows(self, entries):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lexicon = root / "studio" / "lexicon"
            lexicon.mkdir(parents=True)
            (lexicon / "ar-pronunciation.json").write_text(
                json.dumps({"schemaVersion": 1, "entries": entries}, ensure_ascii=False),
                encoding="utf-8",
            )
            return load_lexicon_rows(root)

    def test_duplicate_normalized_key_fails_at_load(self) -> None:
        with self.assertRaisesRegex(ValueError, "LEXICON_DUPLICATE_NORMALIZED_KEY"):
            self.load_rows([
                {"word": "اهلا", "verificationStatus": "unverified"},
                {"word": "أهلا", "diacritizedForm": "أَهْلًا"},
            ])

    def test_verified_without_vocalized_form_fails_at_load(self) -> None:
        with self.assertRaisesRegex(ValueError, "LEXICON_VERIFIED_WITHOUT_VOCALIZED_FORM"):
            self.load_rows([{"word": "بيت"}])
        with self.assertRaisesRegex(ValueError, "LEXICON_VERIFIED_WITHOUT_VOCALIZED_FORM"):
            self.load_rows([{"word": "بيت", "diacritizedForm": "بيت"}])

    def test_unverified_with_form_and_unknown_status_fail_at_load(self) -> None:
        with self.assertRaisesRegex(ValueError, "LEXICON_UNVERIFIED_WITH_FORM"):
            self.load_rows([
                {"word": "يا", "verificationStatus": "unverified", "diacritizedForm": "يَا"}
            ])
        with self.assertRaisesRegex(ValueError, "LEXICON_STATUS_INVALID"):
            self.load_rows([
                {"word": "بيت", "verificationStatus": "guessed", "diacritizedForm": "بَيت"}
            ])

    def test_broken_lexicon_gates_chunks_with_s024(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lexicon = root / "studio" / "lexicon"
            lexicon.mkdir(parents=True)
            (lexicon / "ar-pronunciation.json").write_text(
                json.dumps({"entries": [{"word": "بيت"}]}, ensure_ascii=False),
                encoding="utf-8",
            )
            chunks = [{"chunkId": "chunk-01", "text": "بَيت"}]
            self.assertEqual(validate_spoken_chunks(chunks, "new-episode", root), ["S024"])


class VoiceGateDocumentationTests(unittest.TestCase):
    def test_status_generator_records_voice_gate_and_listening_requirement(self) -> None:
        from studio.producer import build_status

        queue = json.loads((ROOT / "studio" / "queue.json").read_text(encoding="utf-8"))
        status = build_status(queue, [])
        self.assertIn("## Voice gate", status)
        self.assertIn("S021", status)
        committed = (ROOT / "docs" / "studio" / "STATUS.md").read_text(encoding="utf-8")
        self.assertIn("## Voice gate", committed)


if __name__ == "__main__":
    unittest.main()
