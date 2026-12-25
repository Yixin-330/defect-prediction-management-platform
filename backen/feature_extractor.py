# [AI生成-人工修改] 来源：AI 生成初稿，按 data/calc_kamei14.py 口径整理为在线特征提取模块
"""按 A 同学 calc_kamei14.py 口径从本地 Git 仓库在线提取 14 维变更特征（克隆入库时回填）。"""
import math
import os
from datetime import timezone

from git import Repo

FEATURES = "ns nd nf entropy la ld lt fix ndev age nuc exp rexp sexp".split()
FIX_KEYWORDS = ("fix", "bug", "error", "issue", "crash")


def _entropy(file_line_counts):
    """按各文件改动行数占比计算香农熵，保留 4 位小数。"""
    total = sum(file_line_counts)
    if total == 0:
        return 0.0
    ent = 0.0
    for lines in file_line_counts:
        if lines > 0:
            p = lines / total
            ent -= p * math.log2(p + 1e-8)
    return round(ent, 4)


def _parent_lines(commit, paths):
    """统计被修改文件在父提交中的总行数（lt）；新增/二进制文件按 0 累加。"""
    if commit is None or not commit.parents:
        return 0
    parent = commit.parents[0]
    total = 0
    for fname in paths:
        try:
            content = (parent.tree / fname).data_stream.read().decode("utf-8", errors="ignore")
            total += len(content.splitlines())
        except Exception:
            continue
    return total


def extract_features(repo_path):
    """返回 {commit_hash: {14 维特征}}；按提交时间从旧到新累计文件/作者历史。"""
    repo = Repo(repo_path)
    commits = list(repo.iter_commits())
    commits.reverse()  # 旧→新，保证历史只包含更早提交
    file_history, author_history, result = {}, {}, {}
    for commit in commits:
        try:
            files = commit.stats.files or {}
        except Exception:
            files = {}
        author = commit.author.name
        when = commit.committed_datetime
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)

        insertions = {p: int(s.get("insertions", 0)) for p, s in files.items()}
        deletions = {p: int(s.get("deletions", 0)) for p, s in files.items()}
        subsystems, directories = set(), set()
        for fname in files:
            parts = fname.split("/")
            subsystems.add(parts[0] if len(parts) > 1 else "root")
            directories.add(os.path.dirname(fname) or "root")

        nuc = ndev = 0
        age = 0.0
        for fname in files:
            hist = file_history.get(fname)
            if hist:
                nuc += hist["nuc"]
                ndev = max(ndev, len(hist["devs"]))
                if hist.get("last_time"):
                    days = (when - hist["last_time"]).total_seconds() / 86400.0
                    age = max(age, days)

        history = author_history.get(author, {"exp": 0, "times": [], "dir_counts": {}})
        rexp = 0.0
        for past in history["times"]:
            years_ago = (when - past).total_seconds() / 86400.0 / 365.0
            rexp += 1.0 / (years_ago + 1.0)
        sexp = sum(history["dir_counts"].get(d, 0) for d in subsystems)
        msg = (commit.message or "").lower()
        fix = 1 if any(k in msg for k in FIX_KEYWORDS) else 0

        feat = {
            "ns": len(subsystems), "nd": len(directories), "nf": len(files),
            "entropy": _entropy([insertions[p] + deletions[p] for p in files]),
            "la": sum(insertions.values()), "ld": sum(deletions.values()),
            "lt": _parent_lines(commit, files), "fix": fix, "ndev": ndev,
            "age": round(max(age, 0.0), 2), "nuc": nuc, "exp": history["exp"],
            "rexp": round(rexp, 2), "sexp": sexp,
        }
        if not files:
            # merge/空改动提交无 diff 可提特征：给模型契约允许的最小合法值，避免整批预测被拒
            feat.update({"ns": 1, "nd": 1, "nf": 1, "la": 1, "ld": 0})
        result[commit.hexsha] = feat

        for fname in files:
            hist = file_history.setdefault(fname, {"nuc": 0, "devs": set(), "last_time": None})
            hist["nuc"] += 1
            hist["devs"].add(author)
            hist["last_time"] = when
        history["exp"] += 1
        history["times"].append(when)
        for d in subsystems:
            history["dir_counts"][d] = history["dir_counts"].get(d, 0) + 1
        author_history[author] = history
    return result
