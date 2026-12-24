# [AI生成] AI 来源标注：本测试文件由 WorkBuddy（腾讯混元）依据「单元测试任务与评分标准」自动生成，人工仅做格式调整
# 生成日期：2026-12-24
# 提示词归档：prompts/test_adapter.md
# 覆盖模块：jit-model-handoff-v1/adapter.py - Predictor 契约校验与批量推理
"""冻结模型包适配器单元测试：真实模型文件与 joblib 全部由临时 bundle 隔离。"""
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

import adapter
from conftest import FEATURES, VALID_FEATURES


class FakeModel:
    """替代 joblib 加载的假模型，输出可控分数。"""

    def __init__(self, score=0.6, n_features_in_=14, classes_=(0, 1)):
        self.score = score
        self.n_features_in_ = n_features_in_
        self.classes_ = classes_

    def predict_proba(self, x):
        return np.array([[1 - self.score, self.score]])


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """构造最小合法模型包：manifest + feature_schema + 校验和匹配的假产物。"""
    root = tmp_path / "bundle"
    (root / "models" / "logistic_regression").mkdir(parents=True)
    artifact = root / "models" / "logistic_regression" / "model.joblib"
    artifact.write_bytes(b"fake-model-bytes")

    real_root = Path("jit-model-handoff-v1")
    manifest = json.loads((real_root / "manifest.json").read_text(encoding="utf-8"))
    schema = json.loads((real_root / "feature_schema.json").read_text(encoding="utf-8"))
    entry = manifest["models"]["logistic_regression"]
    entry["artifact"] = "models/logistic_regression/model.joblib"
    entry["sha256"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (root / "feature_schema.json").write_text(json.dumps(schema), encoding="utf-8")

    fake_model = FakeModel()
    monkeypatch.setattr(adapter.joblib, "load", lambda path: fake_model)
    return {"root": root, "manifest": manifest, "schema": schema,
            "artifact": artifact, "model": fake_model}


def _request(records=None, model_id="logistic_regression", version="jit14-v5-preliminary"):
    if records is None:
        records = [{
            "project_id": "demo", "commit_sha": "a" * 40,
            "features": dict(VALID_FEATURES),
        }]
    return {"feature_schema_version": version, "model_id": model_id, "records": records}


# ---------- load ----------

# 未注册模型拒绝加载
def test_load_unknown_model_raises_model_not_found(bundle):
    # Arrange
    predictor = adapter.Predictor(bundle["root"])

    # Act / Assert
    with pytest.raises(adapter.ModelError) as exc:
        predictor.load("not_registered")
    assert exc.value.code == "MODEL_NOT_FOUND"


# 拒绝逃逸模型包的路径
def test_load_artifact_escaping_bundle_raises(bundle):
    # Arrange
    bundle["manifest"]["models"]["logistic_regression"]["artifact"] = "../outside.joblib"
    (bundle["root"] / "manifest.json").write_text(json.dumps(bundle["manifest"]), encoding="utf-8")
    predictor = adapter.Predictor(bundle["root"])

    # Act / Assert
    with pytest.raises(adapter.ModelError) as exc:
        predictor.load("logistic_regression")
    assert exc.value.code == "MODEL_UNAVAILABLE"


# SHA256 不匹配拒绝加载
def test_load_checksum_mismatch_raises(bundle):
    # Arrange
    bundle["manifest"]["models"]["logistic_regression"]["sha256"] = "0" * 64
    (bundle["root"] / "manifest.json").write_text(json.dumps(bundle["manifest"]), encoding="utf-8")
    predictor = adapter.Predictor(bundle["root"])

    # Act / Assert
    with pytest.raises(adapter.ModelError) as exc:
        predictor.load("logistic_regression")
    assert "checksum" in exc.value.message


# 模型元数据不符拒绝加载
@pytest.mark.parametrize(
    "attr, value",
    [("n_features_in_", 13), ("classes_", [1, 0])],
    ids=["feature_count_mismatch", "classes_mismatch"],
)
def test_load_model_metadata_mismatch_raises(bundle, monkeypatch, attr, value):
    # Arrange
    setattr(bundle["model"], attr, value)
    predictor = adapter.Predictor(bundle["root"])

    # Act / Assert
    with pytest.raises(adapter.ModelError) as exc:
        predictor.load("logistic_regression")
    assert exc.value.code == "MODEL_UNAVAILABLE"


# joblib 异常统一包装
def test_load_joblib_exception_wrapped_as_model_unavailable(bundle, monkeypatch):
    # Arrange
    def _raise(path):
        raise OSError("corrupted")
    monkeypatch.setattr(adapter.joblib, "load", _raise)
    predictor = adapter.Predictor(bundle["root"])

    # Act / Assert
    with pytest.raises(adapter.ModelError) as exc:
        predictor.load("logistic_regression")
    assert "could not be loaded" in exc.value.message


# 同一模型只加载一次
def test_load_caches_model_instance(bundle, monkeypatch):
    # Arrange
    calls = {"n": 0}
    real_load = adapter.joblib.load

    def _counted(path):
        calls["n"] += 1
        return real_load(path)

    monkeypatch.setattr(adapter.joblib, "load", _counted)
    predictor = adapter.Predictor(bundle["root"])

    # Act
    first = predictor.load("logistic_regression")
    second = predictor.load("logistic_regression")

    # Assert
    assert first is second
    assert calls["n"] == 1


# ---------- vector ----------

# 非对象记录被拒绝
@pytest.mark.parametrize("record", [None, [], "str"], ids=["none", "list", "string"])
def test_vector_rejects_non_dict(bundle, record):
    predictor = adapter.Predictor(bundle["root"])
    with pytest.raises(adapter.ModelError) as exc:
        predictor.vector(record)
    assert exc.value.code == "INVALID_RECORD"


# 身份字段必须非空字符串
@pytest.mark.parametrize("field", ["project_id", "commit_sha"], ids=["project_id", "commit_sha"])
@pytest.mark.parametrize("value", [None, "", "   ", 123], ids=["none", "empty", "blank", "number"])
def test_vector_rejects_missing_identity_fields(bundle, field, value):
    predictor = adapter.Predictor(bundle["root"])
    record = {"project_id": "demo", "commit_sha": "a" * 40, "features": dict(VALID_FEATURES)}
    record[field] = value
    with pytest.raises(adapter.ModelError) as exc:
        predictor.vector(record)
    assert exc.value.code == "INVALID_RECORD"


# commit_sha 须为 40 位小写十六进制
@pytest.mark.parametrize("sha", ["a" * 39, "A" * 40, "g" * 40, "a" * 41],
                         ids=["too_short", "uppercase", "invalid_hex", "too_long"])
def test_vector_rejects_invalid_sha1(bundle, sha):
    predictor = adapter.Predictor(bundle["root"])
    record = {"project_id": "demo", "commit_sha": sha, "features": dict(VALID_FEATURES)}
    with pytest.raises(adapter.ModelError) as exc:
        predictor.vector(record)
    assert "lowercase SHA-1" in exc.value.message


# 14 维特征契约校验
@pytest.mark.parametrize(
    "mutation, expected_code, expected_message",
    [
        ({"features": None}, "INVALID_FEATURES", "Exactly the 14"),
        ({"features": {k: v for k, v in VALID_FEATURES.items() if k != "ns"}}, "INVALID_FEATURES", "Exactly the 14"),
        ({"features": {**VALID_FEATURES, "extra": 1}}, "INVALID_FEATURES", "Exactly the 14"),
        ({"features": {**VALID_FEATURES, "ns": "5"}}, "INVALID_FEATURES", "ns must be numeric"),
        ({"features": {**VALID_FEATURES, "ns": True}}, "INVALID_FEATURES", "ns must be numeric"),
        ({"features": {**VALID_FEATURES, "entropy": float("nan")}}, "INVALID_FEATURES", "finite and nonnegative"),
        ({"features": {**VALID_FEATURES, "entropy": -1.0}}, "INVALID_FEATURES", "finite and nonnegative"),
        ({"features": {**VALID_FEATURES, "ns": 1.5}}, "INVALID_FEATURES", "ns must be an integer"),
        ({"features": {**VALID_FEATURES, "fix": 2}}, "INVALID_FEATURES", "fix must be 0 or 1"),
        ({"features": {**VALID_FEATURES, "ns": 0}}, "INVALID_FEATURES", "ns must be positive"),
    ],
    ids=[
        "null_features", "missing_feature", "extra_feature", "string_value", "bool_value",
        "nan_value", "negative_value", "non_integer_count", "bad_fix_flag", "zero_ns",
    ],
)
def test_vector_rejects_invalid_features(bundle, mutation, expected_code, expected_message):
    predictor = adapter.Predictor(bundle["root"])
    record = {"project_id": "demo", "commit_sha": "a" * 40, "features": dict(VALID_FEATURES)}
    record.update(mutation)
    with pytest.raises(adapter.ModelError) as exc:
        predictor.vector(record)
    assert exc.value.code == expected_code
    assert expected_message in exc.value.message


# 按 schema 顺序返回向量
def test_vector_returns_ordered_feature_values(bundle):
    predictor = adapter.Predictor(bundle["root"])
    record = {"project_id": "demo", "commit_sha": "a" * 40, "features": dict(VALID_FEATURES)}
    assert predictor.vector(record) == [float(VALID_FEATURES[k]) for k in FEATURES]


# ---------- predict_batch ----------

# 请求体必须是对象
@pytest.mark.parametrize("payload", [None, "bad"], ids=["none", "string"])
def test_predict_batch_rejects_non_dict(bundle, payload):
    predictor = adapter.Predictor(bundle["root"])
    with pytest.raises(adapter.ModelError) as exc:
        predictor.predict_batch(payload)
    assert exc.value.code == "INVALID_REQUEST"


# 特征契约版本必须一致
def test_predict_batch_rejects_schema_mismatch(bundle):
    predictor = adapter.Predictor(bundle["root"])
    with pytest.raises(adapter.ModelError) as exc:
        predictor.predict_batch(_request(version="wrong-v1"))
    assert exc.value.code == "FEATURE_SCHEMA_MISMATCH"


# records 数量限 1~1000
@pytest.mark.parametrize("records", [[], [{"a": 1}] * 1001], ids=["empty", "over_1000"])
def test_predict_batch_rejects_invalid_record_count(bundle, records):
    predictor = adapter.Predictor(bundle["root"])
    with pytest.raises(adapter.ModelError) as exc:
        predictor.predict_batch(_request(records=records))
    assert exc.value.code == "INVALID_REQUEST"


# model_id 必须是字符串
def test_predict_batch_rejects_non_string_model_id(bundle):
    predictor = adapter.Predictor(bundle["root"])
    with pytest.raises(adapter.ModelError) as exc:
        predictor.predict_batch(_request(model_id=123))
    assert exc.value.code == "INVALID_REQUEST"


# 成功结果字段完整
def test_predict_batch_success_returns_full_result_contract(bundle):
    predictor = adapter.Predictor(bundle["root"])
    result = predictor.predict_batch(_request())
    assert result["total"] == 1
    assert result["successful"] == 1
    assert result["failed"] == 0
    item = result["results"][0]
    assert item["status"] == "success"
    assert item["model_id"] == "logistic_regression"
    assert item["risk_score"] == 0.6
    assert item["predicted_label"] == int(
        0.6 >= bundle["manifest"]["models"]["logistic_regression"]["threshold"]
    )
    assert item["explanation"]["available"] is False


# 同批重复记录标记失败
def test_predict_batch_detects_duplicate_record(bundle):
    predictor = adapter.Predictor(bundle["root"])
    record = {"project_id": "demo", "commit_sha": "a" * 40, "features": dict(VALID_FEATURES)}
    result = predictor.predict_batch(_request(records=[record, dict(record)]))
    assert result["successful"] == 1
    assert result["failed"] == 1
    assert result["results"][1]["error"]["code"] == "DUPLICATE_RECORD"


# 越界分数标记推理失败
def test_predict_batch_invalid_score_marks_inference_failed(bundle, monkeypatch):
    monkeypatch.setattr(bundle["model"], "predict_proba", lambda x: np.array([[0.5, 1.5]]))
    predictor = adapter.Predictor(bundle["root"])
    result = predictor.predict_batch(_request())
    assert result["failed"] == 1
    assert result["results"][0]["error"]["code"] == "INFERENCE_FAILED"


# 推理异常标记单条失败
def test_predict_batch_unexpected_exception_marks_inference_failed(bundle, monkeypatch):
    def _raise(x):
        raise RuntimeError("boom")
    monkeypatch.setattr(bundle["model"], "predict_proba", _raise)
    predictor = adapter.Predictor(bundle["root"])
    result = predictor.predict_batch(_request())
    assert result["failed"] == 1
    assert result["results"][0]["error"]["message"] == "Prediction failed"
