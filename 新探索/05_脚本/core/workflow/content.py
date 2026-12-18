# -*- coding: utf-8 -*-
"""单条内容生产工作流：复用现有 17 形态插件与 _kit 视频能力。

只消费已存在的排期台账，不抓取/刷新数据，不改台账，不执行发布。
输出必须通过现有 preflight.py --new 闸门。
"""
import hashlib
import os
import re
import subprocess
import sys

from core.tasks.models import WorkflowStep, HumanInterventionRequired


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _assert_schedule_unchanged(schedule_path, expected_hash):
    actual = file_sha256(schedule_path)
    if actual != expected_hash:
        raise HumanInterventionRequired(
            "任务执行期间排期台账发生变化；为避免图文错配，已暂停。"
            "任务快照不可原地改写：确认新台账无误后，用 run_content_task.py "
            "--rebuild-task --confirm-snapshot <新台账 SHA256> 建立一个新快照任务。"
        )


DEFAULT_CONTENT_PREFLIGHT_TIMEOUT = 900
# 硬上限：单条与整周共用。任何来源的超时值都不得超过它，避免“配置一个巨大值”
# 退化成事实上的无限等待。7200 秒 = 2 小时，已远超机械硬盘整周预检的实测需要。
PREFLIGHT_TIMEOUT_MAX = 7200
_TIMEOUT_DIGITS = re.compile(r"^[0-9]+$")


def preflight_timeout(default_seconds):
    """解析预检超时（秒）。

    规则：
    - 默认值由调用方给出，且必须落在 1..PREFLIGHT_TIMEOUT_MAX 内；
    - 环境变量必须是严格十进制正整数：不接受小数、科学计数法、正负号、
      内嵌空白或首尾空白，一律报错，不做截断或静默修正；
    - 解析结果不超过硬上限。
    """
    try:
        default_value = int(default_seconds)
    except (TypeError, ValueError):
        raise HumanInterventionRequired(
            "预检默认超时必须是整数秒：%r" % (default_seconds,)
        )
    if isinstance(default_seconds, bool) or default_value != default_seconds:
        raise HumanInterventionRequired(
            "预检默认超时必须是整数秒：%r" % (default_seconds,)
        )
    if not 1 <= default_value <= PREFLIGHT_TIMEOUT_MAX:
        raise HumanInterventionRequired(
            "预检默认超时必须在 1..%d 秒内：%r" % (PREFLIGHT_TIMEOUT_MAX, default_seconds)
        )

    if "AI_CAR_PREFLIGHT_TIMEOUT" not in os.environ:
        return default_value
    raw = os.environ.get("AI_CAR_PREFLIGHT_TIMEOUT")
    if not _TIMEOUT_DIGITS.match(raw or ""):
        raise HumanInterventionRequired(
            "AI_CAR_PREFLIGHT_TIMEOUT 必须是十进制正整数秒（不接受小数、科学计数法、"
            "正负号或空白）：%r" % (raw,)
        )
    value = int(raw)
    if value < 1:
        raise HumanInterventionRequired(
            "AI_CAR_PREFLIGHT_TIMEOUT 必须大于 0：%r" % (raw,)
        )
    if value > PREFLIGHT_TIMEOUT_MAX:
        raise HumanInterventionRequired(
            "AI_CAR_PREFLIGHT_TIMEOUT 超过硬上限 %d 秒：%r"
            % (PREFLIGHT_TIMEOUT_MAX, raw)
        )
    return value


def _decode_stream(value):
    """TimeoutExpired 的 stdout/stderr 在 Windows 上可能是 bytes，统一安全解码。"""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def _strict_timeout(value):
    """严格解析超时：只接受真正的整数秒。

    拒绝 bool（True 是 int 子类，会被当成 1 秒）、浮点（7200.9 会被截断成 7200，
    掩盖调用方传错单位）、字符串（"7200" 与 7200 的来源不同，混用难追查）。
    """
    if isinstance(value, bool) or not isinstance(value, int):
        raise HumanInterventionRequired(
            "预检超时必须是整数秒，收到 %s：%r" % (type(value).__name__, value)
        )
    if not 1 <= value <= PREFLIGHT_TIMEOUT_MAX:
        raise HumanInterventionRequired(
            "预检超时必须落在 1..%d 秒内：%d" % (PREFLIGHT_TIMEOUT_MAX, value)
        )
    return value


def run_preflight(cmd, cwd, timeout):
    """执行预检子进程。超时转人工闸门并保留现场，不无限等待。

    传入的 timeout 必须已在 1..PREFLIGHT_TIMEOUT_MAX 内；越界直接拒绝，
    避免调用方绕过 preflight_timeout() 传入无上限值。
    类型校验发生在启动子进程之前：不合规的入参不会白跑一次预检。
    """
    timeout = _strict_timeout(timeout)
    try:
        return subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        # text=True 也不保证是 str：Windows + Python 3.13 上实测可能拿到 bytes。
        out = _decode_stream(exc.stdout)
        err = _decode_stream(exc.stderr)
        raise HumanInterventionRequired(
            "预检超时（%s 秒，上限 %d 秒，可用 AI_CAR_PREFLIGHT_TIMEOUT 调整），"
            "已停止等待并保留现场。命令：%s；stdout 尾部：%s；stderr 尾部：%s" %
            (timeout, PREFLIGHT_TIMEOUT_MAX, " ".join(str(x) for x in cmd),
             out[-1500:], err[-1500:])
        )


def evaluate_failed_compose(generated_path):
    """视频合成失败后的现场处置：只判断是否需要人工，永不删除任何文件。"""
    if not os.path.exists(generated_path):
        return {"needs_human": False, "bytes": 0, "path": generated_path}
    return {
        "needs_human": True,
        "bytes": os.path.getsize(generated_path),
        "path": generated_path,
    }


def frozen_output_paths(payload):
    """任务创建时固化的输出根目录；缺失即转人工，绝不按当前环境猜测。"""
    roots = (payload or {}).get("output_paths") or {}
    imgdir = str(roots.get("imgdir") or "").strip()
    outdir = str(roots.get("outdir") or "").strip()
    if not imgdir or not outdir:
        raise HumanInterventionRequired(
            "任务缺少固定的输出目录快照（output_paths），无法确定产物应写到哪里；"
            "请用 run_content_task.py --rebuild-task 重建任务后再执行。"
        )
    for label, value in (("imgdir", imgdir), ("outdir", outdir)):
        if not os.path.isabs(value):
            raise HumanInterventionRequired(
                "任务输出目录 %s 不是绝对路径，拒绝使用：%s" % (label, value)
            )
    result = {"imgdir": os.path.normpath(imgdir), "outdir": os.path.normpath(outdir)}
    videodir = str(roots.get("videodir") or "").strip()
    if videodir:
        if not os.path.isabs(videodir):
            raise HumanInterventionRequired(
                "任务视频目录不是绝对路径，拒绝使用：%s" % videodir
            )
        result["videodir"] = os.path.normpath(videodir)
    return result


def evaluate_existing_artifact(store, task_id, step_name, payload, kind, path):
    """判断已存在的文件能否安全复用，返回 (是否可复用, 原因)。

    复用只认两类证据：
    1. 人工显式授权（payload.approved_existing 中的 step_name，由 resolve-human 写入）；
    2. 可验证的任务产物归属：同一 task_id + step_name + 产物路径 + 内容 SHA256 匹配。
    进程中断本身不构成复用授权：文件存在并不能证明它由本任务生成。
    """
    if not os.path.exists(path):
        return False, "missing"
    approved = step_name in ((payload or {}).get("approved_existing") or [])
    artifact = store.find_artifact(task_id, kind, path) if store else None
    if artifact is not None:
        expected = (artifact.get("metadata") or {}).get("sha256")
        if not expected:
            # 旧登记没有哈希，无法证明文件未被替换；只有人工授权才放行。
            return (True, "human_approved") if approved else (False, "artifact_without_sha256")
        if file_sha256(path) != expected:
            return False, "artifact_sha256_mismatch"
        return True, "artifact_sha256_match"
    if approved:
        return True, "human_approved"
    return False, "no_provenance"


_REUSE_REASON_TEXT = {
    "no_provenance": "文件存在但没有本任务的产物登记，来源不明（可能是任务启动前的遗留文件，"
                     "也可能是写完尚未登记就被中断）",
    "artifact_sha256_mismatch": "文件内容与登记的 SHA256 不一致，可能已被外部替换",
    "artifact_without_sha256": "产物登记缺少 SHA256，无法验证文件未被替换",
}


def _reuse_message(step_name, reason, path):
    detail = _REUSE_REASON_TEXT.get(reason, "无可用归属证据")
    return (
        "发现已存在的文件，但%s：%s。检查确认后用 "
        "taskctl.py resolve-human <task_id> --step %s --resolution-json "
        "'{\"reuse_existing\":true}' 明确授权复用；否则请移动该文件后重跑。"
        % (detail, path, step_name)
    )


def _require_reuse_approval(store, task_id, step_name, payload, kind, path):
    reusable, reason = evaluate_existing_artifact(
        store, task_id, step_name, payload, kind, path
    )
    if not reusable:
        raise HumanInterventionRequired(_reuse_message(step_name, reason, path))
    return reason


def _load_record(payload):
    from api import image as image_api

    schedule = payload["schedule_path"]
    key = payload["key"]
    if not os.path.isfile(schedule):
        raise HumanInterventionRequired("排期台账不存在：" + schedule)
    rows = image_api.load_rows(schedule)
    found = [(i, r) for i, r in enumerate(rows) if image_api.key_of(r) == key]
    if len(found) != 1:
        raise HumanInterventionRequired(
            "台账 key 必须唯一且存在：%s（匹配 %d 条）" % (key, len(found))
        )
    index, rec = found[0]
    for field in ("成图", "视频文件名"):
        value = (rec.get(field) or "").strip()
        if not value or sum(
            1 for row in rows
            if (row.get(field) or "").strip().casefold() == value.casefold()
        ) != 1:
            raise HumanInterventionRequired(
                "台账字段「%s」为空或重复：%s" % (field, value)
            )
    return index, rec

def _load_record_checked(payload, expected_hash):
    _assert_schedule_unchanged(payload["schedule_path"], expected_hash)
    result = _load_record(payload)
    _assert_schedule_unchanged(payload["schedule_path"], expected_hash)
    return result



def _paths(payload, rec):
    """产物路径只来自任务 payload 的固定根目录，不读 CAR_PERIOD/CAR_WEEK 等可变配置。"""
    image_name = (rec.get("成图") or "").strip()
    video_name = (rec.get("视频文件名") or "").strip()
    if (not image_name or os.path.basename(image_name) != image_name
            or "/" in image_name or "\\" in image_name
            or not image_name.lower().endswith(".png")):
        raise HumanInterventionRequired("台账「成图」字段为空或包含路径穿越")
    if (not video_name or os.path.basename(video_name) != video_name
            or "/" in video_name or "\\" in video_name
            or not video_name.lower().endswith(".mp4")):
        raise HumanInterventionRequired("台账「视频文件名」字段不合法")
    roots = frozen_output_paths(payload)
    # 视频目录优先用任务冻结的 videodir；旧任务快照没有该键时按 outdir/新形态 推导（仍来自 payload）
    video_dir = roots.get("videodir") or os.path.join(roots["outdir"], "新形态")
    image_path = os.path.join(roots["imgdir"], image_name)
    video_path = os.path.join(video_dir, video_name)
    cover_path = os.path.join(
        video_dir, "_cover",
        os.path.splitext(image_name)[0] + "_封面.png"
    )
    generated_video = os.path.join(
        video_dir, os.path.splitext(image_name)[0] + ".mp4"
    )
    return {
        "image_path": image_path,
        "video_dir": video_dir,
        "video_path": video_path,
        "generated_video": generated_video,
        "cover_path": cover_path,
        "schedule_path": payload["schedule_path"],
        "key": payload["key"],
        "period": roots.get("period") or payload.get("period") or "",
        "week": roots.get("week") or payload.get("week") or "",
    }


def build_content_steps(store):
    """返回单条内容工作流步骤；store 由调用方注入，便于测试和替换。"""

    def validate_input(ctx):
        from forms import get_form

        schedule_hash = file_sha256(ctx["payload"]["schedule_path"])
        expected_hash = ctx["payload"].get("schedule_sha256")
        if expected_hash and schedule_hash != expected_hash:
            raise HumanInterventionRequired(
                "排期台账与创建任务时的快照不一致，拒绝使用新旧混合数据。"
            )
        index, rec = _load_record_checked(ctx["payload"], schedule_hash)
        if os.environ.get("AI_CAR_LEGACY_VIDEO", "") == "1":
            raise HumanInterventionRequired(
                "检测到 AI_CAR_LEGACY_VIDEO=1；2.0 工作流只支持新形态 video_kit 输出目录，"
                "请确认并切回默认新链路后再运行。"
            )
        form_id = (rec.get("形态") or "compare").strip().lower()
        plugin = get_form(form_id)
        problems = plugin.check(rec, None)
        if problems:
            raise HumanInterventionRequired(
                "形态自检未通过：%s" % "；".join(str(x) for x in problems)
            )
        paths = _paths(ctx["payload"], rec)
        store.add_artifact(
            ctx["task_id"], "schedule", paths["schedule_path"],
            step_name="validate_input",
            metadata={
                "key": paths["key"], "form_id": form_id,
                "row_index": index, "schedule_sha256": schedule_hash,
            },
            fence=ctx.get("fence"),
        )
        return {
            "index": index, "form_id": form_id,
            "schedule_sha256": schedule_hash,
            "title": rec.get("标题") or rec.get("短标题") or "",
            "image_path": paths["image_path"],
            "video_dir": paths["video_dir"],
            "video_path": paths["video_path"],
            "generated_video": paths["generated_video"],
            "cover_path": paths["cover_path"],
            "schedule_path": paths["schedule_path"],
            "key": paths["key"],
            "period": paths["period"],
            "week": paths["week"],
        }

    def render_image(ctx):
        from api import image as image_api
        from PIL import Image

        meta = ctx["outputs"]["validate_input"]
        _assert_schedule_unchanged(
            meta["schedule_path"], meta["schedule_sha256"]
        )
        index, rec = _load_record_checked(ctx["payload"], meta["schedule_sha256"])
        path = meta["image_path"]
        if os.path.exists(path):
            _require_reuse_approval(
                store, ctx["task_id"], "render_image", ctx["payload"], "image", path
            )
            try:
                with Image.open(path) as im:
                    im.verify()
                with Image.open(path) as im:
                    if im.size != (1080, 1920):
                        raise HumanInterventionRequired(
                            "已有成图尺寸异常，不自动覆盖：" + str(im.size)
                        )
            except HumanInterventionRequired:
                raise
            except Exception as exc:
                raise HumanInterventionRequired(
                    "已有成图无法读取，不自动覆盖：%s" % exc
                )
        else:
            from core.paths import ImageTargetExists, settle_target

            roots = frozen_output_paths(ctx["payload"])
            try:
                produced = image_api.render(rec, idx=index, imgdir=roots["imgdir"])
                if not produced or not os.path.isfile(produced):
                    raise RuntimeError("形态插件未生成成图")
                if os.path.abspath(produced) != os.path.abspath(path):
                    settle_target(produced, path)
            except ImageTargetExists as exc:
                raise HumanInterventionRequired(
                    "目标成图已存在，拒绝覆盖（也没有删除）：%s；"
                    "确认可复用后执行 resolve-human 授权。" % exc.path
                )
            with Image.open(path) as im:
                im.verify()
            with Image.open(path) as im:
                if im.size != (1080, 1920):
                    raise HumanInterventionRequired(
                        "成图尺寸异常：%s" % (im.size,)
                    )
        store.add_artifact(
            ctx["task_id"], "image", path, step_name="render_image",
            metadata={
                "form_id": meta["form_id"],
                "size": os.path.getsize(path),
                "sha256": file_sha256(path),
            },
            fence=ctx.get("fence"),
        )
        return {"image_path": path, "bytes": os.path.getsize(path)}

    def compose_video(ctx):
        from forms import get_form
        from forms.base import FormPlugin
        from forms._kit.plugin_base import KitPlugin
        from forms._kit import video_kit
        from api import video as video_api
        from core import config as C

        meta = ctx["outputs"]["validate_input"]
        _assert_schedule_unchanged(
            meta["schedule_path"], meta["schedule_sha256"]
        )
        index, rec = _load_record_checked(ctx["payload"], meta["schedule_sha256"])
        target = meta["video_path"]
        generated = meta["generated_video"]
        os.makedirs(meta["video_dir"], exist_ok=True)

        if os.path.exists(target):
            _require_reuse_approval(
                store, ctx["task_id"], "compose_video", ctx["payload"],
                "video", target,
            )
            if os.path.getsize(target) < 1000000:
                raise HumanInterventionRequired("目标视频已存在但体积异常，拒绝覆盖")
            result = {"mp4": target, "skipped": True}
        elif os.path.exists(generated):
            # 中间文件从未登记 artifact：这是"写完但未登记"或遗留文件，只能人工授权复用。
            _require_reuse_approval(
                store, ctx["task_id"], "compose_video", ctx["payload"],
                "video_intermediate", generated,
            )
            if os.path.getsize(generated) < 1000000:
                raise HumanInterventionRequired(
                    "发现疑似未完成的中间视频，需检查后再继续：" + generated
                )
            if os.path.exists(target):
                raise HumanInterventionRequired("目标视频已存在，拒绝覆盖")
            from core.paths import ImageTargetExists, atomic_move_no_overwrite

            try:
                atomic_move_no_overwrite(generated, target)
            except ImageTargetExists as exc:
                raise HumanInterventionRequired(
                    "目标视频已存在，拒绝覆盖：%s" % exc.path
                )
            result = {"mp4": target, "recovered": True}
        else:
            plugin = get_form(meta["form_id"])
            compose_impl = getattr(type(plugin), "compose_video", None)
            from core.paths import video_dir_scope

            # 成片目录由任务冻结上下文决定：插件内部再取 video_dir() 也落在同一处，
            # 不再依据 CAR_PERIOD/CAR_WEEK 推导。
            with video_dir_scope(meta["video_dir"]):
                if compose_impl not in (FormPlugin.compose_video, KitPlugin.compose_video):
                    # 日更形态可能有专属 voice/video 适配器，必须遵循插件自己的成片实现。
                    ctx["renew_lease"]()
                    result = video_api.compose_one(rec, index, force=False)
                    ctx["renew_lease"]()
                else:
                    # 通用形态直接调用 video_kit，避免 recipes.video 再次重绘已有成图。
                    copy = plugin.compose_copy(rec, index)
                    if not (copy or {}).get("配音"):
                        raise HumanInterventionRequired("插件没有生成有效口播")
                    bgm = video_api.bgm_for(index, (rec.get("BGM") or "").strip())
                    ctx["renew_lease"]()
                    result = video_kit.compose(
                        meta["image_path"], copy, bgm=bgm,
                        form_id=meta["form_id"], idx=index,
                        force=False, card_lead=getattr(C, "CARD_LEAD", 0.3),
                        out_dir=meta["video_dir"],
                    )
                    ctx["renew_lease"]()
            if not result.get("ok"):
                # 失败现场一律保留：不按体积/文件名判断“可删”，交由人工处置。
                scene = evaluate_failed_compose(generated)
                store.add_artifact(
                    ctx["task_id"], "failed_video", generated,
                    step_name="compose_video",
                    metadata={
                        "bytes": scene["bytes"],
                        "reason": str(result.get("reason"))[:200],
                        "kept": bool(scene["bytes"]),
                    },
                    fence=ctx.get("fence"),
                )
                raise RuntimeError(
                    "视频合成失败：%s；现场文件已保留未删除：%s（%d 字节）"
                    % (result.get("reason"), generated, scene["bytes"])
                )
            produced = result.get("mp4") or result.get("out")
            if not produced or not os.path.isfile(produced):
                raise RuntimeError("视频合成返回成功但找不到 MP4")
            if os.path.abspath(produced) != os.path.abspath(target):
                from core.paths import ImageTargetExists, atomic_move_no_overwrite

                try:
                    atomic_move_no_overwrite(produced, target)
                except ImageTargetExists as exc:
                    raise HumanInterventionRequired(
                        "目标视频已存在，拒绝覆盖：%s" % exc.path
                    )
            result["mp4"] = target

        if os.path.getsize(target) < 1000000:
            raise HumanInterventionRequired("成片体积异常，停止后续检查")
        store.add_artifact(
            ctx["task_id"], "video", target, step_name="compose_video",
            metadata={
                "bytes": os.path.getsize(target),
                "sha256": file_sha256(target),
                "skipped": bool(result.get("skipped")),
            },
            fence=ctx.get("fence"),
        )
        cover = meta["cover_path"]
        if os.path.isfile(cover):
            store.add_artifact(
                ctx["task_id"], "cover", cover, step_name="compose_video",
                metadata={"bytes": os.path.getsize(cover), "sha256": file_sha256(cover)},
                fence=ctx.get("fence"),
            )
        voice = result.get("voice")
        if voice and os.path.isfile(voice):
            store.add_artifact(
                ctx["task_id"], "audio", voice, step_name="compose_video",
                metadata={"bytes": os.path.getsize(voice), "sha256": file_sha256(voice)},
                fence=ctx.get("fence"),
            )
        return {
            "video_path": target,
            "cover_path": cover if os.path.isfile(cover) else None,
            "skipped": bool(result.get("skipped")),
            "warning": result.get("warn"),
        }

    def quality_gate(ctx):
        meta = ctx["outputs"]["validate_input"]
        _assert_schedule_unchanged(
            meta["schedule_path"], meta["schedule_sha256"]
        )
        script_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        preflight = os.path.join(script_dir, "preflight.py")
        from core import config as C

        # 报告写任务专属运行时目录：绝不写进仓库、也绝不覆盖受跟踪的 _preflight.json。
        report = C.task_report_path(ctx["task_id"], "preflight.json")
        os.makedirs(os.path.dirname(report), exist_ok=True)
        cmd = [
            sys.executable, preflight,
            "--sched", meta["schedule_path"],
            "--outdir", meta["video_dir"],
            "--key", meta["key"],
            "--new",
            "--report", report,
        ]
        ctx["renew_lease"]()
        proc = run_preflight(cmd, script_dir, preflight_timeout(DEFAULT_CONTENT_PREFLIGHT_TIMEOUT))
        ctx["renew_lease"]()
        _assert_schedule_unchanged(
            meta["schedule_path"], meta["schedule_sha256"]
        )
        if proc.returncode != 0:
            if os.path.isfile(report):
                store.add_artifact(
                    ctx["task_id"], "quality_report", report,
                    step_name="quality_gate",
                    metadata={"mode": "new", "key": meta["key"], "passed": False},
                    fence=ctx.get("fence"),
                )
            detail = (proc.stdout or "") + "\n" + (proc.stderr or "")
            raise HumanInterventionRequired(
                "发布前预检未通过（退出码 %d）：%s" %
                (proc.returncode, detail[-5000:])
            )
        if not os.path.isfile(report):
            raise RuntimeError("预检返回成功但未生成 _preflight.json")
        store.add_artifact(
            ctx["task_id"], "quality_report", report,
            step_name="quality_gate",
            metadata={"mode": "new", "key": meta["key"]},
            fence=ctx.get("fence"),
        )
        # 发布回执：只有本任务、本条视频、这份报告，才能让发布脚本放行。
        from core import publish_gate

        receipt = publish_gate.write_receipt(
            task_id=ctx["task_id"],
            period=meta.get("period") or ctx["payload"].get("period") or "本周",
            week=meta.get("week") or ctx["payload"].get("week") or "",
            key=meta["key"],
            video_path=meta["video_path"],
            report_path=report,
            passed=True,
            frame_checked=not bool(meta.get("no_frame")),
        )
        store.add_artifact(
            ctx["task_id"], "publish_receipt", receipt,
            step_name="quality_gate",
            metadata={"mode": "new", "key": meta["key"]},
            fence=ctx.get("fence"),
        )
        return {
            "quality": "passed",
            "quality_report": report,
            "publish_receipt": receipt,
            "publish_state": "awaiting_user_confirmation",
            "note": "生产与预检完成；最终发布仍需用户确认。",
        }

    return [
        WorkflowStep("validate_input", validate_input, max_attempts=1),
        WorkflowStep("render_image", render_image, max_attempts=1),
        WorkflowStep("compose_video", compose_video, max_attempts=2),
        WorkflowStep("quality_gate", quality_gate, max_attempts=1),
    ]
