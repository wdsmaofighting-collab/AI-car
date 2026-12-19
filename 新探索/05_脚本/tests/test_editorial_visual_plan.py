# -*- coding: utf-8 -*-
"""分镜素材规划适配层测试。"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_assets import VisualAssetError  # noqa: E402
from core.editorial.visual_plan import build_visual_plan  # noqa: E402


class VisualPlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ai_car_visual_plan_")
        self.root = os.path.join(self.tmp.name, "assets")
        os.makedirs(self.root)
        self.manifest = os.path.join(self.tmp.name, "manifest.json")
        self.entries = []
        for asset_id, car, year, trim, role, filename in (
            ("wish-front", "吉利银河星愿", "2026款", "310km乘风版",
             "exterior_front", "wish.jpg"),
            ("xingrui-front", "吉利星瑞", "2026款", "2.0TD尊贵型",
             "exterior_front", "xingrui.jpg"),
        ):
            path = os.path.join(self.root, "sub", filename)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as stream:
                stream.write(asset_id.encode("utf-8"))
            self.entries.append({
                "asset_id": asset_id, "car": car, "year": year, "trim": trim,
                "role": role, "media_type": "image", "path": "sub/" + filename,
                "source": "测试夹具", "rights": "user_owned",
                "rights_evidence": "测试中明确授权",
            })
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump({"schema_version": 1, "asset_root": "assets",
                       "assets": self.entries}, stream, ensure_ascii=False)

    def tearDown(self):
        self.tmp.cleanup()

    def test_exact_subject_asset_is_planned(self):
        plan = build_visual_plan(self.manifest, [{
            "subject_id": "main-car", "car": "吉利银河星愿", "year": "2026款",
            "trim": "310km乘风版", "required_roles": ["exterior_front"],
        }])
        self.assertTrue(plan["ready"])
        self.assertEqual(plan["subjects"][0]["assets"]["exterior_front"]["asset_id"],
                         "wish-front")

    def test_planned_asset_path_is_relative_and_does_not_leak_manifest_root(self):
        plan = build_visual_plan(self.manifest, [{
            "subject_id": "main-car", "car": "吉利银河星愿", "year": "2026款",
            "trim": "310km乘风版", "required_roles": ["exterior_front"],
        }])
        asset_path = plan["subjects"][0]["assets"]["exterior_front"]["path"]
        self.assertFalse(os.path.isabs(asset_path))
        self.assertNotIn(self.tmp.name, repr(plan))

    def test_plan_declares_manifest_asset_root_as_path_base(self):
        plan = build_visual_plan(self.manifest, [{
            "subject_id": "main-car", "car": "吉利银河星愿", "year": "2026款",
            "trim": "310km乘风版", "required_roles": ["exterior_front"],
        }])
        self.assertEqual(plan["asset_root_ref"], "manifest.asset_root")
        self.assertEqual(plan["asset_path_base"], "manifest_asset_root")
        path = plan["subjects"][0]["assets"]["exterior_front"]["path"]
        self.assertNotIn("\\\\", path)
        self.assertEqual(path, "sub/wish.jpg")

    def test_mixed_subject_readiness_is_false(self):
        plan = build_visual_plan(self.manifest, [
            {"subject_id": "ready", "car": "吉利银河星愿", "year": "2026款",
             "trim": "310km乘风版", "required_roles": ["exterior_front"]},
            {"subject_id": "missing", "car": "吉利银河星愿", "year": "2026款",
             "trim": "410km向往版", "required_roles": ["exterior_front"]},
        ])
        self.assertTrue(plan["subjects"][0]["ready"])
        self.assertFalse(plan["subjects"][1]["ready"])
        self.assertFalse(plan["ready"])

    def test_wrong_trim_stays_missing_without_fallback(self):
        plan = build_visual_plan(self.manifest, [{
            "subject_id": "main-car", "car": "吉利银河星愿", "year": "2026款",
            "trim": "410km向往版", "required_roles": ["exterior_front"],
        }])
        self.assertFalse(plan["ready"])
        self.assertEqual(plan["subjects"][0]["missing_roles"], ["exterior_front"])
        self.assertEqual(plan["subjects"][0]["assets"], {})

    def test_duplicate_subject_id_rejected(self):
        subject = {"subject_id": "same", "car": "吉利银河星愿", "year": "2026款",
                   "trim": "310km乘风版", "required_roles": ["exterior_front"]}
        with self.assertRaisesRegex(VisualAssetError, "主体 ID 重复"):
            build_visual_plan(self.manifest, [subject, subject])

    def test_missing_vehicle_identity_rejected(self):
        with self.assertRaisesRegex(VisualAssetError, "缺少明确的 trim"):
            build_visual_plan(self.manifest, [{
                "subject_id": "main-car", "car": "吉利银河星愿", "year": "2026款",
                "required_roles": ["exterior_front"],
            }])

    def test_empty_subjects_rejected(self):
        with self.assertRaisesRegex(VisualAssetError, "subjects 不能为空"):
            build_visual_plan(self.manifest, [])

    def test_duplicate_required_roles_rejected(self):
        with self.assertRaisesRegex(VisualAssetError, "required_roles 不允许重复"):
            build_visual_plan(self.manifest, [{
                "subject_id": "main-car", "car": "吉利银河星愿", "year": "2026款",
                "trim": "310km乘风版",
                "required_roles": ["exterior_front", "exterior_front"],
            }])

    def test_string_subject_list_rejected(self):
        with self.assertRaisesRegex(VisualAssetError, "subjects 必须是主体对象列表"):
            build_visual_plan(self.manifest, "not-a-list")


if __name__ == "__main__":
    unittest.main(verbosity=2)
