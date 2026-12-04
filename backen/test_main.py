from fastapi.testclient import TestClient
from main import app
import pytest

client = TestClient(app)

def test_project_crud():
    # 1. 新建
    res = client.post("/projects/", json={"name": "测试项目", "git_url": "http://test.git"})
    assert res.status_code == 200
    pid = res.json()["id"]
    # 2. 查询
    assert client.get(f"/projects/{pid}").status_code == 200
    # 3. 删除
    assert client.delete(f"/projects/{pid}").status_code == 200

def test_error_paths():
    # 测 404 异常
    assert client.get("/projects/99999").status_code == 404
    assert client.get("/predictions/99999").status_code == 404

def test_review_state_machine():
    # 测非法状态流转
    res = client.put("/reviews/99999", json={"status": "处理中"})
    assert res.status_code == 404
    # (如果数据库有数据，可以传真实的 id 测 400 拦截)

def test_dashboard_summary():
    res = client.get("/dashboard/summary")
    assert res.status_code == 200
    assert "total_commits" in res.json()

def test_dataload():
    # 测试看板接口的稳定性
    res = client.get("/repos/1/commits")
    # 不管返回 200 还是 404，不能报 500 崩溃
    assert res.status_code in [200, 404]