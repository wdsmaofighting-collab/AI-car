# -*- coding: utf-8 -*-
"""车型视觉素材清单的安全与精确匹配回归。"""
import hashlib
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_assets import (  # noqa: E402
    VisualAssetError, load_manifest, resolve_assets,
)


class VisualAssetManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ai_car_assets_")
        self.root = os.path.join(self.tmp.name, "assets")
        os.makedirs(self.root)
        self.image = os.path.join(self.root, "wish_front.jpg")
        with open(self.image, "wb") as stream:
            stream.write(b"fake-image-bytes")
        self.digest = hashlib.sha256(b"fake-image-bytes").hexdigest()
        self.manifest = os.path.join(self.tmp.name, "manifest.json")
        self.entry = {
            "asset_id": "wish-2026-front-01",
            "car": "吉利银河星愿",
            "year": "2026款",
            "trim": "310km 乘风版",
            "role": "exterior_front",
            "media_type": "image",
            "path": "wish_front.jpg",
            "source": "用户提供素材",
            "rights": "user_owned",
            "rights_evidence": "用户明确提供并授权本项目使用",
            "sha256": self.digest,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def write_manifest(self, entry=None, root="assets"):
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump({
                "schema_version": 1,
                "asset_root": root,
                "assets": [dict(self.entry if entry is None else entry)],
            }, stream, ensure_ascii=False)

    def test_load_and_exact_resolve(self):
        self.write_manifest()
        root, assets = load_manifest(self.manifest)
        self.assertEqual(root, os.path.realpath(self.root))
        got = resolve_assets(
            assets, car="吉利银河星愿", year="2026款",
            trim="310km 乘风版", roles=["exterior_front"])
        self.assertEqual(got["exterior_front"].asset_id, self.entry["asset_id"])

    def test_wrong_trim_does_not_fallback(self):
        self.write_manifest()
        _, assets = load_manifest(self.manifest)
        got = resolve_assets(
            assets, car="吉利银河星愿", year="2026款",
            trim="410km 向往版", roles=["exterior_front"])
        self.assertEqual(got, {})

    def test_unapproved_rights_rejected(self):
        entry = dict(self.entry, rights="unknown",
                     rights_evidence="明确记录但状态不在白名单")
        self.write_manifest(entry)
        with self.assertRaisesRegex(VisualAssetError, "权利状态未获批准"):
            load_manifest(self.manifest)

    def test_hash_mismatch_rejected(self):
        entry = dict(self.entry, sha256="0" * 64)
        self.write_manifest(entry)
        with self.assertRaises(VisualAssetError):
            load_manifest(self.manifest)

    def test_path_traversal_rejected(self):
        outside = os.path.join(self.tmp.name, "outside.jpg")
        with open(outside, "wb") as stream:
            stream.write(b"real-outside-file")
        entry = dict(self.entry, path="../outside.jpg", sha256=None)
        self.write_manifest(entry)
        with self.assertRaisesRegex(VisualAssetError, "越出素材根目录"):
            load_manifest(self.manifest)

    def test_duplicate_role_requires_manual_choice(self):
        self.write_manifest()
        _, assets = load_manifest(self.manifest)
        duplicate = assets[0]
        with self.assertRaises(VisualAssetError):
            resolve_assets(
                assets + [duplicate], car="吉利银河星愿", year="2026款",
                trim="310km 乘风版", roles=["exterior_front"])

    def test_missing_file_rejected(self):
        entry = dict(self.entry, path="missing.jpg", sha256=None)
        self.write_manifest(entry)
        with self.assertRaises(VisualAssetError):
            load_manifest(self.manifest)


    def test_boolean_schema_version_rejected(self):
        self.write_manifest()
        with open(self.manifest, "r", encoding="utf-8") as stream:
            raw = json.load(stream)
        raw["schema_version"] = True
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump(raw, stream)
        with self.assertRaisesRegex(VisualAssetError, "schema_version"):
            load_manifest(self.manifest)

    def test_media_types_string_rejected(self):
        self.write_manifest()
        _, assets = load_manifest(self.manifest)
        with self.assertRaisesRegex(VisualAssetError, "media_types 必须是列表"):
            resolve_assets(
                assets, car="吉利银河星愿", year="2026款",
                trim="310km 乘风版", roles=["exterior_front"],
                media_types="image")

    def test_public_domain_may_omit_evidence(self):
        entry = dict(self.entry, rights="public_domain", rights_evidence="")
        self.write_manifest(entry)
        _, assets = load_manifest(self.manifest)
        self.assertEqual(len(assets), 1)


if __name__ == "__main__":
    unittest.main()
