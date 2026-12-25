# [AI生成-人工修改] AI 来源标注：AI 生成初稿，人工补充边界处理与测试
# 职责：基于 git 历史的启发式 SZZ 标注——识别修复提交，用 blame 回溯被改/删行最初来源提交并标为缺陷引入提交。
"""启发式 SZZ 标注：仅依赖本地 git 仓库，输出 {commit_sha: 0|1}。

规则（写进报告时要说明其局限）：
1. 修复提交：提交信息含 fix/bug/hotfix/patch/resolve/close/crash/error 等词，且不是合并提交；
2. 对修复提交相对第一父提交的 diff，取每个文件“旧文件侧被修改/删除的行区间”；
3. 在父提交上用 `git blame -M -C` 回溯这些行的最初来源提交，标为 is_bug_inducing=1；
4. 根提交（仓库初始导入）不作为缺陷引入提交，未命中者标 0。

已知局限：依赖提交信息质量、blame 对重命名/大重构的跟踪有限、会误伤格式化提交等。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

FIX_PATTERN = re.compile(
    r"\b(fix|fixes|fixed|bugfix|hotfix|bug|bugs|patch|resolve|resolved|resolves|"
    r"close|closed|closes|crash|error)\b",
    re.IGNORECASE,
)
_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class SZZError(RuntimeError):
    """仓库不可用或 git 命令失败。"""


def _git(repo_path: str, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_path), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise SZZError(f"git {' '.join(args)} 失败: {proc.stderr.strip()[:200]}")
    return proc.stdout


def is_fix_commit(message: str) -> bool:
    """按提交信息判断是否为修复提交（启发式）。"""
    return bool(FIX_PATTERN.search(message or ""))


def _diff_ranges(diff_text: str):
    """解析 unified=0 diff，产出 (旧文件路径, 起始行, 行数)；仅旧文件侧被改/删的行。"""
    old_path = None
    in_file = False
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            old_path, in_file = None, True
        elif in_file and line.startswith("--- "):
            path = line[4:].strip().strip('"')
            if path == "/dev/null":
                old_path = None
            else:
                old_path = path[2:] if path.startswith("a/") else path
        elif in_file and line.startswith("+++ "):
            continue
        elif old_path and line.startswith("@@ "):
            match = _HUNK_RE.match(line)
            if not match:
                continue
            start = int(match.group(1))
            count = int(match.group(2)) if match.group(2) is not None else 1
            if count > 0:
                yield old_path, start, count


def _blame_commits(repo_path: str, rev: str, path: str, start: int, count: int) -> set[str]:
    """在 rev 版本上 blame 指定行区间，返回这些行最初来源的提交集合。"""
    try:
        out = _git(
            repo_path, "blame", "--line-porcelain", "-M", "-C",
            "-L", f"{start},+{count}", rev, "--", path,
        )
    except SZZError:
        return set()
    return set(re.findall(r"^([0-9a-f]{40}) \d+ \d+", out, re.MULTILINE))


def label_repo(repo_path: str) -> dict:
    """返回 {"labels": {sha: 0|1}, "stats": {...}}，覆盖仓库全部分支?——HEAD 可达的全部提交。"""
    if not Path(repo_path).is_dir():
        raise SZZError(f"本地仓库目录不存在: {repo_path}")
    try:
        _git(repo_path, "rev-parse", "--is-inside-work-tree")
    except SZZError as exc:
        raise SZZError(f"不是有效的 git 仓库: {repo_path}") from exc

    commits = _git(repo_path, "rev-list", "HEAD").split()
    labels = {sha: 0 for sha in commits}
    roots = set(_git(repo_path, "rev-list", "--max-parents=0", "HEAD").split())

    fix_commits = 0
    blamed_commits: set[str] = set()
    for sha in reversed(commits):  # 旧→新
        parents = _git(repo_path, "rev-list", "--parents", "-n", "1", sha).split()[1:]
        if len(parents) != 1:
            continue  # 根提交与合并提交不作为修复提交
        message = _git(repo_path, "log", "-1", "--format=%B", sha)
        if not is_fix_commit(message):
            continue
        fix_commits += 1
        parent = parents[0]
        try:
            diff_text = _git(
                repo_path, "diff", "--unified=0", "--no-color", "--no-ext-diff",
                "--find-renames", parent, sha,
            )
        except SZZError:
            continue
        for path, start, count in _diff_ranges(diff_text):
            for source in _blame_commits(repo_path, parent, path, start, count):
                if source in labels and source not in roots and source != sha:
                    blamed_commits.add(source)
                    labels[source] = 1

    stats = {
        "total_commits": len(commits),
        "fix_commits": fix_commits,
        "positive_commits": len(blamed_commits),
        "label_source": "szz-heuristic-v1",
    }
    return {"labels": labels, "stats": stats}
