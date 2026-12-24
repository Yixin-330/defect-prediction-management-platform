# [AI生成] AI 来源标注：本测试文件由 WorkBuddy（腾讯混元）依据「单元测试任务与评分标准」自动生成，人工仅做格式调整
# 生成日期：2026-12-24
# 提示词归档：prompts/test_user_training.md
# 覆盖模块：ml/training/user_training.py - 训练 CSV 校验/切分/标签校验
"""真实训练引擎输入契约单元测试：覆盖校验与切分全部核心分支，不触发真实模型训练。"""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

import user_training
from conftest import FEATURES, VALID_FEATURES


HEADER = ["project_id", "commit_hash", "commit_time", "is_bug_inducing", *FEATURES]


def _write_csv(tmp_path, rows, header=None):
    path = tmp_path / "data.csv"
    fields = header or HEADER
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def _row(index=0, label=None, **overrides):
    """构造一条合法记录；index 控制时间与 hash，保证唯一且严格递增。"""
    base = {
        "project_id": "demo",
        "commit_hash": f"{index + 1:040x}",
        "commit_time": f"2023-11-09T10:{index:02d}:00+00:00",
        "is_bug_inducing": str(index % 2 if label is None else label),
        **{k: str(v) for k, v in VALID_FEATURES.items()},
    }
    base.update(overrides)
    return base


def _balanced_rows(n=20):
    return [_row(i) for i in range(n)]


# 合法 CSV 解析并按时间排序
def test_read_dataset_parses_valid_rows_sorted_by_time(tmp_path):
    # Arrange
    rows = [_row(2), _row(0), _row(1)]
    path = _write_csv(tmp_path, rows)

    # Act
    parsed = user_training.read_dataset(path)

    # Assert
    assert len(parsed) == 3
    assert [r["commit_hash"] for r in parsed] == [f"{i:040x}" for i in (1, 2, 3)]
    assert parsed[0]["x"] == [float(VALID_FEATURES[k]) for k in FEATURES]
    assert parsed[0]["y"] == 0
    assert parsed[0]["time"].tzinfo == timezone.utc


# 缺列或重复表头拒绝
def test_read_dataset_rejects_missing_or_duplicate_columns(tmp_path):
    # Arrange
    bad_header = HEADER[:-1]
    path1 = _write_csv(tmp_path, [_row(0)], header=bad_header)
    path2 = tmp_path / "dup.csv"
    path2.write_text(",".join(HEADER + ["ns"]) + "\n", encoding="utf-8")

    # Act / Assert
    for path in (path1, path2):
        with pytest.raises(user_training.TrainingError) as exc:
            user_training.read_dataset(path)
        assert exc.value.code == "INVALID_COLUMNS"


# 身份时间特征非法值拒绝
@pytest.mark.parametrize(
    "overrides, expected_message",
    [
        ({"project_id": ""}, "Require project_id"),
        ({"commit_hash": "abc"}, "Require project_id"),
        ({"commit_hash": "A" * 40}, "Require project_id"),
        ({"commit_time": "2023-11-09T10:00:00"}, "timezone"),
        ({"ns": "0"}, "Invalid file counts"),
        ({"fix": "2"}, "Invalid file counts"),
        ({"ns": "1.5"}, "Count features must be integers"),
        ({"entropy": "-1"}, "nonnegative"),
        ({"la": "0", "ld": "0"}, "Positive la+ld"),
    ],
    ids=[
        "empty_project", "short_hash", "uppercase_hash", "naive_time",
        "zero_ns", "bad_fix", "float_count", "negative_entropy", "zero_effort",
    ],
)
def test_read_dataset_rejects_invalid_data(tmp_path, overrides, expected_message):
    # Arrange
    path = _write_csv(tmp_path, [_row(0, **overrides)])

    # Act / Assert
    with pytest.raises(user_training.TrainingError) as exc:
        user_training.read_dataset(path)
    assert exc.value.code == "INVALID_DATASET"
    assert expected_message in str(exc.value)


# 重复提交身份拒绝
def test_read_dataset_rejects_duplicate_identity(tmp_path):
    # Arrange
    path = _write_csv(tmp_path, [_row(0), _row(0)])

    # Act / Assert
    with pytest.raises(user_training.TrainingError) as exc:
        user_training.read_dataset(path)
    assert "Duplicate" in str(exc.value)


# 缺少 0/1 标签拒绝
def test_read_dataset_rejects_missing_label(tmp_path):
    # Arrange
    path = _write_csv(tmp_path, [_row(0, label="unknown")])

    # Act / Assert
    with pytest.raises(user_training.TrainingError) as exc:
        user_training.read_dataset(path)
    assert exc.value.code == "LABELS_REQUIRED"


# 空数据集拒绝
def test_read_dataset_rejects_empty_dataset(tmp_path):
    # Arrange
    path = _write_csv(tmp_path, [])

    # Act / Assert
    with pytest.raises(user_training.TrainingError) as exc:
        user_training.read_dataset(path)
    assert exc.value.code == "EMPTY_DATASET"


# 按默认比例切三份
def test_split_dataset_assigns_three_nonempty_splits(tmp_path):
    # Arrange
    rows = user_training.read_dataset(_write_csv(tmp_path, _balanced_rows()))

    # Act
    split = user_training.split_dataset(rows)

    # Assert
    counts = {name: sum(r["split"] == name for r in split) for name in ("train", "validation", "test")}
    assert counts == {"train": 14, "validation": 3, "test": 3}


# 按显式时间边界切分
def test_split_dataset_with_explicit_boundaries(tmp_path):
    # Arrange
    rows = user_training.read_dataset(_write_csv(tmp_path, _balanced_rows()))

    # Act
    split = user_training.split_dataset(
        rows, boundaries=("2023-11-09T10:12:00+00:00", "2023-11-09T10:16:00+00:00")
    )

    # Assert
    assert {r["split"] for r in split} == {"train", "validation", "test"}


# 非法切分配置拒绝
@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode": "invalid"},
        {"ratios": (0.5, 0.5)},
        {"ratios": (0.7, 0.2, 0.2)},
        {"boundaries": ("2023-11-09T10:00:00", "2023-11-09T11:00:00+00:00")},
        {"boundaries": ("2023-11-09T12:00:00+00:00", "2023-11-09T11:00:00+00:00")},
    ],
    ids=["bad_mode", "bad_ratio_len", "bad_ratio_sum", "naive_boundary", "reversed_boundary"],
)
def test_split_dataset_rejects_invalid_config(tmp_path, kwargs):
    # Arrange
    rows = user_training.read_dataset(_write_csv(tmp_path, _balanced_rows()))

    # Act / Assert
    with pytest.raises(user_training.TrainingError) as exc:
        user_training.split_dataset(rows, **kwargs)
    assert exc.value.code == "INVALID_SPLIT"


# 样本过少产生空切分拒绝
def test_split_dataset_rejects_empty_split(tmp_path):
    # Arrange
    rows = user_training.read_dataset(_write_csv(tmp_path, [_row(i) for i in range(3)]))

    # Act / Assert
    with pytest.raises(user_training.TrainingError) as exc:
        user_training.split_dataset(rows)
    assert "empty split" in str(exc.value)


# train/val 须含双类别
def test_validate_and_preview_requires_both_classes(tmp_path):
    # Arrange
    all_positive = [_row(i, label="1") for i in range(20)]
    path = _write_csv(tmp_path, all_positive)

    # Act / Assert
    with pytest.raises(user_training.TrainingError) as exc:
        user_training.validate_and_preview(path)
    assert exc.value.code == "SINGLE_CLASS"


# 返回逐项目切分摘要
def test_validate_and_preview_returns_summary(tmp_path):
    # Arrange
    path = _write_csv(tmp_path, _balanced_rows())

    # Act
    rows, summary = user_training.validate_and_preview(path)

    # Assert
    assert len(rows) == 20
    assert "demo" in summary
    assert summary["demo"]["train"]["rows"] == 14
    assert summary["demo"]["validation"]["rows"] == 3


# 训练入口参数校验
@pytest.mark.parametrize(
    "kwargs, expected_code",
    [
        ({"dataset_version": ""}, "VERSION_REQUIRED"),
        ({"feature_schema_version": ""}, "VERSION_REQUIRED"),
        ({"models": ()}, "INVALID_CONFIG"),
        ({"models": ("unknown_algo",)}, "INVALID_CONFIG"),
        ({"transform": "bad"}, "INVALID_CONFIG"),
        ({"parameters": {"random_forest": {}}}, "INVALID_CONFIG"),
    ],
    ids=["empty_dataset_version", "empty_schema_version", "no_models",
         "unknown_model", "bad_transform", "extra_parameters"],
)
def test_train_dataset_rejects_invalid_config(tmp_path, kwargs, expected_code):
    # Arrange
    path = _write_csv(tmp_path, _balanced_rows())
    params = {
        "dataset_version": "v1", "feature_schema_version": "jit14-v5-preliminary",
        "models": ("logistic_regression",),
    }
    params.update(kwargs)

    # Act / Assert
    with pytest.raises(user_training.TrainingError) as exc:
        user_training.train_dataset(path, tmp_path / "out", **params)
    assert exc.value.code == expected_code


# 端到端训练产出产物
def test_train_dataset_end_to_end_produces_artifacts(tmp_path):
    # Arrange
    path = _write_csv(tmp_path, _balanced_rows())
    out = tmp_path / "run_out"

    # Act
    user_training.train_dataset(
        path, out, dataset_version="unit-test-v1",
        feature_schema_version="jit14-v5-preliminary",
        models=("logistic_regression",),
    )

    # Assert
    assert (out / "status.json").exists()
    assert (out / "manifest.json").exists()
    assert (out / "metrics.json").exists()
    assert (out / "splits.csv").exists()
    assert (out / "feature_schema.json").exists()
    assert (out / "models" / "logistic_regression").exists()
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["default_model"] == "logistic_regression"
    metrics = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    assert "logistic_regression" in metrics
    assert 0 <= metrics["logistic_regression"]["roc_auc"] <= 1
