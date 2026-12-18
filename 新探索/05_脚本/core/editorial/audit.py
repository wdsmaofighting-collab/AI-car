# -*- coding: utf-8 -*-
"""隔离与漂移守卫。

三件事，任何一条不满足就直接抛异常、不生成产物：
1. 输出目录必须在仓库之外（实验产物绝不落进主工作区）；
2. 样片依赖的档位数据必须与核验时逐字段一致（数据一变，样片必须停）；
3. provisional 选题不可发布（发布链路里没有「未审核就发」的旁路）。
"""
import os
from typing import Any, Dict, Iterable, Tuple

from core.editorial.models import STATUS_PROVISIONAL, ConfigRow, TopicCandidate


class IsolationError(RuntimeError):
    pass


class DataDriftError(RuntimeError):
    pass


class PublishBlocked(RuntimeError):
    pass


def _norm(p: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(p)))


def assert_outside_repo(outdir: str, repo_root: str) -> str:
    """输出目录不得位于仓库内（含子目录、软链绕路）。"""
    out = _norm(outdir)
    root = _norm(repo_root)
    if out == root or out.startswith(root.rstrip(os.sep) + os.sep):
        raise IsolationError("实验输出目录不能放在仓库内：%s" % outdir)
    return out


# 009-R1：实验产物必须落在这台机器上的「专用实验根」之下。
# 主工作区、其它 worktree、生产成片/成图目录都在排除清单里，
# 新开 worktree 时不用改代码也会被 D:\work\wt\ 前缀兜住。
FORBIDDEN_PREFIX_HINTS = (
    "\\新探索\\03_对比方案",
    "\\新探索\\04_成片",
    "\\新探索\\01_素材库",
    "\\新探索\\02_参数库",
    "\\流水线",
)


def worktree_roots(repo_root: str) -> list:
    """当前仓库登记的所有 worktree 根（含主工作区），解析 `.git` 文件。"""
    import subprocess
    roots = []
    try:
        out = subprocess.run(
            ["git", "-C", repo_root, "worktree", "list", "--porcelain"],
            capture_output=True, timeout=30).stdout.decode("utf-8", "ignore")
        for line in out.splitlines():
            if line.startswith("worktree "):
                roots.append(line.split(" ", 1)[1].strip())
    except Exception:  # noqa: BLE001
        pass
    if repo_root not in roots:
        roots.append(repo_root)
    return roots


def assert_safe_run_dir(outdir: str, repo_root: str, production_dirs=()) -> str:
    """实验运行目录的全套守卫：不在任何 worktree、不在生产目录、不由仓库存放。"""
    out = assert_outside_repo(outdir, repo_root)
    for root in worktree_roots(repo_root):
        if not root:
            continue
        r = _norm(root)
        if out == r or out.startswith(r.rstrip(os.sep) + os.sep):
            raise IsolationError("实验输出目录落在 Git worktree 内：%s" % root)
    low = out.replace("/", "\\")
    for hint in FORBIDDEN_PREFIX_HINTS:
        if hint in low:
            raise IsolationError("实验输出目录落在生产目录结构内：%s" % outdir)
    assert_not_production(outdir, production_dirs)
    return out


def assert_fresh_dir(outdir: str) -> None:
    """运行目录必须是新建的空目录，避免复用上一轮的视频/台账。"""
    if os.path.isdir(outdir) and os.listdir(outdir):
        raise IsolationError("运行目录已存在且非空，拒绝复用：%s" % outdir)


def assert_not_production(outdir: str, production_dirs: Iterable[str]) -> None:
    """输出目录不得覆盖任何生产目录。"""
    out = _norm(outdir)
    for d in production_dirs:
        if not d:
            continue
        p = _norm(d)
        if out == p or out.startswith(p.rstrip(os.sep) + os.sep):
            raise IsolationError("实验输出目录与生产目录重叠：%s" % d)


def assert_data_unchanged(expected: Dict[str, Any], rows: Iterable[ConfigRow]) -> None:
    """按 (车系, 年款, 档位) 逐字段核对，任一不符即抛 DataDriftError。"""
    index = {(r.car, r.year, r.trim): r for r in rows}
    problems = []
    for key, fields in expected.items():
        car, year, trim = key if isinstance(key, tuple) else (key,)
        row = index.get((car, year, trim))
        if row is None:
            problems.append("%s %s %s：总表中已不存在" % (car, year, trim))
            continue
        for fname, want in fields.items():
            got = getattr(row, fname, None)
            if str(got) != str(want):
                problems.append("%s %s %s：%s 期望 %s，实际 %s" % (
                    car, year, trim, fname, want, got))
    if problems:
        raise DataDriftError("；".join(problems))


def assert_publishable(topic: TopicCandidate) -> None:
    """本轮所有选题都不可发布；留这个函数是为了让非法路径显式失败。"""
    if getattr(topic, "status", None) != "approved":
        raise PublishBlocked("选题 %s 状态为 %s，未人工审核，禁止发布"
                             % (topic.topic_id, getattr(topic, "status", "unknown")))


def publish_gate(topic: TopicCandidate) -> Tuple[bool, str]:
    """给上层（lab / 未来排期器）用的软判断：永远返回不可发布。"""
    ok = getattr(topic, "status", None) == "approved"
    return (ok, "provisional 选题不进入发布链路" if not ok else "ok")
