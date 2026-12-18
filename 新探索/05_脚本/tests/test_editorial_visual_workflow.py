# -*- coding: utf-8 -*-
"""渲染前视觉工作流集成测试。"""
import json
import os
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_assets import VisualAssetError
from core.editorial.visual_workflow import build_visual_package, render_photo_shot_frame


class VisualWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ai_car_visual_workflow_")
        self.root = os.path.join(self.tmp.name, "assets")
        os.makedirs(self.root)
        Image.new("RGB", (320, 180), (25, 90, 160)).save(os.path.join(self.root, "front.png"))
        self.manifest = os.path.join(self.tmp.name, "manifest.json")
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump({
                "schema_version": 1, "asset_root": "assets",
                "assets": [{
                    "asset_id": "front-01", "car": "测试车型", "year": "2026款",
                    "trim": "测试配置", "role": "exterior_front",
                    "media_type": "image", "path": "front.png",
                    "source": "test fixture", "rights": "user_owned",
                    "rights_evidence": "test authorization",
                }],
            }, stream, ensure_ascii=False)
        self.subjects = [{
            "subject_id": "car-a", "car": "测试车型", "year": "2026款",
            "trim": "测试配置", "required_roles": ["exterior_front"],
        }]
        self.shots = [{
            "shot_id": "hero", "start_ms": 0, "duration_ms": 3000,
            "visual_mode": "photo", "subject_id": "car-a",
            "role": "exterior_front", "title": "实车开场",
        }]

    def tearDown(self):
        self.tmp.cleanup()

    def test_builds_ready_package_and_decodes_only_used_photo(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        self.assertTrue(package["ready"])
        self.assertEqual(package["storyboard"]["duration_ms"], 3000)
        self.assertEqual(list(package["images"]), ["front-01"])
        self.assertEqual(package["images"]["front-01"].mode, "RGB")
        self.assertEqual(package["images"]["front-01"].size, (320, 180))

    def test_renders_frame_from_photo_shot_motion_preset(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        frame = render_photo_shot_frame(package, "hero", 0.5, (360, 640))
        self.assertEqual(frame.size, (360, 640))
        self.assertEqual(frame.mode, "RGB")

    def test_rejects_graphic_shot_frame_request(self):
        shots = [dict(self.shots[0], visual_mode="graphic")]
        shots[0].pop("subject_id")
        shots[0].pop("role")
        package = build_visual_package(self.manifest, self.subjects, shots)
        with self.assertRaisesRegex(VisualAssetError, "不是 photo 镜头"):
            render_photo_shot_frame(package, "hero", 0.5, (360, 640))

    def test_fails_closed_when_required_photo_missing(self):
        subjects = [dict(self.subjects[0], required_roles=["exterior_front", "interior"])]
        with self.assertRaisesRegex(VisualAssetError, "素材计划未就绪"):
            build_visual_package(self.manifest, subjects, self.shots)

    def test_rejects_storyboard_photo_role_not_declared_by_subject(self):
        shots = [dict(self.shots[0], role="interior")]
        with self.assertRaisesRegex(VisualAssetError, "缺少所需照片角色"):
            build_visual_package(self.manifest, self.subjects, shots)


if __name__ == "__main__":
    unittest.main(verbosity=2)
