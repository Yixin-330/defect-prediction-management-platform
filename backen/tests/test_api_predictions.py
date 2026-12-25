# [AI生成-人工修改] 来源：AI 生成初稿，人工重写断言逻辑、补充业务场景与调整测试数据；
# 提示词归档：prompts/test_api_predictions.md

from datetime import datetime
import pytest
import database
import main
import models
from adapter import ModelError
from conftest import VALID_FEATURES

# 风险分数阈值映射等级
@pytest.mark.parametrize("score, level", [
    (0.95, "高"), (0.7, "高"),
    (0.69, "中"), (0.4, "中"),
    (0.39, "低"), (0.0, "低"),
])
def test_prediction_level(client, sample_data, isolated_environment, score, level):
    # Arrange
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [{"status": "success", "model_id": req["model_id"], "risk_score": score}]
    }
    cid = sample_data["commits"][1].id
    # Act
    r = client.get(f"/predictions/{cid}", params={"model_id": "rbf_svm"})
    # Assert
    assert r.status_code == 200
    assert r.json()["risk_score"] == score
    assert r.json()["level"] == level
    assert r.json()["model_id"] == "rbf_svm"

# 切换模型不返回旧缓存
def test_switch_model_does_not_return_stale_cache(client, sample_data, isolated_environment):
    # Arrange
    cid = sample_data["commits"][0].id
    scores = {"rbf_svm": 0.88, "random_forest": 0.23, "decision_tree": 0.55}
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [{"status": "success", "model_id": req["model_id"],
                     "risk_score": scores[req["model_id"]]}]
    }
    # Act
    for mid in ["rbf_svm", "random_forest", "decision_tree", "rbf_svm"]:
        body = client.get(f"/predictions/{cid}", params={"model_id": mid}).json()
        # Assert
        assert body["model_id"] == mid
        assert body["risk_score"] == scores[mid]
    with database.SessionLocal() as db:
        rows = db.query(models.Prediction).filter(models.Prediction.commit_id == cid).all()
        assert set(scores).issubset({r.model_id for r in rows})

# 重复预测命中缓存
def test_repeat_prediction_uses_cache(client, sample_data, isolated_environment):
    # Arrange
    cid = sample_data["commits"][0].id
    params = {"model_id": "logistic_regression"}
    # Act
    r = client.get(f"/predictions/{cid}", params=params)
    # Assert
    assert r.status_code == 200
    assert r.json()["risk_score"] == sample_data["prediction"].risk_score
    assert isolated_environment.calls == []

# 强制刷新只清当前模型缓存
def test_force_refresh_only_deletes_target_model(client, sample_data, isolated_environment):
    # Arrange
    cid = sample_data["commits"][0].id
    with database.SessionLocal() as db:
        db.add(
            models.Prediction(
            commit_id=cid, risk_score=0.11, level="低", model_id="rbf_svm",
            predicted_at=datetime.now(),
            )
        )
        db.commit()
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [{"status": "success", "model_id": req["model_id"], "risk_score": 0.66}]
    }
    params = {"model_id": "logistic_regression", "force_refresh": "true"}
    # Act
    r = client.get(f"/predictions/{cid}", params=params)
    # Assert
    assert r.status_code == 200
    assert r.json()["risk_score"] == 0.66
    with database.SessionLocal() as db:
        rows = {p.model_id: p.risk_score for p in
                db.query(models.Prediction).filter(models.Prediction.commit_id == cid).all()}
    assert rows == {"logistic_regression": 0.66, "rbf_svm": 0.11}

# 不存在的提交返回 404
def test_prediction_commit_not_found(client):
    # Arrange
    cid = 99999
    params = {"model_id": "rbf_svm"}
    # Act
    r = client.get(f"/predictions/{cid}", params=params)
    # Assert
    assert r.status_code == 404
    assert r.json()["detail"] == "提交不存在"

# 预测器缺失返回 503
def test_prediction_without_predictor(client, sample_data, monkeypatch):
    # Arrange
    monkeypatch.setattr(main, "predictor", None)
    cid = sample_data["commits"][1].id
    # Act
    r = client.get(f"/predictions/{cid}")
    # Assert
    assert r.status_code == 503
    assert "模型不可用" in r.json()["detail"]

# 模型加载错误返回 503
def test_prediction_model_error(client, sample_data, isolated_environment):
    # Arrange
    def _raise(req):
        raise ModelError("MODEL_UNAVAILABLE", "Artifact checksum mismatch")
    isolated_environment.predict_batch_impl = _raise
    cid = sample_data["commits"][1].id
    # Act
    r = client.get(f"/predictions/{cid}")
    # Assert
    assert r.status_code == 503
    assert "模型不可用" in r.json()["detail"]

# 推理内部异常返回 500
def test_prediction_unexpected_error(client, sample_data, isolated_environment):
    # Arrange
    def _raise(req):
        raise RuntimeError("internal boom")
    isolated_environment.predict_batch_impl = _raise
    cid = sample_data["commits"][1].id
    # Act
    r = client.get(f"/predictions/{cid}")
    # Assert
    assert r.status_code == 500
    assert "推理服务内部错误" in r.json()["detail"]

# 推理失败返回 400 与原因
def test_prediction_failed_result_returns_400(client, sample_data, isolated_environment):
    # Arrange
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [{"status": "failed", "error": {"code": "INVALID_FEATURES", "message": "ns must be positive"}}]
    }
    cid = sample_data["commits"][1].id
    # Act
    r = client.get(f"/predictions/{cid}")
    # Assert
    assert r.status_code == 400
    assert "推理失败" in r.json()["detail"]

# 传给预测器的特征与库内一致
def test_prediction_sends_real_features(client, sample_data, isolated_environment):
    # Arrange
    commit = sample_data["commits"][1]
    params = {"model_id": "knn"}
    # Act
    client.get(f"/predictions/{commit.id}", params=params)
    req = isolated_environment.calls[0]
    # Assert
    assert req["feature_schema_version"] == "jit14-v5-preliminary"
    assert req["model_id"] == "knn"
    assert req["records"][0]["commit_sha"] == commit.hash.lower()
    assert req["records"][0]["features"] == {k: getattr(commit, k) for k in VALID_FEATURES}

# 批量预测拒绝未知模型
@pytest.mark.parametrize("bad_model", ["not_a_model", "", "LOGISTIC_REGRESSION"])
def test_batch_predict_rejects_unknown_model(client, sample_data, bad_model):
    # Arrange
    rid = sample_data["repo"].id
    params = {"model_id": bad_model}
    # Act
    r = client.post(f"/repos/{rid}/batch-predict", params=params)
    # Assert
    assert r.status_code == 400
    assert "未知模型" in r.json()["detail"]

# 批量预测缺少预测器返回 503
def test_batch_predict_without_predictor(client, sample_data, monkeypatch):
    # Arrange
    monkeypatch.setattr(main, "predictor", None)
    rid = sample_data["repo"].id
    # Act
    r = client.post(f"/repos/{rid}/batch-predict")
    # Assert
    assert r.status_code == 503

# 批量预测仓库不存在返回 404
def test_batch_predict_repo_not_found(client):
    # Arrange
    rid = 99999
    # Act
    r = client.post(f"/repos/{rid}/batch-predict")
    # Assert
    assert r.status_code == 404
    assert "找不到 repo_id" in r.json()["detail"]

# 批量全成功按分数降序返回
def test_batch_predict_all_success(client, sample_data, isolated_environment):
    # Arrange
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [
            {"status": "success", "risk_score": 0.3 + 0.1 * i}
            for i in range(len(req["records"]))
        ]
    }
    rid = sample_data["repo"].id
    params = {"model_id": "rbf_svm"}
    # Act
    r = client.post(f"/repos/{rid}/batch-predict", params=params)
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["successful"] == 2
    assert body["failed"] == 0
    assert body["model_id"] == "rbf_svm"
    assert "failures" not in body
    scores = [item["risk_score"] for item in body["data"]]
    assert scores == sorted(scores, reverse=True)

# 单条失败写入 failures 明细
def test_batch_predict_one_failed_record(client, sample_data, isolated_environment):
    # Arrange
    bad_id = sample_data["commits"][0].id
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [
            {"status": "failed", "error": {"code": "INVALID_FEATURES", "message": "ns must be positive"}},
            {"status": "success", "risk_score": 0.5},
        ]
    }
    rid = sample_data["repo"].id
    params = {"model_id": "logistic_regression"}
    # Act
    r = client.post(f"/repos/{rid}/batch-predict", params=params)
    body = r.json()
    # Assert
    assert body["total"] == 2
    assert body["successful"] == 1
    assert body["failed"] == 1
    assert "被模型拒绝" in body["message"]
    assert body["failures"] == [{
        "commit_id": bad_id,
        "error_code": "INVALID_FEATURES",
        "error_message": "ns must be positive",
    }]

# 整批模型错误逐条记原因
def test_batch_predict_model_error_every_commit(client, sample_data, isolated_environment):
    # Arrange
    def _raise(req):
        raise ModelError("FEATURE_SCHEMA_MISMATCH", "Unsupported feature contract")
    isolated_environment.predict_batch_impl = _raise
    rid = sample_data["repo"].id
    # Act
    body = client.post(f"/repos/{rid}/batch-predict").json()
    # Assert
    assert body["successful"] == 0
    assert body["failed"] == 2
    assert len(body["failures"]) == 2
    assert all(f["error_code"] == "FEATURE_SCHEMA_MISMATCH" for f in body["failures"])

# 整批未知异常记为推理失败
def test_batch_predict_unknown_error_every_commit(client, sample_data, isolated_environment):
    # Arrange
    def _raise(req):
        raise RuntimeError("gpu down")
    isolated_environment.predict_batch_impl = _raise
    rid = sample_data["repo"].id
    # Act
    body = client.post(f"/repos/{rid}/batch-predict").json()
    # Assert
    assert body["failed"] == 2
    assert all(f["error_code"] == "INFERENCE_FAILED" for f in body["failures"])

# 超过 1000 条按批调用
def test_batch_predict_chunks_by_1000(client, db_session, isolated_environment):
    # Arrange
    repo = models.Repository(name="big", url="https://example.com/big.git", cloned_at=datetime.now())
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    for i in range(1002):
        db_session.add(
            models.Commit(
            hash=f"{i:040x}", author="a", email="a@e.com", message="m",
            date=datetime(2023, 1, 1), repository_id=repo.id, **VALID_FEATURES,
            )
        )
    db_session.commit()
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [{"status": "success", "risk_score": 0.2} for _ in req["records"]]
    }
    # Act
    r = client.post(f"/repos/{repo.id}/batch-predict")
    # Assert
    assert r.status_code == 200
    assert r.json()["successful"] == 1002
    assert [len(call["records"]) for call in isolated_environment.calls] == [1000, 2]
# 批量重跑不影响其他模型的历史预测
def test_batch_predict_keeps_other_model_history(client, sample_data, isolated_environment, db_session):
    # Arrange
    rid = sample_data["repo"].id
    existing = sample_data["prediction"]
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [{"status": "success", "risk_score": 0.4} for _ in req["records"]]
    }
    # Act
    r = client.post(f"/repos/{rid}/batch-predict", params={"model_id": "rbf_svm"})
    # Assert
    assert r.status_code == 200
    db_session.expire_all()
    assert db_session.get(models.Prediction, existing.id) is not None
    kept = db_session.query(models.Prediction).filter(
        models.Prediction.commit_id == existing.commit_id
    ).all()
    assert {p.model_id for p in kept} == {"logistic_regression", "rbf_svm"}

# 同一模型重跑只替换该模型的旧分值
def test_batch_predict_replaces_same_model(client, sample_data, isolated_environment, db_session):
    # Arrange
    rid = sample_data["repo"].id
    commit_id = sample_data["commits"][0].id
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [{"status": "success", "risk_score": 0.9} for _ in req["records"]]
    }
    # Act
    r = client.post(f"/repos/{rid}/batch-predict", params={"model_id": "logistic_regression"})
    # Assert
    assert r.status_code == 200
    db_session.expire_all()
    rows = db_session.query(models.Prediction).filter(
        models.Prediction.commit_id == commit_id,
        models.Prediction.model_id == "logistic_regression",
    ).all()
    assert len(rows) == 1
    assert abs(rows[0].risk_score - 0.9) < 1e-9 and rows[0].level == "高"
    assert rows[0].risk_score != 0.82

# 单条失败保留该提交原有的历史预测
def test_batch_predict_failure_keeps_old_prediction(client, sample_data, isolated_environment, db_session):
    # Arrange
    rid = sample_data["repo"].id
    failed_commit_id = sample_data["commits"][0].id
    old_prediction = sample_data["prediction"]
    isolated_environment.predict_batch_impl = lambda req: {
        "results": [
            {"status": "failed", "error": {"code": "INVALID_FEATURES", "message": "ns must be positive"}},
            {"status": "success", "risk_score": 0.5},
        ]
    }
    # Act
    r = client.post(f"/repos/{rid}/batch-predict", params={"model_id": "logistic_regression"})
    # Assert
    assert r.status_code == 200
    assert r.json()["failed"] == 1
    db_session.expire_all()
    kept = db_session.query(models.Prediction).filter(
        models.Prediction.commit_id == failed_commit_id,
        models.Prediction.model_id == "logistic_regression",
    ).all()
    assert len(kept) == 1 and kept[0].id == old_prediction.id
