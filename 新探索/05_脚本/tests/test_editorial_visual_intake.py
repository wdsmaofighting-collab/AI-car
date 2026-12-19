# -*- coding: utf-8 -*-
"""真实素材接入阶段：只读技术预检回归。"""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_assets import VisualAssetError
from core.editorial.visual_intake import audit_visual_manifest
from tools.visual_assets_preflight import main


class VisualIntakePreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ai_car_visual_intake_")
        self.root = os.path.join(self.tmp.name, "assets")
        os.makedirs(self.root)
        self.image_path = os.path.join(self.root, "front.png")
        Image.new("RGB", (320, 180), (20, 80, 140)).save(self.image_path)
        self.manifest = os.path.join(self.tmp.name, "manifest.json")
        self.entry = {
            "asset_id": "car-front-01",
            "car": "测试品牌测试车型",
            "year": "2026款",
            "trim": "测试配置",
            "role": "exterior_front",
            "media_type": "image",
            "path": "front.png",
            "source": "synthetic unit test fixture",
            "rights": "user_owned",
            "rights_evidence": "synthetic test authorization marker",
            "sha256": self.digest(),
        }

    def tearDown(self):
        self.tmp.cleanup()

    def digest(self):
        digest = hashlib.sha256()
        with open(self.image_path, "rb") as stream:
            for chunk in iter(lambda: stream.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def write_manifest(self, entries=None):
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump({
                "schema_version": 1,
                "asset_root": "assets",
                "assets": [dict(self.entry)] if entries is None else entries,
            }, stream, ensure_ascii=False)

    def test_valid_image_is_technically_ready_but_still_requires_human_rights_review(self):
        self.write_manifest()
        before = self.digest()
        with open(self.manifest, "rb") as stream:
            manifest_before = stream.read()
        report = audit_visual_manifest(self.manifest)
        with open(self.manifest, "rb") as stream:
            manifest_after = stream.read()
        self.assertEqual(manifest_after, manifest_before)
        self.assertEqual(self.digest(), before)
        self.assertTrue(report["technical_ready"])
        self.assertTrue(report["human_rights_review_required"])
        self.assertFalse(report["rendered"])
        self.assertFalse(report["files_modified"])
        self.assertEqual(report["assets"][0]["dimensions"], {
            "width": 320, "height": 180})
        self.assertEqual(report["assets"][0]["computed_sha256"], before)

    def test_missing_manifest_hash_fails_closed_and_returns_computed_hash(self):
        entry = dict(self.entry)
        entry.pop("sha256")
        self.write_manifest([entry])
        report = audit_visual_manifest(self.manifest)
        self.assertFalse(report["technical_ready"])
        self.assertIn("sha256_missing", report["assets"][0]["issues"])
        self.assertEqual(report["assets"][0]["computed_sha256"], self.digest())

    def test_corrupt_image_fails_closed_even_when_manifest_hash_matches(self):
        with open(self.image_path, "wb") as stream:
            stream.write(b"not-an-image")
        self.entry["sha256"] = self.digest()
        self.write_manifest()
        report = audit_visual_manifest(self.manifest)
        self.assertFalse(report["technical_ready"])
        self.assertIn("image_decode_failed", report["assets"][0]["issues"])

    def test_video_is_explicitly_unsupported_for_first_static_image_phase(self):
        video_path = os.path.join(self.root, "clip.mp4")
        with open(video_path, "wb") as stream:
            stream.write(b"synthetic-video-placeholder")
        entry = dict(self.entry, media_type="video", path="clip.mp4")
        entry["sha256"] = hashlib.sha256(b"synthetic-video-placeholder").hexdigest()
        self.write_manifest([entry])
        report = audit_visual_manifest(self.manifest)
        self.assertFalse(report["technical_ready"])
        self.assertIn("unsupported_media_type", report["assets"][0]["issues"])
        self.assertIsNone(report["assets"][0]["dimensions"])

    def test_report_does_not_expose_absolute_asset_root(self):
        self.write_manifest()
        report = audit_visual_manifest(self.manifest)
        encoded = json.dumps(report, ensure_ascii=False)
        self.assertNotIn(self.tmp.name, encoded)
        self.assertNotIn(self.root, encoded)
        self.assertEqual(report["assets"][0]["path"], "front.png")

    def test_pixel_limit_failure_is_reported_without_rendering(self):
        self.write_manifest()
        report = audit_visual_manifest(self.manifest, max_image_pixels=100)
        self.assertFalse(report["technical_ready"])
        self.assertIn("image_decode_failed", report["assets"][0]["issues"])

    def test_cli_returns_zero_for_technical_preflight_and_three_for_incomplete_manifest(self):
        self.write_manifest()
        output = StringIO()
        with redirect_stdout(output):
            code = main(["--manifest", self.manifest])
        self.assertEqual(code, 0)
        self.assertIn('"technical_ready": true', output.getvalue())

        entry = dict(self.entry)
        entry.pop("sha256")
        self.write_manifest([entry])
        output = StringIO()
        with redirect_stdout(output):
            code = main(["--manifest", self.manifest])
        self.assertEqual(code, 3)
        self.assertIn('"sha256_missing"', output.getvalue())

    def test_invalid_pixel_limit_rejected(self):
        self.write_manifest()
        with self.assertRaises(VisualAssetError):
            audit_visual_manifest(self.manifest, max_image_pixels=0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
