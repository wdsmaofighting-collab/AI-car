# -*- coding: utf-8 -*-
"""P1-b：下载高清车图（1920 透明底）→ 定位车牌 → 覆盖「懂车帝」→ 写「品牌+车型」

用法：python fetch_and_replate.py --candidates <json路径> --delay 1.2
产出：
  01_素材库/车图/            换牌后的成品
  01_素材库/车图_原图/        原始高清图备份
  01_素材库/换牌失败/        检测失败（未改）原图
  02_参数库/车型素材库.csv   元数据
"""
import argparse
import csv
import io
import json
import os
import re
import time
import urllib.request
from collections import deque

from PIL import Image, ImageDraw, ImageFont

BASE = r"D:\work\副业\ai_-car\新探索"
DIR_FINAL = os.path.join(BASE, "01_素材库", "车图")
DIR_RAW = os.path.join(BASE, "01_素材库", "车图_原图")
DIR_FAIL = os.path.join(BASE, "01_素材库", "换牌失败")
CSV_PATH = os.path.join(BASE, "02_参数库", "车型素材库.csv")
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Referer": "https://www.dongchedi.com/",
}
FONTS = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]


def plate_of(brand, series):
    """品牌+车型，避免「吉利银河+银河E5」「吉利+吉利ICON」这类重复"""
    b = (brand or "").replace("汽车", "").strip()
    s = (series or "").replace(" ", "").strip()
    if s.startswith(b):
        return s
    if b.endswith("银河") and s.startswith("银河"):
        b = b[:-2]
    return b + s


def load_font(size):
    for p in FONTS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def find_plate(im, th=(185, 135, 115)):
    """在左前下方搜索窗内找黄色连通块，按面积/宽高比/高度过滤"""
    w, h = im.size
    scale = w / 640.0
    x0, x1 = int(0.08 * w), int(0.42 * w)
    y0, y1 = int(0.42 * h), int(0.85 * h)
    step = max(1, int(2 * scale))
    px = im.convert("RGB").load()

    gw = (x1 - x0) // step
    gh = (y1 - y0) // step
    yellow = [[False] * gw for _ in range(gh)]
    for gy in range(gh):
        for gx in range(gw):
            r, g, b = px[x0 + gx * step, y0 + gy * step]
            if r > th[0] and g > th[1] and b < th[2]:
                yellow[gy][gx] = True

    seen = [[False] * gw for _ in range(gh)]
    best = None
    for gy in range(gh):
        for gx in range(gw):
            if not yellow[gy][gx] or seen[gy][gx]:
                continue
            q = deque([(gx, gy)])
            seen[gy][gx] = True
            bx0, bx1, by0, by1, area = gx, gx, gy, gy, 0
            while q:
                cx, cy = q.popleft()
                area += 1
                bx0, bx1 = min(bx0, cx), max(bx1, cx)
                by0, by1 = min(by0, cy), max(by1, cy)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < gw and 0 <= ny < gh and yellow[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        q.append((nx, ny))
            bw = (bx1 - bx0 + 1) * step
            bh = (by1 - by0 + 1) * step
            ratio = bw / max(bh, 1)
            if not (2.0 <= ratio <= 3.4):
                continue
            if not (16 * scale <= bh <= 50 * scale):
                continue
            if best is None or area > best[0]:
                best = (area, (x0 + bx0 * step, y0 + by0 * step, x0 + bx1 * step, y0 + by1 * step))

    if best:
        return best[1]

    # 兜底：车牌上的粗体 logo/文字会把黄块切碎，改用全部黄像素的外包框
    xs, ys, cnt = [], [], 0
    for gy in range(gh):
        for gx in range(gw):
            if yellow[gy][gx]:
                xs.append(gx)
                ys.append(gy)
                cnt += 1
    if cnt < 30:
        return None
    bx0, bx1 = min(xs), max(xs)
    by0, by1 = min(ys), max(ys)
    bw = (bx1 - bx0 + 1) * step
    bh = (by1 - by0 + 1) * step
    ratio = bw / max(bh, 1)
    if 2.0 <= ratio <= 3.4 and 16 * scale <= bh <= 50 * scale:
        dens = cnt / float((bx1 - bx0 + 1) * (by1 - by0 + 1))
        if dens > 0.10:
            return (x0 + bx0 * step, y0 + by0 * step, x0 + bx1 * step, y0 + by1 * step)
    return None


def pick_bg(im, box, th=(185, 135, 115)):
    """取车牌内部黄色像素的中位色作为底色（外部边缘会采到车身阴影）"""
    x0, y0, x1, y1 = box
    px = im.convert("RGB").load()
    vals = []
    total = 0
    for y in range(y0, y1 + 1, 2):
        for x in range(x0, x1 + 1, 2):
            total += 1
            r, g, b = px[x, y]
            if r > th[0] and g > th[1] and b < th[2]:
                vals.append((r, g, b))
    if vals and len(vals) > total * 0.15:
        vals.sort(key=lambda t: sum(t))
        return vals[len(vals) // 2]
    return (238, 238, 232)


def draw_text(draw, im, box, text):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    size = int(bh * 0.62)
    while size > 6:
        f = load_font(size)
        tb = draw.textbbox((0, 0), text, font=f)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        if tw <= bw * 0.90 and th <= bh * 0.78:
            break
        size -= 1
    f = load_font(size)
    tb = draw.textbbox((0, 0), text, font=f)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    tx = x0 + (bw - tw) // 2 - tb[0]
    ty = y0 + (bh - th) // 2 - tb[1]
    draw.text((tx, ty), text, font=f, fill=(20, 20, 20))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--delay", type=float, default=1.2)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--csv", default="车型素材库.csv", help="元数据文件名（默认 车型素材库.csv）")
    ap.add_argument("--from-raw", action="store_true", help="复用 车图_原图 已有文件，不重新下载")
    args = ap.parse_args()

    for d in (DIR_FINAL, DIR_RAW, DIR_FAIL, os.path.dirname(CSV_PATH)):
        os.makedirs(d, exist_ok=True)

    data = json.load(open(args.candidates, encoding="utf-8"))
    rows = data.get("matched") or []
    if args.limit:
        rows = rows[: args.limit]

    stats = {"ok": 0, "fail": 0, "dl_err": 0}
    records = []
    for i, v in enumerate(rows, 1):
        brand = (v.get("brand") or "").replace("汽车", "").strip()
        series = (v.get("series") or "").replace(" ", "").strip()
        # 车系名里带 : * ? " < > | / \（如「猎光e:NS2」）时文件名非法，
        # 会写出 0 字节空文件且不报错，落盘前先清掉
        series_fs = re.sub(r'[\\/:*?"<>|]', "", series)
        stem = "%s_%s_45" % (brand, series_fs)
        plate_text = plate_of(v.get("brand"), v.get("series"))
        url = (v.get("image") or "").replace("resize:640", "resize:1920")
        print("[%d/%d] %s ← %s" % (i, len(rows), stem, url[:70], ), flush=True)

        raw_path = os.path.join(DIR_RAW, stem + ".png")
        if args.from_raw and os.path.exists(raw_path):
            im = Image.open(raw_path).convert("RGBA")
        else:
            try:
                req = urllib.request.Request(url, headers=UA)
                with urllib.request.urlopen(req, timeout=30) as r:
                    raw = r.read()
            except Exception as ex:
                print("   下载失败:", repr(ex)[:80], flush=True)
                stats["dl_err"] += 1
                records.append(dict(file="", brand=v.get("brand"), series=v.get("series"),
                                    series_id=v.get("series_id"), price_min=v.get("min_price"),
                                    price_max=v.get("max_price"), level="/".join(v.get("levels", [])),
                                    energy="/".join(v.get("energies", [])), count=v.get("count"),
                                    plate_text=plate_text, status="download_error", note=str(ex)[:60]))
                time.sleep(args.delay)
                continue
            im = Image.open(io.BytesIO(raw)).convert("RGBA")
            im.save(raw_path)

        box = find_plate(im)
        th_used = (185, 135, 115)
        if not box:
            # 暗黄牌照（如底色偏褐的官图）降阈值重试
            box = find_plate(im, th=(170, 120, 130))
            th_used = (170, 120, 130)
        if not box:
            im.save(os.path.join(DIR_FAIL, stem + ".png"))
            print("   车牌未定位 → 进失败清单", flush=True)
            stats["fail"] += 1
            records.append(dict(file="", brand=v.get("brand"), series=v.get("series"),
                                series_id=v.get("series_id"), price_min=v.get("min_price"),
                                price_max=v.get("max_price"), level="/".join(v.get("levels", [])),
                                energy="/".join(v.get("energies", [])), count=v.get("count"),
                                plate_text=plate_text, status="plate_not_found", note="车门/车身黄色干扰或角度特殊"))
        else:
            bg = pick_bg(im, box, th_used)
            draw = ImageDraw.Draw(im)
            pad = max(1, int(2 * im.size[0] / 640.0))
            draw.rounded_rectangle(
                (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad),
                radius=int((box[3] - box[1]) * 0.12), fill=bg)
            draw_text(draw, im, box, plate_text)
            im.save(os.path.join(DIR_FINAL, stem + ".png"))
            print("   车牌 %s → 「%s」 底色%s" % (box, plate_text, bg), flush=True)
            stats["ok"] += 1
            records.append(dict(file=stem + ".png", brand=v.get("brand"), series=v.get("series"),
                                series_id=v.get("series_id"), price_min=v.get("min_price"),
                                price_max=v.get("max_price"), level="/".join(v.get("levels", [])),
                                energy="/".join(v.get("energies", [])), count=v.get("count"),
                                plate_text=plate_text, status="ok", note=""))
        time.sleep(args.delay)

    fields = ["file", "brand", "series", "series_id", "price_min", "price_max",
              "level", "energy", "count", "plate_text", "status", "note"]
    csv_path = os.path.join(BASE, "02_参数库", args.csv)
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(records)

    print("\n=== 完成 成功%d / 换牌失败%d / 下载失败%d ===" % (stats["ok"], stats["fail"], stats["dl_err"]))
    print("成品:", DIR_FINAL)
    print("元数据:", csv_path)


if __name__ == "__main__":
    main()
