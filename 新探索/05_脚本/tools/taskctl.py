# -*- coding: utf-8 -*-
"""AI评车 2.0 任务中心 CLI（只管理任务，不触发视频生产或发布）。

示例：
  python tools/taskctl.py create --kind manual --payload-json '{"topic":"SUV销量观察"}'
  python tools/taskctl.py status <task_id>
  python tools/taskctl.py list --status failed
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
    else:
        result = store.list_tasks(status=args.status, limit=args.limit)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
