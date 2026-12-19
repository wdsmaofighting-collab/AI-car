# -*- coding: utf-8 -*-
"""真实车型照片与既有数据场景的合成测试。"""
import os
import sys
import unittest

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_assets import VisualAssetError
from core.motion.photo_composition import compose_scene_with_photo, PhotoCompositeScene


class FakeScene:
    def __init__(self, size=(400, 700)):
        self.size = size
        self.calls = []

    def frame(self, t):
        self.calls.append(t)
        return Image.new("RGB", self.size, (20, 30, 40))


class PhotoCompositionTests(unittest.TestCase):
    def setUp(self):
        self.scene = FakeScene()
        self.photo = Image.new("RGB", (640, 420), (180, 90, 30))

    def test_composes_real_photo_into_explicit_scene_region(self):
        frame = compose_scene_with_photo(
            self.scene, self.photo, 1.25, (40, 60, 360, 360),
            photo_progress=0.5, motion="push_in")
        self.assertEqual(frame.size, (400, 700))
        self.assertEqual(frame.mode, "RGB")
        self.assertEqual(self.scene.calls, [1.25])
        self.assertEqual(frame.getpixel((200, 200)), (180, 90, 30))
        self.assertEqual(self.photo.size, (640, 420))

    def test_photo_motion_changes_between_early_and_late_progress(self):
        gradient = Image.new("RGB", (640, 420))
        pixels = gradient.load()
        for y in range(420):
            for x in range(640):
                pixels[x, y] = (x % 256, y % 256, (x + y) % 256)
        early = compose_scene_with_photo(
            FakeScene(), gradient, 0.0, (40, 60, 360, 360),
            photo_progress=0.2, motion="push_in")
        late = compose_scene_with_photo(
            FakeScene(), gradient, 0.0, (40, 60, 360, 360),
            photo_progress=0.8, motion="push_in")
        early_region = early.crop((40, 60, 360, 360)).tobytes()
        late_region = late.crop((40, 60, 360, 360)).tobytes()
        self.assertNotEqual(
            early_region, late_region,
            "Ken Burns 运镜必须随进度改变照片区域画面")

    def test_scene_output_is_normalized_to_rgb(self):
        class RGBAFakeScene(FakeScene):
            def frame(self, t):
                return Image.new("RGBA", self.size, (1, 2, 3, 255))
        frame = compose_scene_with_photo(
            RGBAFakeScene(), self.photo, 0.0, (10, 10, 100, 100))
        self.assertEqual(frame.mode, "RGB")

    def test_rejects_invalid_photo_region(self):
        with self.assertRaisesRegex(VisualAssetError, "photo_box"):
            compose_scene_with_photo(self.scene, self.photo, 0.0, (-1, 0, 100, 100))

    def test_rejects_scene_without_frame_method(self):
        with self.assertRaisesRegex(VisualAssetError, "scene 必须提供"):
            compose_scene_with_photo(object(), self.photo, 0.0, (0, 0, 100, 100))

    def test_rejects_non_image_photo(self):
        with self.assertRaisesRegex(VisualAssetError, "photo 必须"):
            compose_scene_with_photo(self.scene, "not-image", 0.0, (0, 0, 100, 100))


    def test_adapter_matches_render_video_scene_frame_contract(self):
        adapter = PhotoCompositeScene(
            self.scene, self.photo, (40, 60, 360, 360), motion="pan_left")
        frame = adapter.frame(0.5)
        self.assertEqual(frame.size, (400, 700))
        self.assertEqual(frame.mode, "RGB")
        self.assertEqual(self.scene.calls, [0.5])

    def test_adapter_rejects_progress_outside_render_contract(self):
        adapter = PhotoCompositeScene(
            self.scene, self.photo, (40, 60, 360, 360))
        with self.assertRaisesRegex(VisualAssetError, "progress"):
            adapter.frame(1.1)

    def test_adapter_does_not_mutate_original_photo(self):
        before = self.photo.tobytes()
        adapter = PhotoCompositeScene(
            self.scene, self.photo, (40, 60, 360, 360))
        adapter.frame(0.75)
        self.assertEqual(self.photo.tobytes(), before)

    def test_rejects_invalid_border_parameters(self):
        with self.assertRaisesRegex(VisualAssetError, "border_width"):
            compose_scene_with_photo(
                self.scene, self.photo, 0.0, (0, 0, 100, 100), border_width=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
