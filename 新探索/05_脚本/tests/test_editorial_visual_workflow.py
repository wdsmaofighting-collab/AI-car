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
from core.editorial.visual_workflow import (build_visual_package, render_photo_shot_frame,
                                             render_storyboard_frame, EditorialStoryboardScene)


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

    def test_photo_shot_uses_its_bound_asset_not_first_package_image(self):
        second_path = os.path.join(self.root, "second.png")
        Image.new("RGB", (320, 180), (0, 0, 200)).save(second_path)
        with open(self.manifest, "r", encoding="utf-8") as stream:
            manifest = json.load(stream)
        manifest["assets"].append({
            "asset_id": "front-02", "car": "另一测试车型", "year": "2026款",
            "trim": "另一配置", "role": "exterior_front",
            "media_type": "image", "path": "second.png",
            "source": "test fixture", "rights": "user_owned",
            "rights_evidence": "test authorization",
        })
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump(manifest, stream, ensure_ascii=False)
        subjects = self.subjects + [{
            "subject_id": "car-b", "car": "另一测试车型", "year": "2026款",
            "trim": "另一配置", "required_roles": ["exterior_front"],
        }]
        shots = self.shots + [{
            "shot_id": "second", "start_ms": 3000, "duration_ms": 3000,
            "visual_mode": "photo", "subject_id": "car-b",
            "role": "exterior_front", "title": "第二辆车",
        }]
        package = build_visual_package(self.manifest, subjects, shots)
        frame = render_photo_shot_frame(package, "second", 0.5, (120, 120))
        self.assertEqual(frame.getpixel((60, 60)), (0, 0, 200))


    def test_timeline_router_renders_photo_at_absolute_time(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        frame = render_storyboard_frame(package, 1500, (360, 640))
        self.assertEqual(frame.size, (360, 640))
        self.assertEqual(frame.mode, "RGB")

    def test_timeline_router_dispatches_graphic_renderer(self):
        shots = [{"shot_id": "chart", "start_ms": 0, "duration_ms": 2000,
                  "visual_mode": "graphic", "title": "数据图"}]
        package = build_visual_package(self.manifest, self.subjects, shots)
        seen = {}
        def graphic_renderer(shot, progress, size):
            seen.update({"shot_id": shot["shot_id"], "progress": progress})
            return Image.new("RGBA", size, (10, 20, 30, 255))
        frame = render_storyboard_frame(package, 1000, (320, 180),
                                        graphic_renderer=graphic_renderer)
        self.assertEqual(frame.mode, "RGB")
        self.assertEqual(frame.size, (320, 180))
        self.assertEqual(seen, {"shot_id": "chart", "progress": 0.5})

    def test_timeline_router_requires_graphic_renderer(self):
        shots = [{"shot_id": "chart", "start_ms": 0, "duration_ms": 2000,
                  "visual_mode": "graphic"}]
        package = build_visual_package(self.manifest, self.subjects, shots)
        with self.assertRaisesRegex(VisualAssetError, "必须提供 graphic_renderer"):
            render_storyboard_frame(package, 100, (320, 180))

    def test_timeline_router_rejects_wrong_graphic_renderer_size(self):
        shots = [{"shot_id": "chart", "start_ms": 0, "duration_ms": 2000,
                  "visual_mode": "graphic"}]
        package = build_visual_package(self.manifest, self.subjects, shots)
        def wrong_size_renderer(_shot, _progress, _size):
            return Image.new("RGB", (10, 10))
        with self.assertRaisesRegex(VisualAssetError, "指定尺寸"):
            render_storyboard_frame(
                package, 1000, (320, 180),
                graphic_renderer=wrong_size_renderer)

    def test_timeline_router_rejects_out_of_range_time(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        with self.assertRaisesRegex(VisualAssetError, "超出分镜时间线范围"):
            render_storyboard_frame(package, 3000, (360, 640))

    def test_timeline_router_rejects_boolean_time(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        with self.assertRaisesRegex(VisualAssetError, "非负整数"):
            render_storyboard_frame(package, True, (360, 640))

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

    def test_editorial_scene_adapter_renders_whole_photo_timeline(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        scene = EditorialStoryboardScene(package, (360, 640))
        self.assertEqual(scene.duration_ms, 3000)
        self.assertEqual(scene.frame(0.0).size, (360, 640))
        self.assertEqual(scene.frame(1.0).size, (360, 640))

    def test_editorial_scene_adapter_requires_graphic_renderer_up_front(self):
        shots = [{"shot_id": "chart", "start_ms": 0, "duration_ms": 2000, "visual_mode": "graphic"}]
        package = build_visual_package(self.manifest, self.subjects, shots)
        with self.assertRaisesRegex(VisualAssetError, "必须提供 graphic_renderer"):
            EditorialStoryboardScene(package, (320, 180))

    def test_editorial_scene_adapter_maps_progress_to_graphic_timeline(self):
        shots = [{"shot_id": "chart", "start_ms": 0, "duration_ms": 2000, "visual_mode": "graphic"}]
        package = build_visual_package(self.manifest, self.subjects, shots)
        calls = []
        def renderer(shot, progress, size):
            calls.append((shot["shot_id"], progress))
            return Image.new("RGB", size, (50, 60, 70))
        scene = EditorialStoryboardScene(package, (320, 180), graphic_renderer=renderer)
        self.assertEqual(scene.frame(0.25).size, (320, 180))
        self.assertEqual(calls, [("chart", 0.25)])

    def test_editorial_scene_adapter_rejects_nan_progress(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        scene = EditorialStoryboardScene(package, (360, 640))
        with self.assertRaisesRegex(VisualAssetError, "有限"):
            scene.frame(float("nan"))

    def test_editorial_scene_adapter_validates_timeline_and_photo_assets_up_front(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        broken = dict(package)
        storyboard = dict(package["storyboard"])
        broken_shots = [dict(row) for row in storyboard["shots"]]
        broken_shots[1]["start_ms"] += 1
        storyboard["shots"] = broken_shots
        broken["storyboard"] = storyboard
        with self.assertRaisesRegex(VisualAssetError, "时间线不连续"):
            EditorialStoryboardScene(broken, (360, 640))
        broken = dict(package)
        broken_images = dict(package["images"])
        broken_images.clear()
        broken["images"] = broken_images
        with self.assertRaisesRegex(VisualAssetError, "照片素材未解码"):
            EditorialStoryboardScene(broken, (360, 640))

    def test_editorial_scene_adapter_rejects_duration_mismatch(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        broken = dict(package)
        storyboard = dict(package["storyboard"])
        storyboard["duration_ms"] += 1
        broken["storyboard"] = storyboard
        with self.assertRaisesRegex(VisualAssetError, "总时长"):
            EditorialStoryboardScene(broken, (360, 640))

    def test_editorial_scene_adapter_rejects_invalid_progress(self):
        package = build_visual_package(self.manifest, self.subjects, self.shots)
        scene = EditorialStoryboardScene(package, (360, 640))
        with self.assertRaisesRegex(VisualAssetError, "progress"):
            scene.frame(True)
        with self.assertRaisesRegex(VisualAssetError, "progress"):
            scene.frame(1.01)


if __name__ == "__main__":
    unittest.main(verbosity=2)
