# -*- coding: utf-8 -*-
"""发布前置回执（publish receipt）：把"这条内容通过了哪个任务的哪个预检"固定下来。

问题背景：
- 工作流把预检报告写在 `<runtime>/reports/<task_id>/preflight.json`，
  而发布脚本历史上读 `<outdir>/_preflight.json`，两者不是同一个东西；
- 只把两个路径"对齐"还不够：报告文件本身没有内容身份，旧报告、
  别的任务报告、过期报告都可能被当成"当前通过"。

回执设计：
- 位置：`<runtime>/gates/<period>_<week>/<key>.json`（一个内容一条，最新覆盖）；
- 机制启用标记：`<runtime>/gates/_mechanism.json`（原子写入，显式版本）；
- 身份：task_id + period + week + key + 视频绝对路径；
- 内容证据：视频文件 SHA256 + 报告文件 SHA256（报告内容一变即失效）；
- 时效：`generated_at` 超过 TTL（默认 72 小时）即视为过期；
- 失败一律 fail closed，调用方不得把"文件存在"当作"检查通过"。

为什么需要显式启用标记：
上一版用"gates 目录下是否存在任意 .json"推断机制是否启用。写入中断只留下
`.tmp` 时，会被误判成"机制没启用"，从而回退到旧的 `_preflight.json`。
现在改为：标记文件缺省 = 机制未启用 = 默认拒绝；只有显式传入
`allow_legacy=True`（由发布端读取 `AI_CAR_PUBLISH_LEGACY_GATE=1` 决定）时，
才允许对**没有回执**的历史周次走旧闸门。
"""
import contextlib
import datetime
import hashlib
import json
import os
import time
import uuid

from core.config import runtime_dir

SCHEMA = 1
MECHANISM_SCHEMA = 1
MECHANISM_FILE = "_mechanism.json"
TTL_HOURS = 72

# 历史归档：`<gates>/_history/<period>_<week>/<key>/<UTC时间>-<内容摘要>.json`
# 目录名以 `_` 开头，保证不会被 `receipt_path()` 命中；checker 只读当前回执。
HISTORY_DIR = "_history"
LOCK_TIMEOUT_SECONDS = 10.0
LOCK_SUFFIX = ".lock"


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


def gates_root(runtime=None):
    return os.path.join(runtime or runtime_dir(), "gates")


def mechanism_path(runtime=None):
    return os.path.join(gates_root(runtime), MECHANISM_FILE)


def _atomic_write_json(path, payload):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%s.tmp" % (path, uuid.uuid4().hex)
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def _mechanism_state_unlocked(runtime=None):
    """调用方持有机制锁时读取状态。"""
    path = mechanism_path(runtime)
    if not os.path.exists(path):
        return "missing"
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:  # noqa: BLE001
        return "invalid"
    if not isinstance(data, dict):
        return "invalid"
    if data.get("schema") != MECHANISM_SCHEMA or data.get("enabled") is not True:
        return "invalid"
    if data.get("mechanism") != "publish-receipt":
        return "invalid"
    return "enabled"


def enable_mechanism(runtime=None, enabled_at=None):
    """跨进程幂等初始化机制标记；检查与写入必须处于同一把锁内。"""
    path = mechanism_path(runtime)
    with _key_lock(path, runtime):
        state = _mechanism_state_unlocked(runtime)
        if state == "enabled":
            return path
        if state == "invalid":
            raise RuntimeError("回执机制标记损坏，拒绝自动覆盖")
        _atomic_write_json(path, {
            "schema": MECHANISM_SCHEMA,
            "mechanism": "publish-receipt",
            "enabled": True,
            "enabled_at": enabled_at or datetime.datetime.now(
                datetime.timezone.utc).isoformat(timespec="seconds"),
        })
    return path


def mechanism_state(runtime=None):
    """读取与初始化/替换互斥，避免 Windows 共享冲突。"""
    path = mechanism_path(runtime)
    with _key_lock(path, runtime):
        return _mechanism_state_unlocked(runtime)

def receipt_path(period, week, key, runtime=None):
    return os.path.join(
        gates_root(runtime), "%s_%s" % (_safe(period, "period"), _safe(week, "week")),
        _safe(key, "key") + ".json",
    )


def receipt_history_dir(period, week, key, runtime=None):
    """历史归档目录：与当前回执同 gates 根，但独立子目录，checker 永不读取。"""
    return os.path.join(
        gates_root(runtime), HISTORY_DIR,
        "%s_%s" % (_safe(period, "period"), _safe(week, "week")),
        _safe(key, "key"),
    )


def receipt_history_entries(period, week, key, runtime=None):
    """列出某 key 的历史归档（按文件名排序，便于追溯与被测试断言）。"""
    folder = receipt_history_dir(period, week, key, runtime)
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, name) for name in sorted(os.listdir(folder))
            if name.endswith(".json")]


def _utc_stamp(moment=None):
    moment = moment or datetime.datetime.now(datetime.timezone.utc)
    return moment.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def archive_receipt(period, week, key, runtime=None, moment=None, max_attempts=1000):
    """把当前回执原文归档（只写不改），返回 (归档路径, 字节 SHA256)。

    语义要求：
    - 归档写入用 `O_EXCL` 独占创建，任何既有历史文件都不会被覆盖；
      同名（时间戳+摘要相同）时追加 `-1`、`-2` 序号重试；
    - 内容按原始字节写入，写后重新计算摘要并与源比对，不一致即报错；
    - 失败抛异常，由调用方 fail closed（不得继续覆盖当前回执）。
    """
    src = receipt_path(period, week, key, runtime)
    if not os.path.isfile(src):
        return None
    with open(src, "rb") as handle:
        raw = handle.read()
    digest = hashlib.sha256(raw).hexdigest()
    folder = receipt_history_dir(period, week, key, runtime)
    os.makedirs(folder, exist_ok=True)
    stem = "%s-%s" % (_utc_stamp(moment), digest[:12])
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    for attempt in range(max_attempts):
        suffix = "" if attempt == 0 else "-%d" % attempt
        target = os.path.join(folder, "%s%s.json" % (stem, suffix))
        try:
            fd = os.open(target, flags, 0o666)
        except FileExistsError:
            continue
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            with open(target, "rb") as handle:
                written = hashlib.sha256(handle.read()).hexdigest()
            if written != digest:
                raise RuntimeError("回执历史归档校验失败：%s" % target)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(target)
            raise
        return target, digest
    raise RuntimeError("回执历史归档同名过多，拒绝继续：%s" % folder)


@contextlib.contextmanager
def _key_lock(path, runtime=None, timeout=LOCK_TIMEOUT_SECONDS):
    """同 key 写入串行化：`<receipt>.lock` 独占创建，超时 fail closed。"""
    lock = path + LOCK_SUFFIX
    os.makedirs(os.path.dirname(lock), exist_ok=True)
    deadline = time.monotonic() + timeout
    fd = None
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY
                         | getattr(os, "O_BINARY", 0), 0o666)
            break
        except FileExistsError:
            # O_EXCL reporting EEXIST is definitive contention even if the
            # owner releases the lock before this process gets scheduled again.
            # Never re-check path existence here: that creates a TOCTOU race.
            if time.monotonic() >= deadline:
                raise RuntimeError("回执写入锁超时（%s）：可能有并发写入或残留锁" % lock)
            time.sleep(0.02)
        except PermissionError:
            # Windows may report EACCES for O_EXCL while another process owns
            # the lock. Retry only when the lock entry exists; otherwise keep
            # genuine permission failures fail-closed.
            if not os.path.exists(lock):
                raise
            if time.monotonic() >= deadline:
                raise RuntimeError("回执写入锁超时（%s）：可能有并发写入或残留锁" % lock)
            time.sleep(0.02)
    try:
        os.write(fd, ("%d %s" % (os.getpid(), _utc_stamp())).encode("ascii"))
        os.close(fd)
        fd = None
        yield lock
    finally:
        if fd is not None:
            with contextlib.suppress(OSError):
                os.close(fd)
        with contextlib.suppress(OSError):
            os.unlink(lock)


def write_receipt(task_id, period, week, key, video_path, report_path,
                  passed=True, frame_checked=True, runtime=None, generated_at=None):
    """写回执。视频或报告缺失直接报错；passed/frame_checked 为假也照写，
    由 check_receipt 拒绝放行——回执不掩盖失败。

    覆盖语义（PROD-SAFETY-008）：同 key 重写前先把当前回执原文归档到
    `<gates>/_history/...`。归档失败或新回执写入失败都 fail closed，
    当前回执保持原样，历史证据不丢。
    """
    _safe(task_id, "task_id")
    if not os.path.isfile(video_path):
        raise FileNotFoundError("回执视频不存在：%s" % video_path)
    if not os.path.isfile(report_path):
        raise FileNotFoundError("回执报告不存在：%s" % report_path)
    enable_mechanism(runtime)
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
    with _key_lock(path, runtime):
        archive_receipt(period, week, key, runtime)
        _atomic_write_json(path, payload)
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
                  now=None, ttl_hours=None, allow_legacy=False):
    """校验回执，返回 (state, reason)。

    state:
      "ok"       可以发布（当前任务、当前视频路径与哈希、当前报告、未过期、预检通过）
      "missing"  仅当机制从未启用 **且** 调用方显式 allow_legacy 时返回，
                 表示这是历史周次，可回落 `<out>/_preflight.json`
      "invalid"  其余所有情况：机制已启用缺回执、标记损坏、身份/内容/时效不符
    """
    state = mechanism_state(runtime)
    path = receipt_path(period, week, key, runtime)
    exists = os.path.exists(path)

    if state == "invalid":
        return "invalid", "回执机制标记缺失或损坏，拒绝发布"
    if not exists:
        if state == "missing" and allow_legacy:
            return "missing", "回执机制未启用（历史周次，允许按旧闸门判断）"
        if state == "missing":
            return "invalid", "回执机制未启用且未显式放行历史周次，拒绝发布"
        return "invalid", "回执机制已启用，但本条 %s 在 %s_%s 下没有回执" % (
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

    receipt_video = str(data.get("video_path") or "")
    if os.path.abspath(receipt_video) != os.path.abspath(video_path):
        return "invalid", "回执视频路径与本次待传视频不一致：回执 %s / 本次 %s" % (
            receipt_video, os.path.abspath(video_path))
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


def receipt_history_path(period, week, key, generated_at=None, runtime=None):
    """兼容旧接口：返回该 key 的历史归档目录（PROD-SAFETY-008 起按 key 分目录）。

    真实归档文件由 `archive_receipt()` 生成，文件名含 UTC 时间戳与内容摘要；
    这里只给出目录，避免调用方误以为可预测的单一文件路径。
    """
    return receipt_history_dir(period, week, key, runtime)
