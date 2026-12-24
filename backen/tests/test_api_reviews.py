# [AI生成-人工修改] 来源：AI 生成初稿，人工重写断言逻辑、补充业务场景与调整测试数据；
# 提示词归档：prompts/test_api_reviews.md

import pytest
import database
import models

# 无预测结果不能建审查
def test_create_review_without_prediction(client, sample_data):
    # Arrange
    cid = sample_data["commits"][1].id
    payload = {"commit_id": cid, "handler": "alice"}
    # Act
    r = client.post("/reviews/", json=payload)
    # Assert
    assert r.status_code == 400
    assert "尚无预测结果" in r.json()["detail"]

# 同一提交不能重复建审查
def test_create_review_duplicate(client, sample_data):
    # Arrange
    cid = sample_data["commits"][0].id
    payload = {"commit_id": cid, "handler": "alice"}
    # Act
    r = client.post("/reviews/", json=payload)
    # Assert
    assert r.status_code == 400
    assert "已存在审查记录" in r.json()["detail"]

# 提交不存在返回 404
def test_create_review_commit_not_found(client):
    # Arrange
    payload = {"commit_id": 99999, "handler": "alice"}
    # Act
    r = client.post("/reviews/", json=payload)
    # Assert
    assert r.status_code == 404

# 建审查时固化风险分数
def test_create_review_freezes_risk_score(client, sample_data):
    # Arrange
    prediction = sample_data["prediction"]
    with database.SessionLocal() as db:
        db.query(models.Review).delete()
        db.commit()
    payload = {"commit_id": prediction.commit_id, "handler": "carol", "note": "check"}
    # Act
    r = client.post("/reviews/", json=payload)
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "待审查"
    assert body["risk_score_at_creation"] == prediction.risk_score
    assert body["handler"] == "carol"
    assert body["note"] == "check"

# 校验审查状态机全部流转
@pytest.mark.parametrize("status_from, status_to, code", [
    ("待审查", "处理中", 200),
    ("待审查", "已忽略", 200),
    ("处理中", "已处理", 200),
    ("处理中", "已忽略", 200),
    ("已处理", "处理中", 400),
    ("已忽略", "处理中", 400),
    ("待审查", "已处理", 400),
    ("待审查", "未知状态", 400),
])
def test_review_state_machine(client, sample_data, status_from, status_to, code):
    # Arrange
    rid = sample_data["review"].id
    with database.SessionLocal() as db:
        db.query(models.Review).filter(models.Review.id == rid).update({"status": status_from})
        db.commit()
    payload = {"status": status_to, "conclusion": "通过"}
    # Act
    r = client.put(f"/reviews/{rid}", json=payload)
    # Assert
    assert r.status_code == code
    if code == 400:
        assert "非法状态流转" in r.json()["detail"]

# 已处理接受三种结论
@pytest.mark.parametrize("conclusion", ["通过", "打回", "需要重构"])
def test_review_done_valid_conclusion(client, sample_data, conclusion):
    # Arrange
    rid = sample_data["review"].id
    with database.SessionLocal() as db:
        db.query(models.Review).filter(models.Review.id == rid).update({"status": "处理中"})
        db.commit()
    payload = {"status": "已处理", "conclusion": conclusion}
    # Act
    r = client.put(f"/reviews/{rid}", json=payload)
    # Assert
    assert r.status_code == 200
    assert r.json()["conclusion"] == conclusion

# 已处理拒绝非法结论
@pytest.mark.parametrize("conclusion", [None, "", "随便填"])
def test_review_done_invalid_conclusion(client, sample_data, conclusion):
    # Arrange
    rid = sample_data["review"].id
    with database.SessionLocal() as db:
        db.query(models.Review).filter(models.Review.id == rid).update({"status": "处理中"})
        db.commit()
    payload = {"status": "已处理", "conclusion": conclusion}
    # Act
    r = client.put(f"/reviews/{rid}", json=payload)
    # Assert
    assert r.status_code == 400
    assert "合法的 conclusion" in r.json()["detail"]

# 更新不存在审查返回 404
def test_update_review_not_found(client):
    # Arrange
    payload = {"status": "处理中"}
    # Act
    r = client.put("/reviews/99999", json=payload)
    # Assert
    assert r.status_code == 404

# 按条件过滤审查列表
@pytest.mark.parametrize("params, count", [
    ({}, 1),
    ({"status": "待审查"}, 1),
    ({"status": "已忽略"}, 0),
    ({"commit_id": 99999}, 0),
    ({"repo_id": 99999}, 0),
])
def test_list_reviews_filters(client, sample_data, params, count):
    # Arrange
    url = "/reviews/"
    # Act
    r = client.get(url, params=params)
    # Assert
    assert r.status_code == 200
    assert len(r.json()) == count

# 按仓库与提交过滤命中
def test_list_reviews_by_repo(client, sample_data):
    # Arrange
    params = {
        "repo_id": sample_data["repo"].id,
        "commit_id": sample_data["commits"][0].id,
    }
    # Act
    r = client.get("/reviews/", params=params)
    # Assert
    assert r.status_code == 200
    assert len(r.json()) == 1

# 删除审查并拒绝重复删除
def test_delete_review(client, sample_data):
    # Arrange
    rid = sample_data["review"].id
    # Act
    first = client.delete(f"/reviews/{rid}")
    # Assert
    assert first.status_code == 200
    assert first.json() == {"message": "删除成功"}
    assert client.delete(f"/reviews/{rid}").status_code == 404