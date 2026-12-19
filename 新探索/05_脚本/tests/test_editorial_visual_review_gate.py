# -*- coding: utf-8 -*-
"""人工复核收据绑定门：只读、无媒体输出。"""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from PIL import Image
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_review_gate import validate_visual_review
from tools.visual_review_preflight import main as review_cli_main

class VisualReviewGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ai_car_review_gate_")
        self.root = os.path.join(self.tmp.name, "assets")
        os.makedirs(self.root)
        self.image = os.path.join(self.root, "front.png")
        Image.new("RGB", (80, 40), (12, 34, 56)).save(self.image)
        self.manifest = os.path.join(self.tmp.name, "manifest.json")
        self.review = os.path.join(self.tmp.name, "review.json")
        self.subjects_path = os.path.join(self.tmp.name, "subjects.json")
        self.shots_path = os.path.join(self.tmp.name, "shots.json")
        self.subjects = [{"subject_id": "car-a", "car": "测试车型", "year": "2026款",
                          "trim": "测试配置", "required_roles": ["exterior_front"]}]
        self.shots = [{"shot_id": "hero", "start_ms": 0, "duration_ms": 1000,
                       "visual_mode": "photo", "subject_id": "car-a", "role": "exterior_front"}]
        self.write_manifest()

    def tearDown(self):
        self.tmp.cleanup()

    def digest(self, path):
        h = hashlib.sha256()
        with open(path, "rb") as stream:
            for chunk in iter(lambda: stream.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def write_manifest(self):
        entry = {"asset_id": "front-01", "car": "测试车型", "year": "2026款",
                 "trim": "测试配置", "role": "exterior_front", "media_type": "image",
                 "path": "front.png", "source": "synthetic fixture", "rights": "user_owned",
                 "rights_evidence": "synthetic evidence", "sha256": self.digest(self.image)}
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump({"schema_version": 1, "asset_root": "assets", "assets": [entry]},
                      stream, ensure_ascii=False)
        self.entry = entry

    def request_sha(self, subjects=None, shots=None):
        payload = {"subjects": self.subjects if subjects is None else subjects,
                   "shots": self.shots if shots is None else shots}
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def valid_receipt(self):
        with open(self.manifest, "rb") as stream:
            manifest_sha = hashlib.sha256(stream.read()).hexdigest()
        return {"schema_version": 1, "review_status": "approved", "reviewer": "human-reviewer",
                "reviewed_at": "2026-12-19T10:00:00+08:00", "manifest_sha256": manifest_sha,
                "request_sha256": self.request_sha(),
                "permitted_uses": ["pre_render_validation"],
                "assets": [{"asset_id": self.entry["asset_id"], "sha256": self.entry["sha256"],
                            "car": self.entry["car"], "year": self.entry["year"],
                            "trim": self.entry["trim"], "role": self.entry["role"],
                            "identity_confirmed": True, "rights_confirmed": True,
                            "permitted_uses": ["pre_render_validation"]}]}

    def write_receipt(self, receipt=None):
        with open(self.review, "w", encoding="utf-8") as stream:
            json.dump(self.valid_receipt() if receipt is None else receipt, stream, ensure_ascii=False)

    def validate(self, subjects=None, shots=None):
        return validate_visual_review(self.manifest, self.review,
                                      self.subjects if subjects is None else subjects,
                                      self.shots if shots is None else shots)

    def write_request_files(self):
        with open(self.subjects_path, "w", encoding="utf-8") as stream:
            json.dump(self.subjects, stream, ensure_ascii=False)
        with open(self.shots_path, "w", encoding="utf-8") as stream:
            json.dump(self.shots, stream, ensure_ascii=False)

    def test_exact_human_attestation_passes_without_rendering_or_writes(self):
        self.write_receipt()
        before_manifest, before_asset = self.digest(self.manifest), self.digest(self.image)
        result = self.validate()
        self.assertTrue(result["ready"])
        self.assertTrue(result["human_attestation_required"])
        self.assertFalse(result["legal_authorization_verified"])
        self.assertFalse(result["rendered"])
        self.assertFalse(result["files_modified"])
        self.assertEqual(result["shot_count"], 1)
        self.assertEqual(before_manifest, self.digest(self.manifest))
        self.assertEqual(before_asset, self.digest(self.image))

    def test_cli_returns_zero_for_valid_review_receipt(self):
        from contextlib import redirect_stdout
        from io import StringIO
        self.write_receipt()
        self.write_request_files()
        output = StringIO()
        with redirect_stdout(output):
            code = review_cli_main(["--manifest", self.manifest, "--review", self.review,
                                    "--subjects", self.subjects_path, "--shots", self.shots_path])
        self.assertEqual(code, 0)
        self.assertIn('"ready": true', output.getvalue())

    def test_cli_returns_three_for_review_gate_failure(self):
        from contextlib import redirect_stdout
        from io import StringIO
        self.write_request_files()
        output = StringIO()
        with redirect_stdout(output):
            code = review_cli_main(["--manifest", self.manifest, "--review", self.review,
                                    "--subjects", self.subjects_path, "--shots", self.shots_path])
        self.assertEqual(code, 3)
        self.assertIn("review_receipt_unreadable", output.getvalue())

    def test_cli_returns_two_for_invalid_request_json(self):
        from contextlib import redirect_stdout
        from io import StringIO
        self.write_receipt()
        with open(self.subjects_path, "w", encoding="utf-8") as stream:
            stream.write("{not-json")
        with open(self.shots_path, "w", encoding="utf-8") as stream:
            json.dump(self.shots, stream)
        output = StringIO()
        with redirect_stdout(output):
            code = review_cli_main(["--manifest", self.manifest, "--review", self.review,
                                    "--subjects", self.subjects_path, "--shots", self.shots_path])
        self.assertEqual(code, 2)
        self.assertIn("input_json_invalid", output.getvalue())

    def test_missing_receipt_fails_closed(self):
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("review_receipt_unreadable", result["issues"])

    def test_manifest_change_invalidates_receipt(self):
        self.write_receipt()
        with open(self.manifest, "a", encoding="utf-8") as stream:
            stream.write(" ")
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("manifest_fingerprint_mismatch", result["issues"])

    def test_manifest_mutation_during_validation_fails_closed(self):
        from core.editorial.visual_intake import audit_visual_manifest as original_audit
        self.write_receipt()
        def mutate_then_audit(path):
            with open(self.manifest, "a", encoding="utf-8") as stream:
                stream.write(" ")
            return original_audit(path)
        with patch("core.editorial.visual_review_gate.audit_visual_manifest",
                   side_effect=mutate_then_audit):
            result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("manifest_changed_during_review", result["issues"])

    def test_asset_mutation_during_validation_fails_closed(self):
        from core.editorial.visual_storyboard import build_visual_storyboard as original_build
        self.write_receipt()
        def mutate_then_build(plan, shots):
            with open(self.image, "ab") as stream:
                stream.write(b"changed")
            return original_build(plan, shots)
        with patch("core.editorial.visual_review_gate.build_visual_storyboard",
                   side_effect=mutate_then_build):
            result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("asset_changed_during_review", result["issues"])

    def test_changed_storyboard_request_invalidates_receipt(self):
        self.write_receipt()
        changed_shots = [dict(self.shots[0], duration_ms=1500)]
        result = self.validate(shots=changed_shots)
        self.assertFalse(result["ready"])
        self.assertIn("storyboard_request_fingerprint_mismatch", result["issues"])

    def test_asset_identity_mismatch_fails_closed(self):
        receipt = self.valid_receipt()
        receipt["assets"][0]["trim"] = "其他配置"
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("review_asset_identity_mismatch", result["issues"])

    def test_vehicle_identity_confirmation_must_be_explicit_true(self):
        receipt = self.valid_receipt()
        receipt["assets"][0]["identity_confirmed"] = False
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("vehicle_identity_not_confirmed", result["issues"])

    def test_duplicate_review_asset_id_is_rejected(self):
        receipt = self.valid_receipt()
        receipt["assets"].append(dict(receipt["assets"][0]))
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("review_asset_id_duplicate", result["issues"])

    def test_extra_review_asset_id_is_rejected(self):
        receipt = self.valid_receipt()
        extra = dict(receipt["assets"][0], asset_id="not-in-manifest")
        receipt["assets"].append(extra)
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("review_asset_set_mismatch", result["issues"])

    def test_rights_confirmation_must_be_explicit_true(self):
        receipt = self.valid_receipt()
        receipt["assets"][0]["rights_confirmed"] = False
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("rights_not_confirmed", result["issues"])

    def test_asset_sha_mismatch_fails_closed(self):
        receipt = self.valid_receipt()
        receipt["assets"][0]["sha256"] = "0" * 64
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("review_asset_sha256_mismatch", result["issues"])

    def test_extra_review_scope_is_rejected(self):
        receipt = self.valid_receipt()
        receipt["permitted_uses"] = ["pre_render_validation", "commercial_publish"]
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("pre_render_validation_scope_missing", result["issues"])

    def test_naive_timestamp_is_rejected(self):
        receipt = self.valid_receipt()
        receipt["reviewed_at"] = "2026-12-19T10:00:00"
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("reviewed_at_timezone_required", result["issues"])

    def test_duplicate_json_keys_are_rejected(self):
        with open(self.review, "w", encoding="utf-8") as stream:
            stream.write('{"schema_version":1,"schema_version":1}')
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("review_receipt_unreadable", result["issues"])

    def test_review_asset_set_must_match_manifest_exactly(self):
        receipt = self.valid_receipt()
        receipt["assets"] = []
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("review_asset_set_mismatch", result["issues"])

    def test_missing_manifest_sha_is_not_accepted(self):
        receipt = self.valid_receipt()
        self.entry.pop("sha256")
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump({"schema_version": 1, "asset_root": "assets", "assets": [self.entry]}, stream)
        self.write_receipt(receipt)
        result = self.validate()
        self.assertFalse(result["ready"])
        self.assertIn("manifest_technical_preflight_failed", result["issues"])
        self.assertIn("manifest_asset_sha256_required", result["issues"])

    def test_missing_required_photo_role_keeps_gate_closed(self):
        self.write_receipt()
        subjects = [dict(self.subjects[0], required_roles=["interior"])]
        result = self.validate(subjects)
        self.assertFalse(result["ready"])
        self.assertIn("visual_plan_not_ready", result["issues"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
