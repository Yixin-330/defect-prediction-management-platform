# [AI生成] AI 来源标注：本测试文件由 WorkBuddy（腾讯混元）依据「单元测试任务与评分标准」自动生成，人工仅做格式调整
# 生成日期：2026-12-24
# 提示词归档：prompts/test_git_parser.md
# 覆盖模块：git_parser.py - clone_and_parse_repo / get_commit_diff
"""Git 解析模块单元测试：GitPython 全部通过 monkeypatch 隔离，无真实 clone/pull。"""
import os
from types import SimpleNamespace

import pytest
from git import GitCommandError

import git_parser


def _stub_os(monkeypatch, exists_result=True):
    """隔离 os.path.exists，避免污染全局 os 模块。"""
    fake_os = SimpleNamespace(
        makedirs=lambda *args, **kwargs: None,
        path=SimpleNamespace(exists=lambda path: exists_result, join=os.path.join),
    )
    monkeypatch.setattr(git_parser, "os", fake_os)


def _make_commit(hexsha="a" * 40, author="alice", email="a@e.com", message="init\n",
                 date="2023-11-09T17:15:22+00:00"):
    return SimpleNamespace(
        hexsha=hexsha,
        author=SimpleNamespace(name=author, email=email),
        message=message,
        committed_datetime=SimpleNamespace(isoformat=lambda: date),
    )


# 新目录克隆并解析提交
def test_clone_and_parse_repo_clones_new_directory(client, monkeypatch, tmp_path):
    # Arrange
    local_dir = tmp_path / "repos"
    captured = {}

    def _clone_from(url, path):
        captured["url"], captured["path"] = url, path
        return SimpleNamespace(iter_commits=lambda: [_make_commit()])

    monkeypatch.setattr(git_parser.Repo, "clone_from", staticmethod(_clone_from))

    # Act
    commits = git_parser.clone_and_parse_repo("https://example.com/demo.git", str(local_dir))

    # Assert
    assert captured["url"] == "https://example.com/demo.git"
    assert captured["path"].endswith("demo")
    assert commits == [{
        "hash": "a" * 40, "author": "alice", "email": "a@e.com",
        "message": "init", "date": "2023-11-09T17:15:22+00:00",
    }]


# 已有目录拉取更新
def test_clone_and_parse_repo_pulls_existing_directory(client, monkeypatch, tmp_path):
    # Arrange
    local_dir = tmp_path / "repos"
    (local_dir / "demo").mkdir(parents=True)
    pulled = {"called": False}

    def _pull():
        pulled["called"] = True

    class FakeRepo:
        def __init__(self, path):
            self.remotes = SimpleNamespace(origin=SimpleNamespace(pull=_pull))

        def iter_commits(self):
            return [_make_commit(hexsha="b" * 40)]

    monkeypatch.setattr(git_parser, "Repo", FakeRepo)

    # Act
    commits = git_parser.clone_and_parse_repo("https://example.com/demo.git", str(local_dir))

    # Assert
    assert pulled["called"] is True
    assert commits[0]["hash"] == "b" * 40


# pull 失败降级读本地
def test_clone_and_parse_repo_degrades_on_pull_failure(client, monkeypatch, tmp_path):
    # Arrange
    local_dir = tmp_path / "repos"
    (local_dir / "demo").mkdir(parents=True)

    def _pull():
        raise GitCommandError("git pull", 128)

    class FakeRepo:
        def __init__(self, path):
            self.remotes = SimpleNamespace(origin=SimpleNamespace(pull=_pull))

        def iter_commits(self):
            return [_make_commit(hexsha="c" * 40)]

    monkeypatch.setattr(git_parser, "Repo", FakeRepo)

    # Act
    commits = git_parser.clone_and_parse_repo("https://example.com/demo.git", str(local_dir))

    # Assert
    assert len(commits) == 1
    assert commits[0]["hash"] == "c" * 40


# 提交数上限为 50
def test_clone_and_parse_repo_caps_at_50_commits(client, monkeypatch, tmp_path):
    # Arrange
    monkeypatch.setattr(
        git_parser.Repo, "clone_from",
        staticmethod(lambda url, path: SimpleNamespace(
            iter_commits=lambda: (_make_commit(hexsha=f"{i:040x}") for i in range(100))
        )),
    )

    # Act
    commits = git_parser.clone_and_parse_repo("https://example.com/many.git", str(tmp_path))

    # Assert
    assert len(commits) == 50


# 本地仓库缺失返回提示
def test_get_commit_diff_missing_local_repo(client, monkeypatch):
    # Arrange
    _stub_os(monkeypatch, exists_result=False)

    # Act
    result = git_parser.get_commit_diff("https://example.com/absent.git", "a" * 40)

    # Assert
    assert result == "仓库本地不存在，请先克隆"


# 有父提交时返回 diff
def test_get_commit_diff_with_parent(client, monkeypatch):
    # Arrange
    parent = SimpleNamespace(diff=lambda commit, create_patch: [
        SimpleNamespace(diff=b"--- a/x.py\n+++ b/x.py\n+1\n")
    ])
    commit = SimpleNamespace(parents=[parent])
    _stub_os(monkeypatch, exists_result=True)
    monkeypatch.setattr(git_parser.Repo, "__init__", lambda self, path: None)
    monkeypatch.setattr(git_parser.Repo, "commit", lambda self, sha: commit)

    # Act
    result = git_parser.get_commit_diff("https://example.com/demo.git", "a" * 40)

    # Assert
    assert "+1" in result


# 初始提交返回固定提示
def test_get_commit_diff_initial_commit(client, monkeypatch):
    # Arrange
    _stub_os(monkeypatch, exists_result=True)
    monkeypatch.setattr(git_parser.Repo, "__init__", lambda self, path: None)
    monkeypatch.setattr(git_parser.Repo, "commit", lambda self, sha: SimpleNamespace(parents=[]))

    # Act
    result = git_parser.get_commit_diff("https://example.com/demo.git", "a" * 40)

    # Assert
    assert result == "初始提交，无父节点差异"


# 空 diff 与异常安全返回
def test_get_commit_diff_empty_diff_and_exception(client, monkeypatch):
    # Arrange
    _stub_os(monkeypatch, exists_result=True)
    monkeypatch.setattr(git_parser.Repo, "__init__", lambda self, path: None)
    parent = SimpleNamespace(diff=lambda commit, create_patch: [])
    monkeypatch.setattr(git_parser.Repo, "commit", lambda self, sha: SimpleNamespace(parents=[parent]))

    # Act
    assert git_parser.get_commit_diff("https://example.com/demo.git", "a" * 40) == "无差异内容"

    # Arrange：异常
    monkeypatch.setattr(git_parser.Repo, "commit", lambda self, sha: (_ for _ in ()).throw(ValueError("bad sha")))

    # Act / Assert
    assert "获取 diff 失败" in git_parser.get_commit_diff("https://example.com/demo.git", "bad")
