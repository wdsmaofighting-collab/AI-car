# -*- coding: utf-8 -*-
"""照片优先分镜时间线校验测试。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_assets import VisualAssetError
from core.editorial.visual_storyboard import build_visual_storyboard


class VisualStoryboardTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"ready": True, "subjects": [{
            "subject_id": "xingyuan", "ready": True,
            "assets": {
                "exterior_front": {"asset_id": "asset-front", "media_type": "image"},
                "interior": {"asset_id": "asset-interior", "media_type": "image"},
            },
        }]}
        self.shots = [
            {"shot_id": "open", "start_ms": 0, "duration_ms": 2500,
             "visual_mode": "photo", "subject_id": "xingyuan",
             "role": "exterior_front", "title": "先看实车"},
            {"shot_id": "data", "start_ms": 2500, "duration_ms": 1800,
             "visual_mode": "graphic", "title": "关键数据"},
            {"shot_id": "inside", "start_ms": 4300, "duration_ms": 2200,
             "visual_mode": "photo", "subject_id": "xingyuan",
             "role": "interior"},
        ]

    def test_builds_contiguous_photo_first_timeline_without_paths(self):
        result = build_visual_storyboard(self.plan, self.shots)
        self.assertEqual(result["duration_ms"], 6500)
        self.assertEqual(result["photo_shot_count"], 2)
        self.assertEqual(result["graphic_shot_count"], 1)
        self.assertEqual(result["shots"][0]["asset_id"], "asset-front")
        self.assertNotIn("path", repr(result))

    def test_rejects_gap(self):
        shots = [dict(row) for row in self.shots]
        shots[1]["start_ms"] = 2600
        with self.assertRaisesRegex(VisualAssetError, "空档或重叠"):
            build_visual_storyboard(self.plan, shots)

    def test_rejects_overlap(self):
        shots = [dict(row) for row in self.shots]
        shots[1]["start_ms"] = 2400
        with self.assertRaisesRegex(VisualAssetError, "空档或重叠"):
            build_visual_storyboard(self.plan, shots)

    def test_rejects_photo_role_not_in_plan(self):
        shots = [dict(row) for row in self.shots]
        shots[0]["role"] = "rear"
        with self.assertRaisesRegex(VisualAssetError, "缺少所需照片角色"):
            build_visual_storyboard(self.plan, shots)

    def test_rejects_video_asset_in_photo_shot(self):
        plan = {"ready": True, "subjects": [{
            "subject_id": "xingyuan", "ready": True,
            "assets": {"exterior_front": {"asset_id": "clip", "media_type": "video"}},
        }]}
        shots = [dict(self.shots[0])]
        with self.assertRaisesRegex(VisualAssetError, "不是 image"):
            build_visual_storyboard(plan, shots)

    def test_rejects_duplicate_shot_id(self):
        shots = [dict(row) for row in self.shots]
        shots[1]["shot_id"] = "open"
        with self.assertRaisesRegex(VisualAssetError, "镜头 ID 重复"):
            build_visual_storyboard(self.plan, shots)

    def test_rejects_graphic_with_fake_photo_binding(self):
        shots = [dict(row) for row in self.shots]
        shots[1]["subject_id"] = "xingyuan"
        with self.assertRaisesRegex(VisualAssetError, "不得伪装绑定"):
            build_visual_storyboard(self.plan, shots)

    def test_rejects_unknown_photo_motion(self):
        shots = [dict(self.shots[0], motion="spin")]
        with self.assertRaisesRegex(VisualAssetError, "photo motion 不支持"):
            build_visual_storyboard(self.plan, shots)

    def test_evidence_ids_are_trimmed_and_normalized_unique(self):
        shots = [dict(row) for row in self.shots]
        shots[0]["evidence_ids"] = [" ev-1 ", "ev-2"]
        result = build_visual_storyboard(self.plan, shots)
        self.assertEqual(result["shots"][0]["evidence_ids"], ["ev-1", "ev-2"])
        shots[0]["evidence_ids"] = ["ev-1", " ev-1 "]
        with self.assertRaisesRegex(VisualAssetError, "重复元素"):
            build_visual_storyboard(self.plan, shots)

    def test_rejects_bool_duration(self):
        shots = [dict(row) for row in self.shots]
        shots[0]["duration_ms"] = True
        with self.assertRaisesRegex(VisualAssetError, "正整数"):
            build_visual_storyboard(self.plan, shots)


if __name__ == "__main__":
    unittest.main(verbosity=2)
