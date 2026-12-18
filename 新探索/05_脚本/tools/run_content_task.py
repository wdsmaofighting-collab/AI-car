# -*- coding: utf-8 -*-
"""AI评车单条内容生产入口。

默认只做 dry-run 检查；必须显式传 --run 才会写成图、成片和预检报告。
不刷新数据、不改排期、不发布。
"""
import argparse
import json
import os
import sys

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.dirname(os.path.dirname(SCRIPTS))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from core.tasks.store import TaskStore
from core.workflow.runner import WorkflowRunner


def _configure(payload):
    os.environ["CAR_SCHED"] = os.path.abspath(payload["schedule_path"])
    os.environ["CAR_WEEK"] = payload["week"]
    os.environ["CAR_PERIOD"] = payload.get("period", "本周")


def _dry_inspect(payload):
    from forms import get_form
    from core.workflow.content import _load_record, _paths

    index, rec = _load_record(payload)
    form_id = (rec.get("形态") or "compare").strip().lower()
    problems = get_form(form_id).check(rec, None)
    paths = _paths(payload, rec)
    return {
        "task_kind": "content_production",
        "key": payload["key"],
        "form_id": form_id,
        "row_index": index,
        "title": rec.get("标题") or rec.get("短标题") or "",
        "problems": problems,
        "image_exists": os.path.isfile(paths["image_path"]),
        "video_exists": os.path.isfile(paths["video_path"]),
        "schedule_path": paths["schedule_path"],
        "image_path": paths["image_path"],
        "video_path": paths["video_path"],
        "quality_gate": "preflight.py --new",
        "publish": "不会自动发布，需用户确认",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="AI评车单条自动生产")
    ap.add_argument("--sched", help="已批准的排期 CSV；默认按 --week 查找")
    ap.add_argument("--week", help="期次标签，例如 2026-12-21至12-27")
    ap.add_argument("--period", default="本周", help="产物期次前缀，默认 本周")
    ap.add_argument("--key", help="台账 key，例如 2026-12-21_0700")
    ap.add_argument("--db", help="任务数据库路径")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--run", action="store_true", help="实际生成成图/成片并执行预检")
    mode.add_argument("--resume", metavar="TASK_ID", help="恢复已有任务")
    ap.add_argument("--rebuild-task", dest="rebuild_task", action="store_true",
                    help="台账快照已变化时，按当前台账新建一个快照任务（旧任务保留不动）")
    ap.add_argument("--confirm-snapshot", metavar="SHA256", default=None,
                    help="确认当前台账 SHA256，仅在 --rebuild-task 时使用")
    args = ap.parse_args(argv)

    if args.resume:
        store = TaskStore(args.db)
        task = store.get_task(args.resume)
        if task is None:
            ap.error("任务不存在：" + args.resume)
        if task["kind"] != "content_production":
            ap.error("该任务不是 content_production")
        payload = task["payload"]
        _configure(payload)
        steps = __import__(
            "core.workflow.content", fromlist=["build_content_steps"]
        ).build_content_steps(store)
        result = WorkflowRunner(store).run(args.resume, steps, resume=True)
        print(json.dumps(result.__dict__, ensure_ascii=False, indent=2, default=str))
        return 0 if result.status == "completed" else 1

    if not args.week:
        ap.error("新任务必须提供 --week")
    if not args.key:
        ap.error("新任务必须提供 --key")
    schedule = args.sched or os.path.join(
        BASE, "新探索", "02_参数库",
        "排期台账_%s.csv" % args.week
    )
    if not os.path.isabs(schedule):
        schedule = os.path.join(BASE, schedule)
    schedule = os.path.abspath(schedule)
    from core.workflow.content import file_sha256
    from core.workflow.ids import content_task_id
    from core.workflow.snapshot import output_roots, rebuild_salt

    try:
        schedule_hash = file_sha256(schedule)
    except OSError as exc:
        ap.error("无法读取排期台账：%s" % exc)
    salt = rebuild_salt(args, schedule_hash)
    payload = {
        "schedule_path": schedule,
        "schedule_sha256": schedule_hash,
        "key": args.key,
        "week": args.week,
        "period": args.period,
        "output_paths": output_roots(BASE, args.period, args.week),
    }
    if salt:
        payload["snapshot_salt"] = salt
    _configure(payload)

    if not args.run:
        try:
            report = _dry_inspect(payload)
        except Exception as exc:
            ap.error("%s: %s" % (type(exc).__name__, exc))
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        print("\n这是 dry-run：未创建任务、未写入图片/视频/台账。传 --run 才会实际生产。")
        return 0 if not report["problems"] else 1

    store = TaskStore(args.db)
    task_id = content_task_id(
        args.period, args.week, args.key, snapshot=payload.get("snapshot_salt")
    )
    task = store.get_task(task_id)
    if task is None:
        task = store.create_task("content_production", payload, task_id=task_id)
    elif (
        task["kind"] != "content_production"
        or task["payload"].get("schedule_sha256") != payload["schedule_sha256"]
        or task["payload"].get("schedule_path") != schedule
    ):
        ap.error(
            "该期次/条目已有不同排期快照的任务，快照不可原地改写。"
            "确认新台账无误后重建：加 --rebuild-task --confirm-snapshot %s"
            % payload["schedule_sha256"]
        )
    steps = __import__(
        "core.workflow.content", fromlist=["build_content_steps"]
    ).build_content_steps(store)
    result = WorkflowRunner(store).run(task["task_id"], steps)
    print(json.dumps({
        "task_id": result.task_id,
        "status": result.status,
        "outputs": result.outputs,
        "failed_step": result.failed_step,
        "error": result.error,
    }, ensure_ascii=False, indent=2, default=str))
    return 0 if result.status == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
