# [AI生成-人工修改] 来源：AI 生成初稿，人工重写断言逻辑、补充业务场景与调整测试数据；
# 提示词归档：prompts/test_api_repos.md

import csv
import io

import pytest
import main
import models
from conftest import database

# 仓库列表含提交数与项目绑定
def test_list_repos(client, sample_data):
    # Arrange
    repo_id = sample_data["repo"].id
    project_id = sample_data["project"].id
    # Act
    r = client.get("/repos/")
    # Assert
    assert r.status_code == 200
    assert len(r.json()) == 1
    repo = r.json()[0]
    assert repo["id"] == repo_id
    assert repo["commit_count"] == 2
    assert repo["project_id"] == project_id

# 无仓库时返回空列表
def test_list_repos_empty(client):
    # Arrange
    params = {}
    # Act
    r = client.get("/repos/", params=params)
    # Assert
    assert r.json() == []

# 提交按日期倒序返回
def test_read_repo_commits(client, sample_data):
    # Arrange
    rid = sample_data["repo"].id
    # Act
    r = client.get(f"/repos/{rid}/commits")
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["repository"] == "demo-repo"
    assert body["total"] == 2
    assert len(body["commits"]) == 2
    assert body["commits"][0]["date"] >= body["commits"][1]["date"]

# 不存在的仓库返回 404
@pytest.mark.parametrize("repo_id", [99999, 0, -5])
def test_read_repo_commits_not_found(client, repo_id):
    # Arrange
    url = f"/repos/{repo_id}/commits"
    # Act
    r = client.get(url)
    # Assert
    assert r.status_code == 404
    assert r.json()["detail"] == "仓库不存在"

def _fake_commits():
    return [
        {"hash": "c" * 40, "author": "alice", "email": "a@e.com",
         "message": "init", "date": "2023-11-08T10:00:00+00:00"},
        {"hash": "d" * 40, "author": "bob", "email": "b@e.com",
         "message": "fix", "date": "2023-11-09T10:00:00+00:00"},
    ]

# 新建与重复克隆均保存提交
@pytest.mark.parametrize("clone_twice", [False, True])
def test_clone_repo(client, monkeypatch, clone_twice):
    # Arrange
    monkeypatch.setattr(main, "clone_and_parse_repo", lambda url, local_dir=None: _fake_commits())
    url = "https://example.com/demo.git"
    if clone_twice:
        client.post("/repos/clone", json={"repo_url": url})
    # Act
    r = client.post("/repos/clone", json={"repo_url": url})
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["total_commits_saved"] == 2
    assert body["inserted"] == (0 if clone_twice else 2)
    assert body["updated"] == (2 if clone_twice else 0)
    rid = r.json()["repository_id"]
    assert client.get(f"/repos/{rid}/commits").json()["total"] == 2

# git 错误映射为可读提示
@pytest.mark.parametrize("error_msg, detail", [
    ("Could not connect to server", "无法连接远程仓库服务器"),
    ("Repository not found", "仓库地址无效或不存在"),
    ("unexpected crash", "仓库拉取或保存失败"),
])
def test_clone_repo_error_message(client, monkeypatch, error_msg, detail):
    # Arrange
    def _boom(url, local_dir=None):
        raise RuntimeError(error_msg)
    monkeypatch.setattr(main, "clone_and_parse_repo", _boom)
    payload = {"repo_url": "https://example.com/bad.git"}
    # Act
    r = client.post("/repos/clone", json=payload)
    # Assert
    assert r.status_code == 500
    assert detail in r.json()["detail"]

# 异步克隆回填任务状态
def test_clone_repo_async(client, monkeypatch):
    # Arrange
    monkeypatch.setattr(main, "clone_and_parse_repo", lambda url, local_dir=None: _fake_commits())
    project = models.Project(name="p", git_url="https://example.com/p.git")
    with database.SessionLocal() as db:
        db.add(project)
        db.commit()
        db.refresh(project)
        pid = project.id
    payload = {"repo_url": "https://example.com/async.git"}
    # Act
    r = client.post("/repos/clone-async", params={"project_id": pid}, json=payload)
    # Assert
    assert r.status_code == 200
    task_id = r.json()["task_id"]
    assert main.task_status_db[task_id]["status"] == "success"
    assert main.task_status_db[task_id]["repository_id"] > 0
    assert client.get(f"/tasks/{task_id}").json()["status"] == "success"

# 后台克隆失败记录原因
@pytest.mark.parametrize("error_msg, fragment", [
    ("Failed to connect", "无法连接远程仓库服务器"),
    ("does not exist", "仓库地址无效或不存在"),
    ("boom", "仓库拉取失败"),
])
def test_clone_repo_async_failure(client, monkeypatch, error_msg, fragment):
    # Arrange
    def _boom(url, local_dir=None):
        raise RuntimeError(error_msg)
    monkeypatch.setattr(main, "clone_and_parse_repo", _boom)
    payload = {"repo_url": "https://example.com/bad.git"}
    # Act
    client.post("/repos/clone-async", json=payload)
    task = next(iter(main.task_status_db.values()))
    # Assert
    assert task["status"] == "failed"
    assert fragment in task["message"]

# 查询不存在任务返回 404
def test_get_task_not_found(client):
    # Arrange
    task_id = "does-not-exist"
    # Act
    r = client.get(f"/tasks/{task_id}")
    # Assert
    assert r.status_code == 404
    assert r.json()["detail"] == "任务不存在"

# 返回提交的 diff 文本
def test_read_commit_diff(client, sample_data):
    # Arrange
    commit = sample_data["commits"][0]
    # Act
    r = client.get(f"/commits/{commit.id}/diff")
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["commit_id"] == commit.id and body["hash"] == commit.hash
    assert body["diff"] == "mock diff" and body["diff_available"] is True

# 不存在提交查 diff 返回 404
def test_read_commit_diff_not_found(client):
    # Arrange
    cid = 99999
    # Act
    r = client.get(f"/commits/{cid}/diff")
    # Assert
    assert r.status_code == 404

# 重复接入保留原提交、预测与审查历史
def test_clone_repo_keeps_history(client, sample_data, monkeypatch):
    # Arrange
    repo = sample_data["repo"]
    old_ids = {c.hash: c.id for c in sample_data["commits"]}
    monkeypatch.setattr(main, "clone_and_parse_repo", lambda url, local_dir=None: [
        {"hash": "a" * 40, "author": "alice", "email": "alice@example.com",
         "message": "commit 0", "date": "2023-11-09T16:00:00+00:00"},
        {"hash": "b" * 40, "author": "alice", "email": "alice@example.com",
         "message": "commit 1", "date": "2023-11-09T16:00:01+00:00"},
    ])
    # Act
    r = client.post("/repos/clone", json={"repo_url": repo.url})
    # Assert
    assert r.status_code == 200 and r.json()["repository_id"] == repo.id
    assert r.json()["updated"] == 2
    with database.SessionLocal() as db:
        commits = db.query(models.Commit).filter(models.Commit.repository_id == repo.id).all()
        assert {c.hash: c.id for c in commits} == old_ids
        assert db.get(models.Prediction, sample_data["prediction"].id) is not None
        assert db.get(models.Review, sample_data["review"].id) is not None

# 导出完整数据集含全部提交与 14 维特征列
def test_export_repo_dataset(client, sample_data):
    # Arrange
    rid = sample_data["repo"].id
    # Act
    r = client.get(f"/repos/{rid}/dataset.csv")
    # Assert
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert len(rows) == 2
    assert set(rows[0]) == {"hash", "author", "date", "message", "is_bug_inducing", *main.FEATURE_KEYS}
    assert rows[0]["hash"] == "a" * 40 and rows[1]["hash"] == "b" * 40
    assert int(rows[0]["ns"]) == 5 and float(rows[0]["la"]) == 100

# 导出不存在仓库返回 404
def test_export_repo_dataset_not_found(client):
    # Arrange
    rid = 99999
    # Act
    r = client.get(f"/repos/{rid}/dataset.csv")
    # Assert
    assert r.status_code == 404 and r.json()["detail"] == "仓库不存在"

# 本地克隆缺失时 diff 为空且标记不可用
def test_read_commit_diff_unavailable(client, sample_data, monkeypatch):
    # Arrange
    commit = sample_data["commits"][0]
    monkeypatch.setattr(main, "get_commit_diff", lambda url, sha: "")
    # Act
    r = client.get(f"/commits/{commit.id}/diff")
    # Assert
    assert r.status_code == 200
    assert r.json()["diff"] == "" and r.json()["diff_available"] is False
