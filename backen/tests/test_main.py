# [手写] 来源：项目原有手写冒烟用例，未使用 AI 辅助；保留并纳入内存库隔离

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

# 项目新建查询删除冒烟
def test_project_crud():
    # Arrange
    payload = {"name": "测试项目", "git_url": "http://test.git"}
    # Act
    res = client.post("/projects/", json=payload)
    pid = res.json()["id"]
    queried = client.get(f"/projects/{pid}")
    deleted = client.delete(f"/projects/{pid}")
    # Assert
    assert res.status_code == 200
    assert queried.status_code == 200
    assert deleted.status_code == 200

# 404 路径冒烟
def test_error_paths():
    # Arrange
    project_url = "/projects/99999"
    prediction_url = "/predictions/99999"
    # Act
    r1 = client.get(project_url)
    r2 = client.get(prediction_url)
    # Assert
    assert r1.status_code == 404
    assert r2.status_code == 404

# 审查不存在 ID 返回 404
def test_review_state_machine():
    # Arrange
    payload = {"status": "处理中"}
    # Act
    res = client.put("/reviews/99999", json=payload)
    # Assert
    assert res.status_code == 404

# 看板接口返回统计字段
def test_dashboard_summary():
    # Arrange
    url = "/dashboard/summary"
    # Act
    res = client.get(url)
    # Assert
    assert res.status_code == 200
    assert "total_commits" in res.json()

# 提交预览接口不报 500
def test_dataload():
    # Arrange
    url = "/repos/1/commits"
    # Act
    res = client.get(url)
    # Assert
    assert res.status_code in [200, 404]
