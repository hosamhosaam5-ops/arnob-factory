from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.letter_b_engagement import engagement_summary, validate_letter_b_engagement  # noqa: E402
from studio.queue_policy import supersede_and_enqueue, validate_unique_episode_ids  # noqa: E402
from studio.script_exceptions import word_limit_exception_status, word_limit_warning_segments  # noqa: E402
from studio.shard_matrix import build_shard_matrix  # noqa: E402
from studio.merge_silma_shards import balanced_shard_sizes  # noqa: E402
from studio.validate_script import normalize_arabic, tokens, validate_script_document  # noqa: E402


class LetterBLessonTests(unittest.TestCase):
    def load_script(self) -> dict:
        return json.loads(
            (ROOT / "studio" / "writer" / "letter-b-lesson-20261204.json").read_text(encoding="utf-8")
        )

    def test_owner_text_is_preserved_verbatim_in_twenty_segments(self) -> None:
        expected = [
            "أهلاً يا أصدقاء! أنا فستق!",
            "وأنا بندق! اسمي يبدأ بحرف الباء.",
            "بندق، ما هذا الحرف؟",
            "باء! بَ، بَ، بَ!",
            "بَ، بَ، بَ! أسمع الباء في اسمك!",
            "وفي بطة! بطة تسبح في البحر.",
            "بطة وبحر! كلاهما يبدآن بالباء!",
            "وبيت! بيت كبير وجميل.",
            "بَيت! يا أصدقاء، قولوا معي: بَيت!",
            "ومن يفتح الباب؟ باب!",
            "باب! تسمعون؟ بَ، باب!",
            "هل في طبقك بالون؟ بالون أحمر!",
            "بالون! يطير فوق البيت!",
            "ولماذا لا نعدّ كلمات الباء؟",
            "بطة، بيت، باب، بالون!",
            "وأنا بندق! هذا خامسها!",
            "ههه! صحيح! بندق أيضاً بالباء!",
            "هل تعرفون كلمة أخرى بالباء؟",
            "قولوها معنا: بَ، بَ، بَ!",
            "أحسنتم! إلى اللقاء مع حرف جديد!",
        ]
        script = self.load_script()
        self.assertEqual([segment["rawText"] for segment in script["segments"]], expected)
        self.assertEqual(len(script["segments"]), 20)

    def test_owner_script_cli_is_ascii_and_reports_numeric_warnings(self) -> None:
        # Voice gate (2026-12-17): the script now fails with S021 because its
        # 55 unverified words have no documented vocalized forms. The existing
        # Ba voice is untouched; regeneration is blocked until they are
        # documented. Warnings/linkage reporting is unchanged.
        script_path = ROOT / "studio" / "writer" / "letter-b-lesson-20261204.json"
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "studio" / "validate_script.py"),
                "--script",
                str(script_path),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())
        self.assertIn("SCRIPT_FAIL id=letter-b-lesson-20261204 reasons=1 codes=S021", result.stdout)
        self.assertIn("SCRIPT_WARNING code=W002 segments=2,5,6,9,12,20", result.stdout)
        self.assertIn("LETTER_B_LINKAGE segments=20 linked=16 percent=80 roles=6", result.stdout)

    def test_owner_script_passes_six_roles_and_letter_linkage(self) -> None:
        script = self.load_script()
        self.assertEqual(validate_letter_b_engagement(script), [])
        summary = engagement_summary(script)
        self.assertEqual(summary["segmentCount"], 20)
        self.assertGreaterEqual(summary["linkedCount"], 14)
        self.assertEqual(summary["roleCount"], 6)
        self.assertEqual(summary["missingRoles"], [])

    def test_non_b_examples_are_rejected(self) -> None:
        script = self.load_script()
        script["segments"][5]["exampleWords"] = ["تفاح"]
        self.assertIn("B002", validate_letter_b_engagement(script))

    def test_example_not_present_in_its_segment_is_rejected(self) -> None:
        script = self.load_script()
        script["segments"][5]["exampleWords"] = ["بَيت"]
        self.assertIn("B002", validate_letter_b_engagement(script))

    def test_repeated_two_segment_block_is_rejected(self) -> None:
        script = self.load_script()
        script["segments"][1]["rawText"] = script["segments"][0]["rawText"]
        script["segments"][1]["exampleWords"] = []
        script["segments"][0]["exampleWords"] = []
        script["segments"][0]["rawText"] = "أهلاً يا أصدقاء"
        script["segments"][1]["rawText"] = "وأنا بندق"
        script["segments"][2]["rawText"] = "أهلاً يا أصدقاء"
        script["segments"][3]["rawText"] = "وأنا بندق"
        self.assertIn("B004", validate_letter_b_engagement(script))

    def test_all_six_roles_are_required(self) -> None:
        script = self.load_script()
        script["segments"] = [
            dict(segment, segmentRole="recap")
            for segment in script["segments"]
        ]
        self.assertIn("B003", validate_letter_b_engagement(script))

    def test_every_segment_requires_a_valid_role(self) -> None:
        script = self.load_script()
        for segment in script["segments"]:
            segment.pop("segmentRole", None)
        self.assertIn("B005", validate_letter_b_engagement(script))
        self.assertIn("B005", validate_script_document(script))

    def test_example_word_role_requires_an_explicit_example_list(self) -> None:
        script = self.load_script()
        script["segments"][5].pop("exampleWords", None)
        self.assertIn("B006", validate_letter_b_engagement(script))

    def test_legacy_letter_b_script_is_not_subject_to_new_six_role_contract(self) -> None:
        legacy = json.loads(
            (ROOT / "studio" / "writer" / "letter-b-mini.json").read_text(encoding="utf-8")
        )
        reasons = validate_script_document(legacy)
        self.assertNotIn("B001", reasons)
        self.assertNotIn("B003", reasons)
        self.assertNotIn("B005", reasons)

    def test_unverified_tokens_are_rejected_outside_preserved_scope(self) -> None:
        # S021 replaces S020: unverified tokens are rejected whether they are
        # left unvocalized or given an undocumented vocalization.
        script = self.load_script()
        self.assertIn("S021", validate_script_document(script))
        script["segments"][0]["diacritizedText"] = script["segments"][0]["diacritizedText"].replace(
            "يا", "يَا", 1
        )
        self.assertIn("S021", validate_script_document(script))

    def test_legacy_unverified_vocalizations_are_scoped_to_exact_source_segments(self) -> None:
        legacy = json.loads(
            (ROOT / "studio" / "writer" / "letter-b-mini.json").read_text(encoding="utf-8")
        )
        self.assertNotIn("S021", validate_script_document(legacy))
        legacy["episodeId"] = "unapproved-copy"
        self.assertIn("S021", validate_script_document(legacy))


class ScriptExceptionTests(unittest.TestCase):
    def load_script(self) -> dict:
        return json.loads(
            (ROOT / "studio" / "writer" / "letter-b-lesson-20261204.json").read_text(encoding="utf-8")
        )

    def test_owner_exception_emits_numeric_warning_indexes(self) -> None:
        # The word-limit exception still passes; the only failure is the
        # voice gate S021 (55 unverified words, see test_voice_gate.py).
        script = self.load_script()
        self.assertEqual(word_limit_exception_status(script, ROOT), "valid")
        self.assertEqual(
            [index for index, _ in word_limit_warning_segments(script, ROOT)],
            [2, 5, 6, 9, 12, 20],
        )
        self.assertEqual(validate_script_document(script), ["S021"])

    def test_six_words_without_exception_are_rejected(self) -> None:
        script = self.load_script()
        script["episodeId"] = "another-owner-script"
        self.assertIn("S002", validate_script_document(script))

    def test_nine_words_are_rejected_by_absolute_limit(self) -> None:
        script = self.load_script()
        script["segments"][0]["rawText"] += " كلمة كلمة كلمة كلمة"
        script["segments"][0]["diacritizedText"] += " كلمة كلمة كلمة كلمة"
        self.assertIn("S002", validate_script_document(script))

    def test_incomplete_exception_record_is_rejected(self) -> None:
        script = self.load_script()
        malformed = [{
            "episodeId": script["episodeId"],
            "rule": "word-limit-soft",
            "approvedBy": "owner",
            "approvedAt": "2026-12-04",
        }]
        with patch("studio.script_exceptions.load_script_exceptions", return_value=malformed):
            self.assertEqual(word_limit_exception_status(script, ROOT), "invalid")
            reasons = validate_script_document(script)
            self.assertIn("S002", reasons)
            self.assertIn("S019", reasons)

    def test_legacy_unlicensed_lexemes_are_unverified_and_not_revoiced(self) -> None:
        script = self.load_script()
        lexicon = json.loads(
            (ROOT / "studio" / "lexicon" / "ar-pronunciation.json").read_text(encoding="utf-8")
        )
        unresolved = {"اهلا", "يا", "وانا", "في", "هل", "لا", "معنا", "احسنتم", "الي", "اللقاء", "حرف"}
        rows = {row["word"]: row for row in lexicon["entries"]}
        for word in unresolved:
            self.assertEqual(rows[word].get("verificationStatus"), "unverified")
            self.assertNotIn("diacritizedForm", rows[word])
        for segment in script["segments"]:
            raw = {normalize_arabic(word): word for word in tokens(segment["rawText"])}
            voiced = {normalize_arabic(word): word for word in tokens(segment["diacritizedText"])}
            for word in unresolved & set(raw):
                self.assertEqual(voiced[word], raw[word])

    def test_unverified_lexemes_are_explicit_not_inferred(self) -> None:
        script = self.load_script()
        lexicon = json.loads(
            (ROOT / "studio" / "lexicon" / "ar-pronunciation.json").read_text(encoding="utf-8")
        )
        unverified = [
            row for row in lexicon["entries"]
            if row.get("verificationStatus") == "unverified"
        ]
        self.assertTrue(unverified)
        self.assertTrue(all("diacritizedForm" not in row for row in unverified))
        # No invented vocalization was added, so the voice gate blocks
        # regeneration with S021 until documented forms exist.
        self.assertEqual(len(unverified), 55)
        self.assertEqual(validate_script_document(script), ["S021"])


class QueuePolicyTests(unittest.TestCase):
    def load_queue(self) -> dict:
        return json.loads((ROOT / "studio" / "queue.json").read_text(encoding="utf-8"))

    def test_queue_has_unique_new_and_superseded_ids(self) -> None:
        queue = self.load_queue()
        self.assertEqual(validate_unique_episode_ids(queue), [])
        new = [x for x in queue["episodes"] if x["episodeId"] == "letter-b-lesson-20261204"]
        old = [x for x in queue["episodes"] if x["episodeId"] == "arabic-letters-02"]
        self.assertEqual(len(new), 1)
        self.assertEqual(len(old), 1)
        self.assertEqual(old[0]["status"], "superseded")

    def test_duplicate_enqueue_is_rejected_without_mutating_source(self) -> None:
        queue = self.load_queue()
        row = next(x for x in queue["episodes"] if x["episodeId"] == "letter-b-lesson-20261204")
        before = json.dumps(queue, sort_keys=True)
        with self.assertRaisesRegex(ValueError, "QUEUE_EPISODE_NOT_UNIQUE"):
            supersede_and_enqueue(queue, old_episode_id="arabic-letters-02", new_episode=row)
        self.assertEqual(json.dumps(queue, sort_keys=True), before)

    def test_preexisting_duplicate_queue_is_rejected(self) -> None:
        queue = self.load_queue()
        queue["episodes"].append(dict(queue["episodes"][0]))
        self.assertIn("QUEUE_EPISODE_NOT_UNIQUE", validate_unique_episode_ids(queue))


class ShardMatrixTests(unittest.TestCase):
    def test_twenty_chunks_balance_as_seven_seven_six(self) -> None:
        ids = [f"chunk-{index:02d}" for index in range(1, 21)]
        matrix = build_shard_matrix(ids)
        self.assertEqual([row["count"] for row in matrix], [7, 7, 6])
        self.assertEqual(balanced_shard_sizes(20), [7, 7, 6])
        self.assertEqual([item for row in matrix for item in row["ids"]], ids)

    def test_invalid_or_duplicate_chunk_ids_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "CHUNK_IDS_NOT_CONTIGUOUS_OR_UNIQUE"):
            build_shard_matrix(["chunk-01", "chunk-01", "chunk-03"])


if __name__ == "__main__":
    unittest.main()
