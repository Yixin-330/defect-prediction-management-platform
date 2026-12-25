import os
import logging
from pathlib import Path
from git import Repo, GitCommandError

logger = logging.getLogger(__name__)

# 本地克隆目录放在项目根目录（与后端代码目录 backen/ 分离），不依赖进程启动时的工作目录。
# 不能放在 backen/ 下：uvicorn --reload 会监视 backen/ 下所有 *.py，克隆任何含 .py 的仓库
# 都会触发重载，导致内存里的任务状态（task_status_db）被清空、正在跑的克隆/训练任务被中断。
_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
CLONED_REPOS_DIR = os.path.join(os.path.dirname(_BACKEND_DIR), "cloned_repos")
# 旧版本把仓库克隆在 backen/cloned_repos，保留该路径用于兼容读取历史克隆
LEGACY_CLONED_REPOS_DIR = os.path.join(_BACKEND_DIR, "cloned_repos")


def _repo_name(repo_url: str) -> str:
    return repo_url.rstrip("/").split("/")[-1].replace(".git", "")


def repo_local_path(repo_url: str) -> str:
    """按 URL 推导本地克隆目录的绝对路径。"""
    return os.path.join(CLONED_REPOS_DIR, _repo_name(repo_url))


def _resolve_local_repo(repo_url: str, commit_hash: str):
    """先按 URL 找目录；找不到时在克隆根目录里挑能解析该提交的仓库。"""
    primary = repo_local_path(repo_url)
    if os.path.exists(primary):
        return primary
    root = Path(CLONED_REPOS_DIR)
    if root.is_dir():
        for path in sorted(root.iterdir()):
            if not path.is_dir():
                continue
            try:
                Repo(str(path)).commit(commit_hash)
                return str(path)
            except Exception:
                continue
    # 兼容旧版本克隆在 backen/cloned_repos 下的仓库
    legacy = Path(LEGACY_CLONED_REPOS_DIR)
    if legacy.is_dir():
        for path in sorted(legacy.iterdir()):
            if not path.is_dir():
                continue
            try:
                Repo(str(path)).commit(commit_hash)
                return str(path)
            except Exception:
                continue
    return None


def clone_and_parse_repo(repo_url: str, local_dir: str = CLONED_REPOS_DIR):
    # 1. 确保本地存放仓库的文件夹存在
    os.makedirs(local_dir, exist_ok=True)

    # 2. 从 URL 中提取仓库名，比如 https://github.com/xxx/MyRepo.git 提取出 MyRepo
    repo_path = os.path.join(local_dir, _repo_name(repo_url))

    # 3. 如果本地已经有这个仓库了，就拉取更新；没有就克隆
    if os.path.exists(repo_path):
        repo = Repo(repo_path)
        # 本地已有仓库：尝试 pull 更新，失败则降级使用本地版本，避免网络问题阻断解析
        try:
            repo.remotes.origin.pull()
        except GitCommandError as e:
            logger.warning("git pull 失败，降级使用本地已有仓库: %s", e)
    else:
        repo = Repo.clone_from(repo_url, repo_path)

    # 4. 读取全部提交历史（不再截断，保证根据仓库导出的数据集完整）
    commits = []
    for commit in repo.iter_commits():
        commits.append({
            "hash": commit.hexsha,
            "author": commit.author.name,
            "email": commit.author.email,
            "message": commit.message.strip(),
            "date": commit.committed_datetime.isoformat()
        })

    return commits


def get_commit_diff(repo_url: str, commit_hash: str):
    repo_path = _resolve_local_repo(repo_url, commit_hash)
    if repo_path is None:
        logger.warning("未找到可解析提交 %s 的本地克隆目录（仓库 %s）", commit_hash[:8], repo_url)
        return ""
    try:
        repo = Repo(repo_path)
        commit = repo.commit(commit_hash)
        # 获取该提交与其父提交的 diff；拼接全部文件，不再只返回第一个
        if commit.parents:
            diffs = commit.parents[0].diff(commit, create_patch=True)
            patches = []
            for item in diffs:
                raw = item.diff
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", errors="replace")
                if raw:
                    patches.append(raw)
            return "\n".join(patches) if patches else "无差异内容"
        return "初始提交，无父节点差异"
    except Exception as e:
        return f"获取 diff 失败: {str(e)}"
