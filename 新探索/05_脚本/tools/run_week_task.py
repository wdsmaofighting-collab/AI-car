# -*- coding: utf-8 -*-
"""AI评车整周 21 条自动生产入口。

默认 dry-run；--run 才创建任务并生产。
只读取已批准台账，最终只生成待用户确认的发布物料，不自动发布。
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


def main(argv=None):
    ap = argparse.ArgumentParser(description="AI评车整周 21 条自动生产")
    ap.add_argument("--sched", help="已批准的排期 CSV；默认按 --week 查找")
    ap.add_argument("--week", help="期次标签，例如 2026-12-21至12-27")
    ap.add_argument("--period", default="本周")
    ap.add_argument("--db", help="任务数据库路径")
    ap.add_argument("--reuse-existing", action="store_true",
                    help="明确授权本周任务复用已有成图/成片；默认发现历史产物会暂停")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--run", action="store_true", help="实际执行 21 条生产和全周预检")
    mode.add_argument("--resume", metavar="TASK_ID", help="恢复已有周任务")
    ap.add_argument("--rebuild-task", dest="rebuild_task", action="store_true",
                    help="台账快照已变化时，按当前台账新建一个快照周任务（旧任务保留不动）")
    ap.add_argument("--confirm-snapshot", metavar="SHA256", default=None,
                    help="确认当前台账 SHA256，仅在 --rebuild-task 时使用")
    args = ap.parse_args(argv)

    if args.resume:
        store = TaskStore(args.db)
        task = store.get_task(args.resume)
        if task is None:
            ap.error("任务不存在：" + args.resume)
        if task["kind"] != "weekly_production":
            ap.error("该任务不是 weekly_production")
        payload = task["payload"]
        _configure(payload)
        steps = __import__(
            "core.workflow.weekly", fromlist=["build_week_steps"]
        ).build_week_steps(store)
        result = WorkflowRunner(store).run(args.resume, steps, resume=True)
        print(json.dumps({
            "task_id": result.task_id,
            "status": result.status,
            "outputs": result.outputs,
            "failed_step": result.failed_step,
            "error": result.error,
        }, ensure_ascii=False, indent=2, default=str))
        return 0 if result.status == "completed" else 1

    if not args.week:
        ap.error("新任务必须提供 --week")
    schedule = args.sched or os.path.join(
        BASE, "新探索", "02_参数库",
        "排期台账_%s.csv" % args.week
    )
    if not os.path.isabs(schedule):
        schedule = os.path.join(BASE, schedule)
    schedule = os.path.abspath(schedule)
    from core.workflow.content import file_sha256
    from core.workflow.ids import weekly_task_id
    from core.workflow.snapshot import output_roots, rebuild_salt

    try:
        schedule_hash = file_sha256(schedule)
    except OSError as exc:
        ap.error("无法读取排期台账：%s" % exc)
    salt = rebuild_salt(args, schedule_hash)
    payload = {
        "schedule_path": schedule,
        "schedule_sha256": schedule_hash,
        "week": args.week,
        "period": args.period,
        "reuse_existing": bool(args.reuse_existing),
        "output_paths": output_roots(BASE, args.period, args.week),
    }
    if salt:
        payload["snapshot_salt"] = salt
    _configure(payload)

    from core.workflow.weekly import inspect_week, build_week_steps
    if not args.run:
        try:
            report = inspect_week(payload)
        except Exception as exc:
            ap.error("%s: %s" % (type(exc).__name__, exc))
        report["reuse_existing_authorized"] = bool(args.reuse_existing)
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        print("\n这是 dry-run：未创建任务、未写入图片/视频/台账。传 --run 才会实际生产。")
        return 0

    store = TaskStore(args.db)
    task_id = weekly_task_id(args.period, args.week, snapshot=payload.get("snapshot_salt"))
    task = store.get_task(task_id)
    if task is None:
        task = store.create_task("weekly_production", payload, task_id=task_id)
    elif (
        task["kind"] != "weekly_production"
        or task["payload"].get("schedule_sha256") != schedule_hash
        or task["payload"].get("schedule_path") != schedule
        or bool(task["payload"].get("reuse_existing"))
            != bool(args.reuse_existing)
    ):
        ap.error(
            "该期次已有不同排期快照的周任务，快照不可原地改写。"
            "确认新台账无误后重建：加 --rebuild-task --confirm-snapshot %s"
            % schedule_hash
        )
    result = WorkflowRunner(store).run(
        task_id, build_week_steps(store)
    )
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
