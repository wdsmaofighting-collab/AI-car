# -*- coding: utf-8 -*-
"""整周 21 条生产编排：父任务 + 每条内容子任务 + 全周最终预检。

只消费已有排期 CSV；不抓取/刷新数据、不写台账、不执行平台发布。
"""
import collections
import datetime
import os
import re
import subprocess
import sys

from core.workflow.ids import content_task_id
from core.tasks.models import (
    WorkflowStep, HumanInterventionRequired,
    TASK_COMPLETED, TASK_NEEDS_HUMAN,
)
from core.workflow.content import (
    build_content_steps, file_sha256, _assert_schedule_unchanged,
    frozen_output_paths, preflight_timeout, run_preflight,
)

DEFAULT_WEEK_PREFLIGHT_TIMEOUT = 1800


def _load_week(payload):
    from api import image as image_api

    schedule = payload["schedule_path"]
    if not os.path.isfile(schedule):
        raise HumanInterventionRequired("排期台账不存在：" + schedule)
    rows = image_api.load_rows(schedule)
    if len(rows) != 21:
        raise HumanInterventionRequired(
            "整周生产要求 21 条排期，当前台账为 %d 条" % len(rows)
        )
    keys = [image_api.key_of(row) for row in rows]
    if len(set(keys)) != 21:
        raise HumanInterventionRequired("排期 key 有重复")
    for field in ("成图", "视频文件名"):
        names = [(row.get(field) or "").strip() for row in rows]
        if any(not name for name in names) or len({name.casefold() for name in names}) != 21:
            raise HumanInterventionRequired("排期字段「%s」为空或重复" % field)
        if any(
            os.path.basename(name) != name or "/" in name or "\\" in name
            for name in names
        ):
            raise HumanInterventionRequired("排期字段「%s」包含非法路径" % field)
        extension = ".png" if field == "成图" else ".mp4"
        if any(not name.lower().endswith(extension) for name in names):
            raise HumanInterventionRequired(
                "排期字段「%s」必须全部使用 %s 文件" % (field, extension)
            )

    per_day = collections.defaultdict(list)
    problems = []
    span = re.match(r"^(\d{4}-\d{2}-\d{2})至\d{2}-\d{2}$", payload.get("week", ""))
    if not span:
        raise HumanInterventionRequired("week 参数格式应为 YYYY-MM-DD至MM-DD")
    start_date = datetime.datetime.strptime(span.group(1), "%Y-%m-%d").date()
    expected_end = start_date + datetime.timedelta(days=6)
    end_label = payload.get("week", "").split("至", 1)[1]
    if end_label != expected_end.strftime("%m-%d"):
        raise HumanInterventionRequired("week 期次结束日期与 7 天周期不匹配")
    expected_dates = [
        (start_date + datetime.timedelta(days=offset)).isoformat()
        for offset in range(7)
    ]
    actual_dates = sorted(set((row.get("日期") or "").strip() for row in rows))
    if actual_dates != expected_dates:
        problems.append(
            "台账日期与期次标签不一致；期次应为 %s 至 %s，实际为 %s" %
            (expected_dates[0], expected_dates[-1], actual_dates)
        )
    from forms import get_form
    for row in rows:
        per_day[row.get("日期", "")].append(row.get("时点", ""))
        form_id = (row.get("形态") or "compare").strip().lower()
        try:
            issues = get_form(form_id).check(row, None)
        except Exception as exc:
            issues = ["插件自检异常：%s: %s" % (type(exc).__name__, exc)]
        for issue in issues or []:
            problems.append("%s %s %s：%s" % (
                row.get("日期"), row.get("时点"), form_id, issue
            ))
    if len(per_day) != 7 or any(
        sorted(times) != ["07:00", "11:00", "19:00"]
        for times in per_day.values()
    ):
        problems.append("排期必须覆盖 7 天，每天各有 07:00/11:00/19:00 三个槽位")
    if problems:
        raise HumanInterventionRequired(
            "整周排期/形态校验未通过：\n" + "\n".join(problems[:80])
        )
    return rows


def inspect_week(payload):
    """只读 dry-run 摘要；不创建任务、不写任何生产产物。"""
    rows = _load_week(payload)
    try:
        roots = frozen_output_paths(payload)
    except HumanInterventionRequired:
        # dry-run 允许任务尚未固化的历史 payload，只读展示当前配置目录。
        from core import config as C

        roots = {
            "imgdir": C.IMGDIR,
            "outdir": C.OUTDIR,
        }
    imgdir = roots["imgdir"]
    videodir = os.path.join(roots["outdir"], "新形态")
    existing_images = sum(
        1 for row in rows
        if os.path.isfile(os.path.join(imgdir, row["成图"]))
    )
    existing_videos = sum(
        1 for row in rows
        if os.path.isfile(os.path.join(videodir, row["视频文件名"]))
    )
    return {
        "schedule_path": payload["schedule_path"],
        "week": payload["week"],
        "items": len(rows),
        "forms": dict(collections.Counter(row.get("形态", "") for row in rows)),
        "existing_images": existing_images,
        "missing_images": len(rows) - existing_images,
        "existing_videos": existing_videos,
        "missing_videos": len(rows) - existing_videos,
        "output_dir": videodir,
        "publish": "全周预检通过后仍需用户确认，不自动发布",
    }


def produce_week(store, ctx, child_steps_factory=None):
    """逐条执行子任务；子任务转人工时整周同步转人工，已完成的子任务不重复执行。

    ctx["renew_lease"] 由 runner 注入，背后是后台心跳；它一旦抛 LeaseLost，
    父任务既不会再启动下一个子任务，也不会写成功终态。
    """
    payload = ctx["payload"]
    parent_id = ctx["task_id"]
    keys = ctx["outputs"]["validate_week"]["keys"]
    output_roots = frozen_output_paths(payload)
    _assert_schedule_unchanged(
        payload["schedule_path"],
        ctx["outputs"]["validate_week"]["schedule_sha256"],
    )
    child_ids = []
    child_runner = __import__(
        "core.workflow.runner", fromlist=["WorkflowRunner"]
    ).WorkflowRunner(store)
    child_steps = (child_steps_factory or build_content_steps)(store)

    for key in keys:
        ctx["renew_lease"]()
        child_id = content_task_id(
            payload.get("period", "本周"), payload["week"], key,
            snapshot=payload.get("snapshot_salt"),
        )
        child_payload = {
            "schedule_path": payload["schedule_path"],
            "key": key,
            "week": payload["week"],
            "period": payload.get("period", "本周"),
            "schedule_sha256": ctx["outputs"]["validate_week"]["schedule_sha256"],
            "output_paths": dict(output_roots),
        }
        if payload.get("reuse_existing"):
            child_payload["approved_existing"] = [
                "render_image", "compose_video"
            ]

        child = store.get_task(child_id)
        if child is None:
            child = store.create_task(
                "content_production", child_payload, task_id=child_id
            )
        elif (
            child["kind"] != "content_production"
            or child["payload"].get("schedule_path") != payload["schedule_path"]
            or child["payload"].get("schedule_sha256")
                != ctx["outputs"]["validate_week"]["schedule_sha256"]
        ):
            raise HumanInterventionRequired(
                "子任务已有不同排期快照，拒绝复用：" + child_id
            )

        store.add_event(
            parent_id, "child_task",
            "处理周任务条目 %s" % key,
            step_name="produce_week",
            details={"child_task_id": child_id, "key": key},
        )
        child_ids.append(child_id)

        if child["status"] == TASK_NEEDS_HUMAN:
            raise HumanInterventionRequired(_child_gate_message(
                child_id, key, child.get("error")
            ))
        result = child_runner.run(
            child_id, child_steps, resume=True
        )
        ctx["renew_lease"]()
        if result.status == TASK_NEEDS_HUMAN:
            raise HumanInterventionRequired(_child_gate_message(
                child_id, key, result.error
            ))
        if result.status != TASK_COMPLETED:
            raise RuntimeError(
                "子任务未完成：%s key=%s status=%s error=%s" %
                (child_id, key, result.status, result.error or "")
            )

    _assert_schedule_unchanged(
        payload["schedule_path"],
        ctx["outputs"]["validate_week"]["schedule_sha256"],
    )
    return {"child_task_ids": child_ids, "completed": len(child_ids)}


def _child_gate_message(child_id, key, reason):
    return (
        "子任务需要人工处理：child_task_id=%s，key=%s，原因：%s；"
        "先解锁子任务，再恢复周任务。" % (child_id, key, reason or "未记录原因")
    )


def build_week_steps(store, child_steps_factory=None):
    """父任务工作流；每条内容由独立子任务负责，可单条恢复。"""

    def validate_week(ctx):
        schedule_hash = file_sha256(ctx["payload"]["schedule_path"])
        expected_hash = ctx["payload"].get("schedule_sha256")
        if expected_hash and schedule_hash != expected_hash:
            raise HumanInterventionRequired(
                "周排期与创建任务时的快照不一致，拒绝继续生产。"
            )
        rows = _load_week(ctx["payload"])
        _assert_schedule_unchanged(
            ctx["payload"]["schedule_path"], schedule_hash
        )
        keys = [
            "%s_%s" % (row["日期"], row["时点"].replace(":", ""))
            for row in rows
        ]
        store.add_artifact(
            ctx["task_id"], "schedule", ctx["payload"]["schedule_path"],
            step_name="validate_week",
            metadata={
                "items": len(rows), "keys": keys,
                "schedule_sha256": schedule_hash,
            },
        )
        return {
            "items": len(rows), "keys": keys,
            "schedule_sha256": schedule_hash,
        }

    def produce_week_step(ctx):
        return produce_week(store, ctx, child_steps_factory)

    def week_quality_gate(ctx):
        from core import config as C

        payload = ctx["payload"]
        script_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        preflight = os.path.join(script_dir, "preflight.py")
        outdir = os.path.join(frozen_output_paths(payload)["outdir"], "新形态")
        _assert_schedule_unchanged(
            payload["schedule_path"],
            ctx["outputs"]["validate_week"]["schedule_sha256"],
        )
        os.makedirs(outdir, exist_ok=True)
        # 全周预检报告写到任务专属运行时目录，不进仓库、不覆盖受跟踪文件。
        report = C.task_report_path(ctx["task_id"], "week_preflight.json")
        os.makedirs(os.path.dirname(report), exist_ok=True)
        cmd = [
            sys.executable, preflight,
            "--sched", payload["schedule_path"],
            "--outdir", outdir,
            "--new",
            "--report", report,
        ]
        ctx["renew_lease"]()
        proc = run_preflight(
            cmd, script_dir, preflight_timeout(DEFAULT_WEEK_PREFLIGHT_TIMEOUT)
        )
        ctx["renew_lease"]()
        _assert_schedule_unchanged(
            payload["schedule_path"],
            ctx["outputs"]["validate_week"]["schedule_sha256"],
        )
        if proc.returncode != 0:
            if os.path.isfile(report):
                store.add_artifact(
                    ctx["task_id"], "week_quality_report", report,
                    step_name="week_quality_gate",
                    metadata={"items": 21, "mode": "new", "partial": False, "passed": False},
                )
            detail = (proc.stdout or "") + "\n" + (proc.stderr or "")
            raise HumanInterventionRequired(
                "全周预检未通过（退出码 %d）：%s" %
                (proc.returncode, detail[-8000:])
            )
        if not os.path.isfile(report):
            raise RuntimeError("全周预检返回成功但未生成报告")
        store.add_artifact(
            ctx["task_id"], "week_quality_report", report,
            step_name="week_quality_gate",
            metadata={"items": 21, "mode": "new", "partial": False},
        )
        # 21 条各自写一份发布回执：父任务只出一次全周预检，但发布是逐条做的，
        # 每条都要能独立证明"这条视频通过了本任务的全周预检"。
        from core import publish_gate
        from api import image as image_api

        receipts = []
        for row in _load_week(payload):
            video = os.path.join(outdir, (row.get("视频文件名") or "").strip())
            receipts.append(publish_gate.write_receipt(
                task_id=ctx["task_id"],
                period=payload.get("period") or "本周",
                week=payload["week"],
                key=image_api.key_of(row),
                video_path=video,
                report_path=report,
                passed=True,
                frame_checked=True,
            ))
        return {
            "quality": "passed",
            "items": 21,
            "quality_report": report,
            "publish_receipts": receipts,
            "publish_state": "awaiting_user_confirmation",
        }

    return [
        WorkflowStep("validate_week", validate_week, max_attempts=1),
        WorkflowStep("produce_week", produce_week_step, max_attempts=1),
        WorkflowStep("week_quality_gate", week_quality_gate, max_attempts=1),
    ]
