# -*- coding: utf-8 -*-
"""人工复核收据 CLI：只读验证 manifest、素材与分镜请求。"""
from __future__ import annotations
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.editorial.visual_review_gate import validate_visual_review

def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result

def _read_array(path):
    with open(path, "r", encoding="utf-8-sig") as stream:
        value = json.load(stream, object_pairs_hook=_unique_object)
    if not isinstance(value, list):
        raise ValueError("expected_json_array")
    return value

def main(argv=None):
    parser = argparse.ArgumentParser(
        description="只读验证人工素材复核收据；不会生成媒体或执行渲染")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--review", required=True)
    parser.add_argument("--subjects", required=True, help="主体定义 JSON 数组")
    parser.add_argument("--shots", required=True, help="分镜定义 JSON 数组")
    args = parser.parse_args(argv)
    try:
        subjects = _read_array(args.subjects)
        shots = _read_array(args.shots)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        json.dump({
            "ready": False,
            "legal_authorization_verified": False,
            "rendered": False,
            "files_modified": False,
            "issues": ["input_json_invalid"],
        }, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return 2

    report = validate_visual_review(args.manifest, args.review, subjects, shots)
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0 if report["ready"] else 3

if __name__ == "__main__":
    raise SystemExit(main())
