# -*- coding: utf-8 -*-
"""视觉素材计划到渲染媒体的安全接入测试。"""
import json
import os
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_assets import VisualAsset, VisualAssetError, load_manifest
from core.editorial.visual_plan import build_visual_plan
from core.editorial.visual_media import (
    cover_crop, open_image_asset, paste_photo_panel, photo_motion_frame, resolve_plan_assets,
)


class VisualMediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ai_car_visual_media_")
        self.root = os.path.join(self.tmp.name, "assets")
        os.makedirs(self.root)
        self.manifest = os.path.join(self.tmp.name, "manifest.json")
        self.image_path = os.path.join(self.root, "front.png")
        Image.new("RGB", (640, 360), (20, 80, 140)).save(self.image_path)
        self.entries = [{
            "asset_id": "wish-front", "car": "吉利银河星愿",
            "year": "2026款", "trim": "310km乘风版",
            "role": "exterior_front", "media_type": "image",
            "path": "front.png", "source": "测试夹具",
            "rights": "user_owned", "rights_evidence": "测试授权",
        }]
        self.write_manifest()

    def tearDown(self):
        self.tmp.cleanup()

    def write_manifest(self):
        with open(self.manifest, "w", encoding="utf-8") as stream:
            json.dump({"schema_version": 1, "asset_root": "assets",
                       "assets": self.entries}, stream, ensure_ascii=False)

    def build_plan(self):
        return build_visual_plan(self.manifest, [{
            "subject_id": "car-a", "car": "吉利银河星愿", "year": "2026款",
            "trim": "310km乘风版", "required_roles": ["exterior_front"],
        }])

    def test_resolve_plan_reloads_manifest_by_asset_id(self):
        plan = self.build_plan()
        resolved = resolve_plan_assets(self.manifest, plan)
        self.assertEqual(list(resolved), ["wish-front"])
        self.assertEqual(resolved["wish-front"].path, os.path.realpath(self.image_path))

    def test_resolve_plan_rejects_unready_plan(self):
        plan = self.build_plan()
        plan["ready"] = False
        with self.assertRaisesRegex(VisualAssetError, "未就绪"):
            resolve_plan_assets(self.manifest, plan)

    def test_resolve_plan_rejects_tampered_vehicle_identity(self):
        plan = self.build_plan()
        plan["subjects"][0]["trim"] = "410km向往版"
        with self.assertRaisesRegex(VisualAssetError, "身份与当前 manifest 不一致"):
            resolve_plan_assets(self.manifest, plan)

    def test_resolve_plan_rejects_tampered_path(self):
        plan = self.build_plan()
        plan["subjects"][0]["assets"]["exterior_front"]["path"] = "../outside.png"
        with self.assertRaisesRegex(VisualAssetError, "相对路径已变化"):
            resolve_plan_assets(self.manifest, plan)

    def test_resolve_plan_rejects_tampered_rights_metadata(self):
        plan = self.build_plan()
        plan["subjects"][0]["assets"]["exterior_front"]["rights"] = "unknown"
        with self.assertRaisesRegex(VisualAssetError, "证据元数据已变化"):
            resolve_plan_assets(self.manifest, plan)

    def test_resolve_plan_rejects_stale_asset_id(self):
        plan = self.build_plan()
        plan["subjects"][0]["assets"]["exterior_front"]["asset_id"] = "removed-id"
        with self.assertRaisesRegex(VisualAssetError, "不存在的素材 ID"):
            resolve_plan_assets(self.manifest, plan)

    def test_open_image_asset_decodes_to_rgb(self):
        _, assets = load_manifest(self.manifest)
        image = open_image_asset(assets[0])
        self.assertEqual(image.mode, "RGB")
        self.assertEqual(image.size, (640, 360))

    def test_open_image_asset_rejects_corrupt_image(self):
        corrupt = os.path.join(self.root, "broken.jpg")
        with open(corrupt, "wb") as stream:
            stream.write(b"not-an-image")
        entry = dict(self.entries[0], asset_id="broken", path="broken.jpg")
        self.entries.append(entry)
        self.write_manifest()
        _, assets = load_manifest(self.manifest)
        broken = next(item for item in assets if item.asset_id == "broken")
        with self.assertRaisesRegex(VisualAssetError, "无法解码"):
            open_image_asset(broken)

    def test_open_image_asset_rejects_video(self):
        video = VisualAsset(
            asset_id="clip", car="吉利银河星愿", year="2026款",
            trim="310km乘风版", role="driving", media_type="video",
            path=self.image_path, source="test", rights="user_owned",
            rights_evidence="test")
        with self.assertRaisesRegex(VisualAssetError, "只支持 image"):
            open_image_asset(video)

    def test_open_image_asset_rejects_pixel_limit(self):
        _, assets = load_manifest(self.manifest)
        with self.assertRaisesRegex(VisualAssetError, "像素超过安全上限"):
            open_image_asset(assets[0], max_pixels=100)

    def test_cover_crop_outputs_exact_canvas(self):
        source = Image.new("RGB", (640, 360), (1, 2, 3))
        result = cover_crop(source, (1080, 1920))
        self.assertEqual(result.size, (1080, 1920))
        self.assertEqual(result.mode, "RGB")

    def test_paste_photo_panel_composites_photo_inside_box(self):
        canvas = Image.new("RGB", (200, 160), (0, 0, 0))
        photo = Image.new("RGB", (100, 100), (240, 10, 20))
        result = paste_photo_panel(canvas, photo, (20, 30, 180, 130), radius=12)
        self.assertIs(result, canvas)
        self.assertEqual(canvas.getpixel((100, 80)), (240, 10, 20))
        self.assertEqual(canvas.getpixel((0, 0)), (0, 0, 0))

    def test_paste_photo_panel_rejects_out_of_bounds(self):
        canvas = Image.new("RGB", (20, 20))
        with self.assertRaisesRegex(VisualAssetError, "超出画布"):
            paste_photo_panel(canvas, Image.new("RGB", (5, 5)), (10, 10, 30, 30))

    def test_photo_motion_frame_returns_exact_rgb_frame(self):
        source = Image.new("RGB", (640, 360), (10, 20, 30))
        frame = photo_motion_frame(source, (360, 640), 0.5, motion="push_in")
        self.assertEqual(frame.size, (360, 640))
        self.assertEqual(frame.mode, "RGB")

    def test_photo_motion_frame_rejects_invalid_progress(self):
        with self.assertRaisesRegex(VisualAssetError, "progress 必须在"):
            photo_motion_frame(Image.new("RGB", (20, 20)), (10, 10), 1.1)

    def test_photo_motion_frame_rejects_unknown_motion(self):
        with self.assertRaisesRegex(VisualAssetError, "不支持的 photo motion"):
            photo_motion_frame(Image.new("RGB", (20, 20)), (10, 10), 0.5, motion="spin")

    def test_cover_crop_rejects_invalid_size(self):
        with self.assertRaisesRegex(VisualAssetError, "size 必须"):
            cover_crop(Image.new("RGB", (10, 10)), (0, 20))


if __name__ == "__main__":
    unittest.main(verbosity=2)
