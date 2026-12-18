# -*- coding: utf-8 -*-
"""任务快照：把“这一轮生产用哪份台账、往哪个目录写”固化进任务，事后不可改写。

规则：
1. 任务创建时记录排期台账 SHA256 与产物根目录，执行期间只认这两项；
2. 台账内容变了，不允许原地改快照，只能新建一个带快照指纹的任务（旧任务保留）；
3. 新建快照必须显式确认（--confirm-snapshot 传入当前台账 SHA256），防止手误。
"""
import os


def output_roots(workspace_base, period, week):
    """产物根目录。只由期次标签决定，不受执行时环境变量影响。"""
    base = os.path.join(workspace_base, "新探索")
    period_week = "%s_%s" % (period, week)
    outdir = os.path.abspath(os.path.join(base, "04_成片", period_week))
    return {
        "imgdir": os.path.abspath(os.path.join(base, "03_对比方案", period_week)),
        "outdir": outdir,
        # 视频目录同样冻结：新形态成片落在 <周目录>/新形态/，发布与预检都读这里
        "videodir": os.path.abspath(os.path.join(outdir, "新形态")),
    }


def snapshot_salt(schedule_sha256):
    """快照指纹：台账内容哈希前缀，用于派生新任务 ID。"""
    digest = (schedule_sha256 or "").strip().lower()
    if len(digest) < 12:
        raise ValueError("排期快照 SHA256 不合法")
    return digest[:12]


def rebuild_salt(args, schedule_sha256):
    """解析 --rebuild-task / --confirm-snapshot；条件不满足直接终止。"""
    if not getattr(args, "rebuild_task", False):
        if getattr(args, "confirm_snapshot", None):
            raise SystemExit("--confirm-snapshot 只能与 --rebuild-task 一起使用")
        return None
    actual = (schedule_sha256 or "").strip().lower()
    confirmed = (getattr(args, "confirm_snapshot", "") or "").strip().lower()
    if not confirmed:
        raise SystemExit(
            "重建快照必须显式确认：--confirm-snapshot %s" % actual
        )
    if confirmed != actual:
        raise SystemExit(
            "确认的 SHA256 与当前台账不一致，拒绝重建：确认 %s / 实际 %s"
            % (confirmed, actual)
        )
    return snapshot_salt(actual)
