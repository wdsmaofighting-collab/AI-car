# -*- coding: utf-8 -*-
"""代码动画模块验收测试（EDITORIAL-009 / 009-R1）。

守的是「画面上的数字能算回原文」：
- 停车余量：2.4 米车位每侧 21.2 厘米，2.6 米时 31.2 厘米，每侧多 10 厘米；
- 车身长宽必须同一个比例尺，且**用实际绘制出的像素边界框**验证，不看公式；
- 关键数字在时间轴上至少稳定显示 45 帧（R1 新增）；
- 首帧与第 6 秒帧必须逐像素一致（封面取第 6 秒帧，预检拿它比首帧）；
- 星瑞两条「累计用车成本」曲线在回本里程处真正相交（R1 重画）。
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

CAR_FILL = (58, 72, 92)


def _car_bbox(img):
    """扫描画面里车身填充色的边界框（真实像素，不是公式）。"""
    px = img.load()
    w, h = img.size
    xs, ys = [], []
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            if px[x, y] == CAR_FILL:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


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


class ParkingProportionTests(unittest.TestCase):
    """R1 问题 1：车长车宽必须同一个 scale，且用实际绘制边界框验证。"""

    def test_bbox_matches_real_aspect(self):
        scene = S.build_scene(H9)
        bbox = _car_bbox(scene.frame(0.0))
        self.assertIsNotNone(bbox)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        drawn = h / float(w)
        real = 5070.0 / 1976.0
        self.assertLess(abs(drawn - real) / real, 0.02,
                        "车身实际绘制长宽比 %.3f 与真实 %.3f 偏差过大" % (drawn, real))

    def test_car_size_independent_of_slot(self):
        """车位从 2.4 撑到 2.6，车身像素尺寸必须完全不变。"""
        scene = S.build_scene(H9)
        a = _car_bbox(scene.frame(0.0))        # 2.4 米
        b = _car_bbox(scene.frame(3.6 / T.SECONDS))   # 2.6 米（稳定段）
        self.assertEqual(a, b, "车位变化时车身不应改变尺寸")

    def test_layout_uses_single_scale(self):
        scene = S.build_scene(H9)
        geo = scene.layout(0.0)
        self.assertAlmostEqual(geo["car_w"], 1.976 * scene.PX_PER_M, places=3)
        self.assertAlmostEqual(geo["car_h"], 5.070 * scene.PX_PER_M, places=3)
        self.assertLessEqual(geo["car_h"], scene.SLOT_H)

    def test_oversize_car_rejected_instead_of_squashed(self):
        data = dict(H9)
        data["car_length_mm"] = 9000
        with self.assertRaises(ValueError):
            S.build_scene(data).layout(0.0)


class ParkingTimelineTests(unittest.TestCase):
    """R1 问题 2：21.2 / 31.2 各至少稳定 45 帧；每侧多 10 厘米。"""

    def _margins(self):
        scene = S.build_scene(H9)
        out = []
        for i in range(T.NFRAME):
            g = scene._progress(i / float(T.NFRAME))
            out.append(round(scene.layout(g)["margin_m"] * 100, 1))
        return out

    def test_hold_frames(self):
        margins = self._margins()
        hold_212 = sum(1 for v in margins if abs(v - 21.2) < 0.05)
        hold_312 = sum(1 for v in margins if abs(v - 31.2) < 0.05)
        self.assertGreaterEqual(hold_212, 45, "21.2 厘米稳定帧不足：%d" % hold_212)
        self.assertGreaterEqual(hold_312, 45, "31.2 厘米稳定帧不足：%d" % hold_312)

    def test_segment_boundaries(self):
        scene = S.build_scene(H9)
        f = lambda sec: round(scene.layout(scene._progress(sec / T.SECONDS))["margin_m"] * 100, 1)
        self.assertEqual(f(0.0), 21.2)
        self.assertEqual(f(1.2), 21.2)
        self.assertEqual(f(2.8), 31.2)
        self.assertEqual(f(4.6), 31.2)
        self.assertEqual(f(5.8), 21.2)
        self.assertEqual(f(9.5), 21.2)

    def test_hold_is_flat_not_drifting(self):
        """稳定段内必须是常数，不能缓慢漂移（漂移会导致「一闪而过」）。"""
        margins = self._margins()
        seg_212 = margins[174:288]      # 5.8s→9.6s
        self.assertEqual(len(set(seg_212)), 1)
        seg_312 = margins[85:137]       # 2.83s~4.53s
        self.assertEqual(len(set(seg_312)), 1)

    def test_plus_ten_cm(self):
        scene = S.build_scene(H9)
        a = scene.layout(0.0)["margin_m"]
        b = scene.layout(1.0)["margin_m"]
        self.assertAlmostEqual((b - a) * 100, 10.0, places=6)


class PaybackCurveTests(unittest.TestCase):
    """R1 问题 3：混动成本 = 指导价差 + 油费，两条线在回本里程真正相交。"""

    def test_costs_equal_at_payback(self):
        scene = S.build_scene(HEV)
        gas, hev = scene.cost_at(scene.d["payback_km"])
        self.assertAlmostEqual(gas, hev, delta=1.0)

    def test_sign_flips_around_payback(self):
        scene = S.build_scene(HEV)
        gas1, hev1 = scene.cost_at(30000)
        gas2, hev2 = scene.cost_at(45000)
        self.assertLess(gas1, hev1)         # 3 万公里：混动总成本还更高
        self.assertGreater(gas2, hev2)      # 4.5 万公里：混动开始更省

    def test_hev_starts_at_price_gap(self):
        scene = S.build_scene(HEV)
        gas, hev = scene.cost_at(0)
        self.assertAlmostEqual(gas, 0.0, places=6)
        self.assertAlmostEqual(hev, 6000.0, places=6)


class FrameIdentityTests(unittest.TestCase):
    """封面取第 6 秒帧，预检拿它和首帧比 —— 两帧必须一模一样。"""

    def test_first_frame_equals_six_second_frame(self):
        for i, data in enumerate((H9, EV, HEV)):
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
