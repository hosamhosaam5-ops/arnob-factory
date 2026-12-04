from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from studio.validate_contracts import CONTRACT_TYPES, SCHEMA_DIR, validate_document  # noqa: E402


class StudioContractTests(unittest.TestCase):
    def load_example(self, contract_type: str, validity: str) -> dict:
        path = ROOT / "examples" / "studio" / f"{contract_type}.{validity}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_all_six_schema_documents_are_valid_draft_2020_12(self) -> None:
        from jsonschema import Draft202012Validator

        for contract_type in CONTRACT_TYPES:
            with self.subTest(contract_type=contract_type):
                schema_path = SCHEMA_DIR / f"{contract_type}.schema.json"
                schema = json.loads(schema_path.read_text(encoding="utf-8"))
                Draft202012Validator.check_schema(schema)

    def test_all_six_positive_examples_are_accepted(self) -> None:
        for contract_type in CONTRACT_TYPES:
            with self.subTest(contract_type=contract_type):
                errors = validate_document(
                    contract_type, self.load_example(contract_type, "valid")
                )
                self.assertEqual(errors, [])

    def test_all_six_negative_examples_are_rejected_with_a_reason(self) -> None:
        for contract_type in CONTRACT_TYPES:
            with self.subTest(contract_type=contract_type):
                errors = validate_document(
                    contract_type, self.load_example(contract_type, "invalid")
                )
                self.assertTrue(errors)
                self.assertTrue(all(":" in error for error in errors))

    def test_episode_request_duration_ranges_follow_episode_type(self) -> None:
        request = self.load_example("episode-request", "valid")
        request["episodeType"] = "mini"
        request["targetDurationSeconds"] = 30
        request["planningTargetDurationSeconds"] = 30
        self.assertEqual(validate_document("episode-request", request), [])

        request["targetDurationSeconds"] = 120
        request["planningTargetDurationSeconds"] = 120
        self.assertEqual(validate_document("episode-request", request), [])

        request["planningTargetDurationSeconds"] = 29
        self.assertTrue(validate_document("episode-request", request))
        request["planningTargetDurationSeconds"] = 121
        self.assertTrue(validate_document("episode-request", request))
        request["planningTargetDurationSeconds"] = 120
        request["targetDurationSeconds"] = 29
        self.assertTrue(validate_document("episode-request", request))
        request["targetDurationSeconds"] = 121
        self.assertTrue(validate_document("episode-request", request))

        request["episodeType"] = "full"
        request["format"] = "16:9"
        request["targetDurationSeconds"] = 240
        request["planningTargetDurationSeconds"] = 240
        self.assertEqual(validate_document("episode-request", request), [])
        request["targetDurationSeconds"] = 420
        request["planningTargetDurationSeconds"] = 420
        self.assertEqual(validate_document("episode-request", request), [])
        request["targetDurationSeconds"] = 239
        self.assertTrue(validate_document("episode-request", request))
        request["targetDurationSeconds"] = 240
        request["planningTargetDurationSeconds"] = 239
        self.assertTrue(validate_document("episode-request", request))
        request["targetDurationSeconds"] = 421
        request["planningTargetDurationSeconds"] = 240
        self.assertTrue(validate_document("episode-request", request))

        request["format"] = "9:16"
        request["targetDurationSeconds"] = 240
        request["planningTargetDurationSeconds"] = 240
        self.assertEqual(validate_document("episode-request", request), [])

    def test_script_schema_duration_ranges_follow_episode_type(self) -> None:
        from jsonschema import Draft202012Validator

        schema = json.loads(
            (SCHEMA_DIR / "script.schema.json").read_text(encoding="utf-8")
        )
        validator = Draft202012Validator(schema)
        script = self.load_example("script", "valid")
        script["episodeType"] = "mini"
        script["targetDurationSeconds"] = 30
        self.assertTrue(validator.is_valid(script))
        script["targetDurationSeconds"] = 120
        self.assertTrue(validator.is_valid(script))
        script["targetDurationSeconds"] = 29
        self.assertFalse(validator.is_valid(script))
        script["targetDurationSeconds"] = 121
        self.assertFalse(validator.is_valid(script))

        script["episodeType"] = "full"
        script["targetDurationSeconds"] = 240
        self.assertTrue(validator.is_valid(script))
        script["targetDurationSeconds"] = 420
        self.assertTrue(validator.is_valid(script))
        script["targetDurationSeconds"] = 239
        self.assertFalse(validator.is_valid(script))
        script["targetDurationSeconds"] = 421
        self.assertFalse(validator.is_valid(script))

    def test_episode_request_requires_explicit_approved_by_owner(self) -> None:
        request = self.load_example("episode-request", "valid")
        del request["approved_by_owner"]
        errors = validate_document("episode-request", request)
        self.assertTrue(any("approved_by_owner" in error for error in errors))

    def test_episode_request_owner_approval_is_explicit_and_not_synthesized(self) -> None:
        request = self.load_example("episode-request", "valid")
        self.assertIs(request["approved_by_owner"], False)
        self.assertEqual(validate_document("episode-request", request), [])
        request["approved_by_owner"] = True
        self.assertEqual(validate_document("episode-request", request), [])

    def test_research_fact_must_reference_a_declared_source(self) -> None:
        brief = self.load_example("research-brief", "valid")
        brief["facts"][0]["sourceIds"] = ["missing-source"]
        errors = validate_document("research-brief", brief)
        self.assertTrue(any("unknown source id" in error for error in errors))

    def test_research_vocabulary_must_reference_a_declared_source(self) -> None:
        brief = self.load_example("research-brief", "valid")
        brief["vocabulary"][0]["sourceIds"] = ["missing-source"]
        errors = validate_document("research-brief", brief)
        self.assertTrue(any("unknown source id" in error for error in errors))

    def test_script_segment_order_must_be_unique_and_contiguous(self) -> None:
        script = self.load_example("script", "valid")
        script["segments"][1]["order"] = 1
        errors = validate_document("script", script)
        self.assertTrue(any("order values must be unique" in error for error in errors))

    def test_script_segment_duration_total_must_match_the_target(self) -> None:
        script = self.load_example("script", "valid")
        script["segments"] = script["segments"][:2]
        errors = validate_document("script", script)
        self.assertTrue(any("duration total" in error for error in errors))

    def test_shot_list_rejects_duplicate_segment_mapping(self) -> None:
        shots = self.load_example("shot-list", "valid")
        shots["shots"].append({**shots["shots"][0], "shotId": "shot-002"})
        errors = validate_document("shot-list", shots)
        self.assertTrue(any("one shot per segment" in error for error in errors))

    def test_audio_plan_pins_weights_references_and_nfe16(self) -> None:
        plan = self.load_example("audio-plan", "valid")
        plan["nfeStep"] = 12
        errors = validate_document("audio-plan", plan)
        self.assertTrue(any("nfeStep" in error for error in errors))

    def test_audio_plan_cannot_change_reference_pcm(self) -> None:
        plan = self.load_example("audio-plan", "valid")
        plan["referencePcmSha256"]["pistachio"] = "0" * 64
        errors = validate_document("audio-plan", plan)
        self.assertTrue(any("referencePcmSha256/pistachio" in error for error in errors))

    def test_audio_plan_cannot_relax_qa_thresholds(self) -> None:
        plan = self.load_example("audio-plan", "valid")
        plan["qaPolicy"]["maxSilenceSegmentSeconds"] = 0.6
        errors = validate_document("audio-plan", plan)
        self.assertTrue(any("maxSilenceSegmentSeconds" in error for error in errors))

    def test_publish_chapters_must_be_sorted_and_start_at_zero(self) -> None:
        package = self.load_example("publish-package", "valid")
        package["chapters"] = [
            {"startSeconds": 20, "title": "الثاني"},
            {"startSeconds": 0, "title": "الأول"},
        ]
        errors = validate_document("publish-package", package)
        self.assertTrue(any("first chapter must start at 0" in error for error in errors))
        self.assertTrue(any("must be ascending" in error for error in errors))

    def test_publish_package_cannot_enable_external_upload(self) -> None:
        package = self.load_example("publish-package", "valid")
        package["externalUpload"] = True
        errors = validate_document("publish-package", package)
        self.assertTrue(any("externalUpload" in error for error in errors))

    def test_short_comedy_series_requires_comedy_content_type(self) -> None:
        request = self.load_example("episode-request", "valid")
        request["series"] = "short-comedy"
        request["contentType"] = "educational"
        errors = validate_document("episode-request", request)
        self.assertTrue(any("requires comedy" in error for error in errors))

    def test_cli_emits_valid_marker_for_positive_example(self) -> None:
        valid_file = ROOT / "examples" / "studio" / "episode-request.valid.json"
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "studio" / "validate_contracts.py"),
                "--type",
                "episode-request",
                "--file",
                str(valid_file),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("VALID episode-request", result.stdout)

    def test_cli_emits_clear_rejection_and_exit_code(self) -> None:
        bad_file = ROOT / "examples" / "studio" / "episode-request.invalid.json"
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "studio" / "validate_contracts.py"),
                "--type",
                "episode-request",
                "--file",
                str(bad_file),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("REJECTED", result.stderr)
        self.assertIn("spendLimitUsd", result.stderr)



    def test_mini_publish_package_accepts_measured_duration_63_29(self) -> None:
        package = self.load_example("publish-package", "valid")
        package["episodeType"] = "mini"
        package["video"]["durationSeconds"] = 63.291667
        package["audio"]["durationSeconds"] = 63.291
        package["chapters"] = [
            {"startSeconds": 0, "title": "Opening"},
            {"startSeconds": 20, "title": "Practice"},
            {"startSeconds": 45, "title": "Review"},
        ]
        self.assertEqual(validate_document("publish-package", package), [])

    def test_mini_publish_package_rejects_300_seconds(self) -> None:
        package = self.load_example("publish-package", "valid")
        package["episodeType"] = "mini"
        package["video"]["durationSeconds"] = 300
        package["audio"]["durationSeconds"] = 300
        errors = validate_document("publish-package", package)
        self.assertTrue(any("durationSeconds" in error for error in errors))

    def test_full_publish_package_rejects_duration_below_240_seconds(self) -> None:
        package = self.load_example("publish-package", "valid")
        package["episodeType"] = "full"
        package["video"]["durationSeconds"] = 180
        package["audio"]["durationSeconds"] = 180
        errors = validate_document("publish-package", package)
        self.assertTrue(any("durationSeconds" in error for error in errors))

    def test_publish_package_rejects_audio_video_duration_delta_above_015(self) -> None:
        package = self.load_example("publish-package", "valid")
        package["audio"]["durationSeconds"] = package["video"]["durationSeconds"] + 0.151
        errors = validate_document("publish-package", package)
        self.assertTrue(any("duration difference exceeds 0.15" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
