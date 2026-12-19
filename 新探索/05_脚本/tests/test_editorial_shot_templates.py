# -*- coding: utf-8 -*-
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_assets import VisualAssetError
from core.editorial.shot_templates import build_topic_shots
from core.editorial.visual_storyboard import build_visual_storyboard


class TopicShotTemplateTests(unittest.TestCase):
    def setUp(self):
        self.roles = {"hero": "exterior_front", "detail": "interior_detail",
                      "dimension": "exterior_side"}
        keys = ("hero", "price", "range", "feature", "choice", "caveat",
                "price_gap", "fuel_assumption", "cost_curve", "detail",
                "dimension", "slot_narrow", "slot_wide")
        self.script = {key: {"voiceover": "已核验口播：" + key,
                             "overlay": "画面标注：" + key,
                             "evidence_ids": ["ev-" + key]}
                       for key in keys}

    def test_all_three_templates_have_contiguous_timeline_and_evidence(self):
        for kind in ("same_price_ev", "payback_hev", "parking_fit"):
            with self.subTest(kind=kind):
                package = build_topic_shots(kind, "car-main", self.roles, self.script)
                shots = package["shots"]
                self.assertEqual(shots[0]["start_ms"], 0)
                self.assertEqual(shots[-1]["start_ms"] + shots[-1]["duration_ms"],
                                 package["duration_ms"])
                self.assertTrue(all(s["evidence_ids"] for s in shots))
                self.assertTrue(all(s["voiceover"] and s["overlay"] for s in shots))
                expected_photos = {"same_price_ev": 3, "payback_hev": 2,
                                   "parking_fit": 3}[kind]
                self.assertEqual(sum(s["visual_mode"] == "photo" for s in shots),
                                 expected_photos)
                self.assertEqual(sum(s["visual_mode"] == "graphic" for s in shots),
                                 6 - expected_photos)

    def test_photo_and_graphic_shots_alternate_for_editorial_rhythm(self):
        package = build_topic_shots("same_price_ev", "car-main", self.roles, self.script)
        modes = [s["visual_mode"] for s in package["shots"]]
        self.assertEqual(modes, ["photo", "graphic", "graphic", "photo", "photo", "graphic"])

    def test_missing_photo_role_mapping_fails_closed(self):
        with self.assertRaisesRegex(VisualAssetError, "role_bindings"):
            build_topic_shots("parking_fit", "car-main", {"hero": "front"},
                              self.script)

    def test_missing_evidence_fails_closed(self):
        script = dict(self.script)
        script["range"] = {"voiceover": "口播", "overlay": "续航"}
        with self.assertRaisesRegex(VisualAssetError, "evidence_ids"):
            build_topic_shots("same_price_ev", "car-main", self.roles, script)

    def test_empty_voiceover_fails_closed(self):
        script = dict(self.script)
        script["hero"] = {"voiceover": " ", "overlay": "实车", "evidence_ids": ["e1"]}
        with self.assertRaisesRegex(VisualAssetError, "voiceover"):
            build_topic_shots("same_price_ev", "car-main", self.roles, script)

    def test_storyboard_preserves_voiceover_overlay_and_evidence(self):
        # Minimal ready visual plan with exact photo-role bindings.
        asset = {"asset_id": "asset-1", "media_type": "image"}
        plan = {"ready": True, "subjects": [{"subject_id": "car-main",
                "ready": True, "assets": {"exterior_front": asset,
                "interior_detail": asset, "exterior_side": asset}}]}
        package = build_topic_shots("same_price_ev", "car-main", self.roles, self.script)
        timeline = build_visual_storyboard(plan, package["shots"])
        self.assertEqual(timeline["shots"][0]["voiceover"], "已核验口播：hero")
        self.assertEqual(timeline["shots"][0]["overlay"], "画面标注：hero")
        self.assertEqual(timeline["shots"][0]["evidence_ids"], ["ev-hero"])

    def test_duplicate_evidence_ids_after_whitespace_normalization_rejected(self):
        script = dict(self.script)
        script["hero"] = {"voiceover": "口播", "overlay": "实车",
                          "evidence_ids": ["ev-1", " ev-1 "]}
        with self.assertRaisesRegex(VisualAssetError, "不允许重复"):
            build_topic_shots("same_price_ev", "car-main", self.roles, script)

    def test_evidence_ids_are_trimmed_without_silent_deduplication(self):
        script = dict(self.script)
        script["hero"] = {"voiceover": "口播", "overlay": "实车",
                          "evidence_ids": [" ev-hero "]}
        package = build_topic_shots("same_price_ev", " car-main ", self.roles, script)
        self.assertEqual(package["subject_id"], "car-main")
        self.assertEqual(package["shots"][0]["evidence_ids"], ["ev-hero"])

    def test_unknown_template_rejected(self):
        with self.assertRaisesRegex(VisualAssetError, "未知选题模板"):
            build_topic_shots("made_up", "car-main", self.roles, self.script)


if __name__ == "__main__":
    unittest.main(verbosity=2)
