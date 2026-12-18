# -*- coding: utf-8 -*-
"""AI评车 2.0 任务中心 CLI（只管理任务，不触发视频生产或发布）。

示例：
  python tools/taskctl.py create --kind manual --payload-json '{"topic":"SUV销量观察"}'
  python tools/taskctl.py status <task_id>
  python tools/taskctl.py list --status failed
  python tools/taskctl.py events <task_id>
  python tools/taskctl.py artifacts <task_id>
  python tools/taskctl.py evidence <task_id>
  python tools/taskctl.py resolve-human <task_id> --step verify_data
  python tools/taskctl.py lease <task_id>
  python tools/taskctl.py unlock-lease <task_id> --confirm-no-process
"""
import argparse
import json
import os
import sys

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from core.tasks.store import TaskStore


def main(argv=None):
    parser = argparse.ArgumentParser(description="AI评车 2.0 本地任务中心")
    parser.add_argument("--db", help="SQLite 数据库路径；默认 ~/.ai-car/runtime/tasks.sqlite3")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create", help="创建任务")
    create.add_argument("--kind", required=True)
    create.add_argument("--payload-json", default="{}")

    status = sub.add_parser("status", help="查看任务")
    status.add_argument("task_id")

    listing = sub.add_parser("list", help="列出最近任务")
    listing.add_argument("--status", choices=[
        "pending", "running", "completed", "failed", "needs_human"
    ])
    listing.add_argument("--limit", type=int, default=30)

    events = sub.add_parser("events", help="查看任务事件")
    events.add_argument("task_id")

    artifacts = sub.add_parser("artifacts", help="查看任务产物")
    artifacts.add_argument("task_id")

    evidence = sub.add_parser("evidence", help="查看任务证据")
    evidence.add_argument("task_id")

    resolve = sub.add_parser("resolve-human", help="人工处理后解锁指定步骤")
    resolve.add_argument("task_id")
    resolve.add_argument("--step", required=True)
    resolve.add_argument("--resolution-json", default="{}")

    lease = sub.add_parser("lease", help="查看任务执行租约")
    lease.add_argument("task_id")

    unlock = sub.add_parser("unlock-lease", help="确认进程退出后强制清理租约")
    unlock.add_argument("task_id")
    unlock.add_argument("--confirm-no-process", action="store_true", required=True)

    args = parser.parse_args(argv)
    store = TaskStore(args.db)
    if args.command == "create":
        try:
            payload = json.loads(args.payload_json)
        except ValueError as exc:
            parser.error("payload-json 不是合法 JSON：%s" % exc)
        if not isinstance(payload, dict):
            parser.error("payload-json 顶层必须是 JSON object")
        result = store.create_task(args.kind, payload)
    elif args.command == "status":
        result = store.get_task(args.task_id)
        if result is None:
            parser.error("任务不存在：" + args.task_id)
        result["artifacts"] = store.list_artifacts(args.task_id)
        result["evidence"] = store.list_evidence(args.task_id)
    elif args.command == "events":
        result = store.list_events(args.task_id)
    elif args.command == "artifacts":
        result = store.list_artifacts(args.task_id)
    elif args.command == "evidence":
        result = store.list_evidence(args.task_id)
    elif args.command == "resolve-human":
        try:
            resolution = json.loads(args.resolution_json)
        except ValueError as exc:
            parser.error("resolution-json 不是合法 JSON：%s" % exc)
        if not isinstance(resolution, dict):
            parser.error("resolution-json 顶层必须是 JSON object")
        result = store.resolve_human_step(args.task_id, args.step, resolution)
    elif args.command == "lease":
        result = store.get_task_lease(args.task_id)
    elif args.command == "unlock-lease":
        result = {"released": store.force_release_task_lease(args.task_id)}
    else:
        result = store.list_tasks(status=args.status, limit=args.limit)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
