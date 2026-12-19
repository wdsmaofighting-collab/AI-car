# -*- coding: utf-8 -*-
"""命令行只读预检：python tools/visual_assets_preflight.py --manifest <path>"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.editorial.visual_assets import VisualAssetError
from core.editorial.visual_intake import audit_visual_manifest


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="只读检查车型图片 manifest；不会复制素材或执行渲染")
    parser.add_argument("--manifest", required=True, help="本机 manifest.json 路径")
    parser.add_argument("--max-image-pixels", type=int, default=40_000_000)
    args = parser.parse_args(argv)

    try:
        report = audit_visual_manifest(
            args.manifest, max_image_pixels=args.max_image_pixels)
    except (VisualAssetError, OSError) as exc:
        json.dump({
            "technical_ready": False,
            "human_rights_review_required": True,
            "rendered": False,
            "files_modified": False,
            "error": str(exc),
        }, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\\n")
        return 2

    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\\n")
    return 0 if report["technical_ready"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
