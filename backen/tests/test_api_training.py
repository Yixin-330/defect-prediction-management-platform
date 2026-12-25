# [AI生成-人工修改] 来源：AI 生成初稿，人工重写断言逻辑、补充业务场景与调整测试数据；
# 提示词归档：prompts/test_api_training.md

import csv
import io
import json
from pathlib import Path
from datetime import datetime
import pytest
import main
import models
from main import _TRAIN_FEATURES
from ml.training.user_training import validate_and_preview

EXPORT_CSV = (
    "hash,author,date,message\n"
    + "a" * 40 + ",alice,2023-11-09T17:15:22,init commit\n"
    + "b" * 40 + ",bob,2023-11-09T16:02:25,fix bug\n"
)

def _write_fake_artifacts(csv_path, output_dir, dataset_version, feature_schema_version, models, **kwargs):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=False)
    (out / "metrics.json").write_text(
        json.dumps({"ap": 0.75, "roc_auc": 0.8, "f1": 0.7}), encoding="utf-8"
    )
    (out / "manifest.json").write_text(
        json.dumps({"default_model": models[0]}), encoding="utf-8"
    )

# 校验算法白名单与去重
@pytest.mark.parametrize("model_ids, expected", [
    ("logistic_regression", ["logistic_regression"]),
    ("random_forest,rbf_svm", ["random_forest", "rbf_svm"]),
    ("knn,knn,deep_mlp", ["knn", "deep_mlp"]),
    ("unknown_model", ["unknown_model"]),
])
def test_train_upload_checks_model_ids(client, model_ids, expected):
    # Arrange
    files = {"file": ("data.csv", io.BytesIO(EXPORT_CSV.encode()), "text/csv")}
    data = {"model_ids": model_ids}
    # Act
    r = client.post("/models/train-upload", files=files, data=data)
    # Assert
    if any(m not in main.REGISTRY for m in expected):
        assert r.status_code == 400
        assert "不支持的模型" in r.json()["detail"]
    else:
        assert r.status_code == 200
        assert r.json()["models"] == expected

# 空算法参数走默认算法
def test_train_upload_empty_model_ids_uses_default(client):
    # Arrange
    files = {"file": ("data.csv", io.BytesIO(EXPORT_CSV.encode()), "text/csv")}
    # Act
    r = client.post("/models/train-upload", files=files, data={"model_ids": ""})
    # Assert
    assert r.status_code == 200
    assert r.json()["models"] == ["logistic_regression"]

# 非 CSV 文件直接拒绝
def test_train_upload_rejects_txt(client):
    # Arrange
    files = {"file": ("data.txt", io.BytesIO(b"a,b\n1,2\n"), "text/plain")}
    # Act
    r = client.post("/models/train-upload", files=files)
    # Assert
    assert r.status_code == 400
    assert "只支持 CSV" in r.json()["detail"]

# 导出 CSV 训练后回填指标
@pytest.mark.parametrize("model_ids, count", [
    ("logistic_regression", 1),
    ("random_forest,rbf_svm", 2),
])
def test_train_upload_export_csv_backfills_metrics(client, monkeypatch, model_ids, count):
    # Arrange
    monkeypatch.setattr(main, "train_dataset", _write_fake_artifacts)
    files = {"file": ("repo_1_commits.csv", io.BytesIO(EXPORT_CSV.encode()), "text/csv")}
    data = {"model_ids": model_ids}
    # Act
    r = client.post("/models/train-upload", files=files, data=data)
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["data_source"] == "mock_fit"
    task = client.get(f"/tasks/{body['task_id']}").json()
    assert task["status"] == "success"
    assert task["data_source"] == "mock_fit"
    assert task["metrics"]["ap"] == 0.75
    assert len(task["models"]) == count
    assert "仅用于联调演示" in task["message"]

# 适配 CSV 通过真实引擎校验
def test_fit_export_csv_passes_engine_validation(client, isolated_environment, tmp_path):
    # Arrange
    src = tmp_path / "export.csv"
    src.write_text(EXPORT_CSV, encoding="utf-8")
    fit_path = str(tmp_path / "fit.csv")
    # Act
    result_path, mock_fit = main._fit_export_csv_to_trainable(str(src), "task-1", fit_path)
    with open(result_path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    preview_rows, summary = validate_and_preview(result_path)
    # Assert
    assert mock_fit is True
    assert len(rows) >= 20
    assert set(rows[0]) == {"project_id", "commit_hash", "commit_time", "is_bug_inducing", *_TRAIN_FEATURES}
    assert all(len(r["commit_hash"]) == 40 for r in rows)
    assert all("+" in r["commit_time"] for r in rows)
    assert len(preview_rows) == len(rows)
    assert "exported-repo" in summary

# 非法列或空数据抛错
@pytest.mark.parametrize("bad_csv, fragment", [
    ("a,b,c\n1,2,3\n", "CSV 列不匹配"),
    ("hash,author,date,message\n", "无数据记录"),
])
def test_fit_export_csv_rejects_bad_input(client, tmp_path, bad_csv, fragment):
    # Arrange
    src = tmp_path / "bad.csv"
    src.write_text(bad_csv, encoding="utf-8")
    fit_path = str(tmp_path / "fit.csv")
    # Act
    with pytest.raises(ValueError, match=fragment) as exc:
        main._fit_export_csv_to_trainable(str(src), "task-2", fit_path)
    # Assert
    assert fragment in str(exc.value)

# 训练失败记录错误原因
def test_train_upload_records_failure(client, monkeypatch):
    # Arrange
    def _raise(*args, **kwargs):
        raise RuntimeError("INVALID_SPLIT: empty split")
    monkeypatch.setattr(main, "train_dataset", _raise)
    files = {"file": ("repo_1_commits.csv", io.BytesIO(EXPORT_CSV.encode()), "text/csv")}
    # Act
    r = client.post("/models/train-upload", files=files)
    task = client.get(f"/tasks/{r.json()['task_id']}").json()
    # Assert
    assert task["status"] == "failed"
    assert "INVALID_SPLIT" in task["message"]

def _standard_training_csv():
    header = ["project_id", "commit_hash", "commit_time", "is_bug_inducing", *_TRAIN_FEATURES]
    lines = [",".join(header)]
    for i in range(20):
        values = {
            "ns": 2 + i % 3, "nd": 1 + i % 2, "nf": 1, "entropy": 1.0,
            "la": 10 + i, "ld": 2, "lt": 5, "fix": i % 2, "ndev": 2,
            "age": 1.0, "nuc": 1, "exp": 1, "rexp": 1.0, "sexp": 1,
        }
        row = ["demo", f"{i:040x}", f"2023-11-09T10:{i:02d}:00+00:00", str(i % 2)]
        row += [str(values[k]) for k in _TRAIN_FEATURES]
        lines.append(",".join(row))
    return "\n".join(lines) + "\n"

# 标准 CSV 原样训练
def test_train_upload_standard_csv_skips_mock_fit(client, monkeypatch):
    # Arrange
    monkeypatch.setattr(main, "train_dataset", _write_fake_artifacts)
    files = {"file": ("small_dataset.csv", io.BytesIO(_standard_training_csv().encode()), "text/csv")}
    # Act
    r = client.post("/models/train-upload", files=files)
    task = client.get(f"/tasks/{r.json()['task_id']}").json()
    # Assert
    assert r.status_code == 200
    assert r.json()["data_source"] == "user_csv"
    assert task["status"] == "success"
    assert task["data_source"] == "user_csv"

# 未实现入口返回 501
@pytest.mark.parametrize("path, fragment", [
    ("/datasets/generate", "尚未实现"),
    ("/models/train", "尚未接入真实训练引擎"),
])
def test_unimplemented_endpoints_return_501(client, path, fragment):
    # Arrange
    payload = {"repo_id": 1, "dataset_name": "demo"} if "datasets" in path else {"dataset_id": "ds_1"}
    # Act
    r = client.post(path, json=payload)
    # Assert
    assert r.status_code == 501
    assert fragment in r.json()["detail"]

# 模型目录汇总真实产物
def test_list_trained_models(client, isolated_environment):
    # Arrange
    run_dir = Path(main.UPLOAD_DIR) / "run_unit-test-1"
    run_dir.mkdir(parents=True)
    (run_dir / "run.json").write_text(json.dumps({"default_model": "knn"}), encoding="utf-8")
    (run_dir / "metrics.json").write_text(json.dumps({"ap": 0.6}), encoding="utf-8")
    # Act
    r = client.get("/models/")
    # Assert
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["models"][0]["run_id"] == "unit-test-1"
    assert body["models"][0]["default_model"] == "knn"
    assert body["models"][0]["metrics"] == {"ap": 0.6}

# 库内特征全为 0 的导出 CSV 也能通过训练引擎校验
def test_fit_export_csv_zero_features_filled(client, db_session, tmp_path):
    # Arrange
    repo = models.Repository(name="r", url="https://example.com/r.git", cloned_at=datetime.now())
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    h = "e" * 40
    db_session.add(models.Commit(
        hash=h, author="dev", email="d@e.com", message="change code",
        date=datetime(2023, 11, 9, 17, 15, 22), repository_id=repo.id,
    ))
    db_session.commit()
    src = tmp_path / "export.csv"
    src.write_text("hash,author,date,message\n" + h + ",dev,2023-11-09T17:15:22,change code\n", encoding="utf-8")
    fit_path = str(tmp_path / "fit.csv")

    # Act
    result_path, mock_fit = main._fit_export_csv_to_trainable(str(src), "task-zero", fit_path)
    rows, _ = validate_and_preview(result_path)

    # Assert
    assert mock_fit is True
    assert all(r["x"][4] + r["x"][5] > 0 for r in rows)
    assert all(r["x"][0] >= 1 and r["x"][1] >= 1 and r["x"][2] >= 1 for r in rows)


# 库内特征全为 0 的导出 CSV 也能通过训练引擎校验
def test_fit_export_csv_zero_features_filled(client, db_session, tmp_path):
    # Arrange
    repo = models.Repository(name="r", url="https://example.com/r.git", cloned_at=datetime.now())
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    h = "e" * 40
    db_session.add(models.Commit(
        hash=h, author="dev", email="d@e.com", message="change code",
        date=datetime(2023, 11, 9, 17, 15, 22), repository_id=repo.id,
    ))
    db_session.commit()
    src = tmp_path / "export.csv"
    src.write_text("hash,author,date,message\n" + h + ",dev,2023-11-09T17:15:22,change code\n", encoding="utf-8")
    fit_path = str(tmp_path / "fit.csv")

    # Act
    result_path, mock_fit = main._fit_export_csv_to_trainable(str(src), "task-zero", fit_path)
    rows, _ = validate_and_preview(result_path)

    # Assert
    assert mock_fit is True
    assert all(r["x"][4] + r["x"][5] > 0 for r in rows)
    assert all(r["x"][0] >= 1 and r["x"][1] >= 1 and r["x"][2] >= 1 for r in rows)
