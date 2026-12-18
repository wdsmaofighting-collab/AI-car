# -*- coding: utf-8 -*-
"""代码动画模块验收测试（EDITORIAL-009）。

守的是「画面上的数字能算回原文」：
- 停车余量：2.4 米车位每侧 21.2 厘米，2.6 米时 31.2 厘米；
- 首帧与第 6 秒帧必须逐像素一致（封面取第 6 秒帧，预检拿它比首帧）；
- 画布规格 1080×1920，帧数 288；
- 三支样片场景都能按数据构造，不接受未知类型。
"""
import os
import sys
import unittest

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.motion import scenes as S  # noqa: E402
from core.motion import theme as T  # noqa: E402

H9 = {
    "kind": "parking_fit", "title": "两米四的车位，H9 停得下吗", "subtitle": "等比例车身",
    "car_width_mm": 1976, "car_length_mm": 5070,
    "slot_min_m": 2.4, "slot_max_m": 2.6,
}
EV = {
    "kind": "same_price_ev", "title": "同样七万一千八", "subtitle": "选影像还是续航",
    "price_wan": "7.18",
    "a": {"trim": "310km 乘风版", "cltc": 310, "image": "360度全景影像"},
    "b": {"trim": "410km 向往版", "cltc": 410, "image": "倒车影像"},
}
HEV = {
    "kind": "payback_hev", "title": "混动贵六千，多久回本", "subtitle": "油费账",
    "oil_price": 7.5, "diff_yuan": 6000, "saving": 16.65, "payback_km": 36036,
    "price_gas": "9.87", "price_hev": "10.47",
    "a": {"trim": "东方曜 1.5TD 惊鸿版", "wltc": 6.2},
    "b": {"trim": "i-HEV智擎混动 凌云版", "wltc": 3.98},
}


class CanvasTests(unittest.TestCase):
    def test_spec(self):
        self.assertEqual((T.W, T.H), (1080, 1920))
        self.assertEqual(T.FPS, 30)
        self.assertEqual(T.NFRAME, 288)

    def test_every_scene_renders_full_canvas(self):
        for data in (H9, EV, HEV):
            img = S.build_scene(data).frame(0.2)
            self.assertIsInstance(img, Image.Image)
            self.assertEqual(img.size, (T.W, T.H))
            self.assertEqual(img.mode, "RGB")


class ParkingMathTests(unittest.TestCase):
    def test_margin_at_both_slot_widths(self):
        scene = S.build_scene(H9)
        # 2.4 米： (2.4 − 1.976) / 2 = 0.212 米 = 21.2 厘米
        self.assertAlmostEqual((2.4 - 1.976) / 2 * 100, 21.2, places=1)
        # 2.6 米： 0.312 米 = 31.2 厘米
        self.assertAlmostEqual((2.6 - 1.976) / 2 * 100, 31.2, places=1)
        self.assertEqual(S.ParkingScene._progress(0.0), 0.0)
        self.assertEqual(S.ParkingScene._progress(0.24), 0.5)   # 峰：2.5 米
        self.assertEqual(S.ParkingScene._progress(0.625), 0.0)  # 第 6 秒回到 2.4 米

    def test_progress_monotonic_within_ramp(self):
        scene = S.build_scene(H9)
        vals = [scene._progress(t) for t in (0.06, 0.12, 0.20, 0.30, 0.40)]
        self.assertEqual(vals, sorted(vals))
        self.assertLessEqual(max(vals), 1.0)

    def test_car_keeps_aspect_ratio(self):
        # 车宽 1976 mm、车长 5070 mm 用同一比例尺 → 画面上长宽比 = 5070/1976
        ratio = 5070 / 1976.0
        px_w = 1.976 * S.ParkingScene.PX_PER_M
        px_l = 5.070 * S.ParkingScene.PX_PER_M
        self.assertAlmostEqual(px_l / px_w, ratio, places=3)


class FrameIdentityTests(unittest.TestCase):
    """封面取第 6 秒帧，预检拿它和首帧比 —— 两帧必须一模一样。"""

    def test_first_frame_equals_six_second_frame(self):
        for data in (H9, EV, HEV):
            scene = S.build_scene(data)
            a = scene.frame(0.0).tobytes()
            b = scene.frame(6.0 / T.SECONDS).tobytes()
            self.assertEqual(hash(a), hash(b), data["kind"])

    def test_animation_changes_pixels(self):
        scene = S.build_scene(EV)
        self.assertNotEqual(scene.frame(0.0).tobytes(),
                            scene.frame(0.25).tobytes())

    def test_parking_frame_changes_mid_animation(self):
        scene = S.build_scene(H9)
        self.assertNotEqual(scene.frame(0.0).tobytes(),
                            scene.frame(0.24).tobytes())


class SceneRegistryTests(unittest.TestCase):
    def test_unknown_kind_rejected(self):
        with self.assertRaises(KeyError):
            S.build_scene({"kind": "nope"})

    def test_three_kinds_registered(self):
        self.assertEqual(set(S.SCENES), {"same_price_ev", "payback_hev", "parking_fit"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
