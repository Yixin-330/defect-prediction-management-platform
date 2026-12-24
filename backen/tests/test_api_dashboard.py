# [AI生成-人工修改] 来源：AI 生成初稿，人工重写断言逻辑、补充业务场景与调整测试数据；
# 提示词归档：prompts/test_api_dashboard.md

from datetime import datetime
import database
import models

# 看板统计与内存库记录一致
def test_dashboard_summary(client, sample_data):
    # Arrange
    url = "/dashboard/summary"
    # Act
    r = client.get(url)
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["total_commits"] == 2
    assert body["total_repos"] == 1
    assert body["total_projects"] == 1
    assert body["predicted_commits"] == 1
    assert body["high_risk_commits"] == 1
    assert body["medium_risk_commits"] == 0
    assert body["low_risk_commits"] == 0
    assert len(body["recent_commits"]) == 2
    assert len(body["risk_trend"]) == 1
    assert body["risk_trend"][0]["risk_count"] == 1

# 空库看板返回全 0
def test_dashboard_summary_empty(client):
    # Arrange
    url = "/dashboard/summary"
    # Act
    r = client.get(url)
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["total_commits"] == 0
    assert body["predicted_commits"] == 0
    assert body["risk_trend"] == []
    assert body["recent_commits"] == []

# 风险趋势按预测日期聚合
def test_dashboard_trend_by_day(client, sample_data):
    # Arrange
    with database.SessionLocal() as db:
        db.add(
            models.Prediction(
            commit_id=sample_data["commits"][1].id, risk_score=0.2, level="低",
            model_id="knn", predicted_at=datetime(2023, 11, 10, 9, 0, 0),
            )
        )
        db.commit()
    # Act
    trend = client.get("/dashboard/summary").json()["risk_trend"]
    # Assert
    assert [t["date"] for t in trend] == ["2023-11-09", "2023-11-10"]
    assert trend[1]["low_count"] == 1

# 项目风险排名降序且按项目隔离
def test_risk_ranking(client, sample_data):
    # Arrange
    with database.SessionLocal() as db:
        db.add(
            models.Prediction(
            commit_id=sample_data["commits"][1].id, risk_score=0.33, level="低",
            model_id="knn", predicted_at=datetime.now(),
            )
        )
        db.commit()
    pid = sample_data["project"].id
    # Act
    r = client.get(f"/projects/{pid}/risk-ranking")
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert [i["risk_score"] for i in body["items"]] == [0.82, 0.33]
    assert body["items"][0]["commit_hash"] == sample_data["commits"][0].hash
    assert client.get("/projects/99999/risk-ranking").json()["total"] == 0

# 项目预测列表按项目过滤
def test_project_predictions(client, sample_data):
    # Arrange
    pid = sample_data["project"].id
    # Act
    r = client.get(f"/projects/{pid}/predictions")
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["predictions"][0]["model_id"] == "logistic_regression"
    assert client.get("/projects/99999/predictions").json()["total"] == 0