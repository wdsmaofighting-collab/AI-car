# -*- coding: utf-8 -*-
"""发布前置回执（publish receipt）：把"这条内容通过了哪个任务的哪个预检"固定下来。

问题背景：
- 工作流把预检报告写在 `<runtime>/reports/<task_id>/preflight.json`，
  而发布脚本历史上读 `<outdir>/_preflight.json`，两者不是同一个东西；
- 只把两个路径"对齐"还不够：报告文件本身没有内容身份，旧报告、
  别的任务报告、过期报告都可能被当成"当前通过"。

回执设计：
- 位置：`<runtime>/gates/<period>_<week>/<key>.json`（一个内容一条，最新覆盖）；
- 身份：task_id + period + week + key；
- 内容证据：视频文件 SHA256 + 报告文件 SHA256（报告内容一变即失效）；
- 时效：`generated_at` 超过 TTL（默认 72 小时）即视为过期；
- 失败一律 fail closed，调用方不得把"文件存在"当作"检查通过"。
"""
import datetime
import hashlib
import json
import os

from core.config import runtime_dir

SCHEMA = 1
TTL_HOURS = 72


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe(value, label):
    text = str(value or "")
    safe = "".join(ch for ch in text if ch.isalnum() or ch in "-_")
    if not safe or safe != text:
        raise ValueError("%s 不合法：%r" % (label, value))
    return safe


def receipt_path(period, week, key, runtime=None):
    base = runtime or runtime_dir()
    return os.path.join(
        base, "gates", "%s_%s" % (_safe(period, "period"), _safe(week, "week")),
        _safe(key, "key") + ".json",
    )


def write_receipt(task_id, period, week, key, video_path, report_path,
                  passed=True, frame_checked=True, runtime=None, generated_at=None):
    """写回执。视频或报告缺失直接报错；passed/frame_checked 为假也照写，
    由 check_receipt 拒绝放行——回执不掩盖失败。"""
    _safe(task_id, "task_id")
    if not os.path.isfile(video_path):
        raise FileNotFoundError("回执视频不存在：%s" % video_path)
    if not os.path.isfile(report_path):
        raise FileNotFoundError("回执报告不存在：%s" % report_path)
    payload = {
        "schema": SCHEMA,
        "task_id": task_id,
        "period": period,
        "week": week,
        "key": key,
        "passed": bool(passed),
        "frame_checked": bool(frame_checked),
        "video_path": os.path.abspath(video_path),
        "video_sha256": _sha256(video_path),
        "report_path": os.path.abspath(report_path),
        "report_sha256": _sha256(report_path),
        "generated_at": generated_at or datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    path = receipt_path(period, week, key, runtime)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return path


def _parse_time(text):
    try:
        value = datetime.datetime.fromisoformat(str(text))
    except (TypeError, ValueError):
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=datetime.timezone.utc)
    return value


def check_receipt(key, period, week, video_path, runtime=None,
                  now=None, ttl_hours=None):
    """校验回执，返回 (state, reason)。

    state:
      "ok"       可以发布（当前任务、当前视频、当前报告、未过期、预检通过）
      "missing"  该期次根本没有回执目录（回执机制上线前的历史周次），
                 调用方可回落到 `<out>/_preflight.json` 旧闸门
      "invalid"  有回执目录但本条没有回执，或回执不可用，必须 fail closed
    """
    path = receipt_path(period, week, key, runtime)
    if not os.path.exists(path):
        base = os.path.join(runtime or runtime_dir(), "gates")
        if not os.path.isdir(base) or not any(
            name.endswith(".json") for _, _, files in os.walk(base) for name in files
        ):
            return "missing", "本机没有任何任务回执（历史周次），按旧闸门判断"
        return "invalid", "已有任务回执机制，但本条 %s 在 %s_%s 下没有回执" % (
            key, period, week)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as exc:  # noqa: BLE001
        return "invalid", "回执无法解析：%s" % type(exc).__name__
    if not isinstance(data, dict):
        return "invalid", "回执格式错误"
    if data.get("schema") != SCHEMA:
        return "invalid", "回执版本不匹配：%r" % (data.get("schema"),)
    for field, expected in (("key", key), ("period", period), ("week", week)):
        if str(data.get(field)) != str(expected):
            return "invalid", "回执身份不匹配（%s）：回执 %r / 当前 %r" % (
                field, data.get(field), expected)
    if not str(data.get("task_id") or "").strip():
        return "invalid", "回执缺少 task_id"
    if data.get("passed") is not True:
        return "invalid", "回执状态非通过"
    if data.get("frame_checked") is not True:
        return "invalid", "该次预检跳过了抽帧，不能作为放行依据"

    report_path = data.get("report_path")
    if not report_path or not os.path.isfile(report_path):
        return "invalid", "回执引用的预检报告不存在"
    if _sha256(report_path) != data.get("report_sha256"):
        return "invalid", "预检报告内容已变化，回执失效"
    try:
        with open(report_path, encoding="utf-8") as handle:
            report = json.load(handle)
    except Exception as exc:  # noqa: BLE001
        return "invalid", "预检报告无法解析：%s" % type(exc).__name__
    item = (report.get("items") or {}).get(key)
    if not isinstance(item, dict):
        return "invalid", "预检报告里没有本条 %s" % key
    if item.get("ok") is not True:
        return "invalid", "预检报告本条未通过：%s" % "；".join(
            str(x) for x in (item.get("fails") or ["未知原因"]))

    if not os.path.isfile(video_path):
        return "invalid", "待发布视频不存在：%s" % video_path
    if _sha256(video_path) != data.get("video_sha256"):
        return "invalid", "待发布视频与预检时的视频不一致（内容已变）"

    generated = _parse_time(data.get("generated_at"))
    if generated is None:
        return "invalid", "回执缺少合法时间"
    current = now or datetime.datetime.now(datetime.timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=datetime.timezone.utc)
    age_hours = (current - generated).total_seconds() / 3600.0
    limit = TTL_HOURS if ttl_hours is None else ttl_hours
    if age_hours < -0.1:
        return "invalid", "回执时间在未来，拒绝"
    if age_hours > limit:
        return "invalid", "回执已过期（%.1f 小时 > %s 小时）" % (age_hours, limit)
    return "ok", "回执有效（task_id=%s）" % data.get("task_id")


def home_receipt_path(period, week, key, runtime=None):
    """预检报告与回执放在同一 runtime 树下：`<runtime>/gates/...`
    报告路径由 content/weekly 传入，这里只做目录定位辅助。"""
    return os.path.dirname(receipt_path(period, week, key, runtime))
