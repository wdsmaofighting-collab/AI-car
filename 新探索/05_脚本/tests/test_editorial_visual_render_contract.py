# -*- coding: utf-8 -*-
"""视频输出契约只读预检测试；不创建媒体、不调用 FFmpeg。"""
import os
import sys
import unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_render_contract import validate_render_contract


class VisualRenderContractTests(unittest.TestCase):
    def setUp(self):
        self.review = {"ready": True, "legal_authorization_verified": False,
                       "rendered": False, "files_modified": False}
        self.storyboard = {"duration_ms": 27000,
                           "shots": [{"shot_id": "hero", "start_ms": 0, "duration_ms": 27000}]}
        self.profile = {"schema_version": 1, "width": 1080, "height": 1920,
                        "fps_num": 30, "fps_den": 1, "audio_sample_rate": 48000,
                        "video_codec": "h264", "pixel_format": "yuv420p",
                        "max_duration_ms": 60000,
                        "safe_area": {"top": 8, "bottom": 14, "left": 6, "right": 6}}

    def validate(self, **changes):
        profile = dict(self.profile)
        profile.update(changes)
        return validate_render_contract(self.review, self.storyboard, profile)

    def test_valid_portrait_profile_is_ready_but_never_authorizes_render(self):
        result = self.validate()
        self.assertTrue(result["ready"])
        self.assertFalse(result["render_authorized"])
        self.assertFalse(result["legal_authorization_verified"])
        self.assertFalse(result["rendered"])
        self.assertFalse(result["files_modified"])
        self.assertEqual((result["width"], result["height"]), (1080, 1920))

    def test_landscape_profile_is_supported(self):
        self.assertTrue(self.validate(width=1920, height=1080)["ready"])

    def test_review_gate_failure_blocks_contract(self):
        review = dict(self.review, ready=False)
        result = validate_render_contract(review, self.storyboard, self.profile)
        self.assertFalse(result["ready"])
        self.assertIn("human_review_gate_not_ready", result["issues"])

    def test_true_legal_authorization_claim_is_rejected(self):
        review = dict(self.review, legal_authorization_verified=True)
        result = validate_render_contract(review, self.storyboard, self.profile)
        self.assertFalse(result["ready"])
        self.assertIn("legal_authorization_flag_must_remain_false", result["issues"])

    def test_odd_dimensions_are_rejected(self):
        self.assertIn("render_dimensions_must_be_even", self.validate(width=1079)["issues"])

    def test_unsupported_dimensions_are_rejected(self):
        self.assertIn("render_dimensions_unsupported",
                      self.validate(width=1440, height=2560)["issues"])

    def test_unsupported_fps_is_rejected(self):
        self.assertIn("render_fps_unsupported",
                      self.validate(fps_num=29, fps_den=1)["issues"])

    def test_unsupported_codec_and_pixel_format_are_rejected(self):
        result = self.validate(video_codec="vp9", pixel_format="rgba")
        self.assertIn("video_codec_unsupported", result["issues"])
        self.assertIn("pixel_format_unsupported", result["issues"])

    def test_storyboard_duration_limit_is_enforced(self):
        self.assertIn("storyboard_exceeds_max_duration",
                      self.validate(max_duration_ms=10000)["issues"])

    def test_invalid_audio_rate_is_rejected(self):
        self.assertIn("audio_sample_rate_unsupported",
                      self.validate(audio_sample_rate=32000)["issues"])

    def test_safe_area_cannot_collapse_usable_region(self):
        result = self.validate(safe_area={"top": 40, "bottom": 40, "left": 6, "right": 6})
        self.assertIn("safe_area_usable_region_empty", result["issues"])

    def test_boolean_is_not_accepted_as_integer_dimension(self):
        self.assertIn("render_dimensions_invalid", self.validate(width=True)["issues"])

    def test_missing_profile_fields_fail_closed(self):
        profile = dict(self.profile)
        profile.pop("fps_num")
        result = validate_render_contract(self.review, self.storyboard, profile)
        self.assertFalse(result["ready"])
        self.assertIn("render_profile_fields_missing", result["issues"])

    def test_invalid_storyboard_fails_closed(self):
        result = validate_render_contract(self.review, {"duration_ms": 0, "shots": []}, self.profile)
        self.assertFalse(result["ready"])
        self.assertIn("storyboard_duration_invalid", result["issues"])
        self.assertIn("storyboard_shots_invalid", result["issues"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
