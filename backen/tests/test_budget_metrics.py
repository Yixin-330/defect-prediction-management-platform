# [AI生成] AI 来源标注：本测试文件由 WorkBuddy（腾讯混元）依据「单元测试任务与评分标准」自动生成，人工仅做格式调整
# 生成日期：2026-12-24
# 提示词归档：prompts/test_budget_metrics.md
# 覆盖模块：budget_metrics.py - evaluate（两种审查预算策略）
"""预算评估模块单元测试：纯函数，覆盖正常、边界、异常三类场景。"""
from decimal import Decimal

import pytest

from budget_metrics import evaluate


def _rows(scores, efforts, labels):
    return [
        {"score": str(s), "effort": str(e), "label": str(y)}
        for s, e, y in zip(scores, efforts, labels)
    ]


# 计算预算并统计两种策略
def test_evaluate_computes_budget_and_two_policies():
    # Arrange
    rows = _rows([0.95 - 0.1 * i for i in range(10)], [1] * 10, [1, 1] + [0] * 8)

    # Act
    result = evaluate(rows)

    # Assert
    assert result["budget"] == 2.0
    assert result["positives"] == 2
    assert result["rows"] == 10
    assert result["results"]["strict_prefix"] == {
        "reviewed": 2, "found": 2, "spent": 2.0, "recall": 1.0, "skipped": 0,
    }
    assert result["results"]["skip_over_budget"]["reviewed"] == 2
    assert result["results"]["skip_over_budget"]["skipped"] == 8


# 跳过超预算项后继续审查
def test_evaluate_skip_over_budget_continues_after_oversized_commit():
    # Arrange
    rows = _rows([0.9, 0.8, 0.7], [1, 9, 1], [1, 0, 1])

    # Act
    result = evaluate(rows)

    # Assert
    assert result["budget"] == pytest.approx(2.2)
    assert result["results"]["strict_prefix"]["reviewed"] == 1
    assert result["results"]["strict_prefix"]["found"] == 1
    assert result["results"]["skip_over_budget"]["skipped"] == 1
    assert result["results"]["skip_over_budget"]["reviewed"] == 2
    assert result["results"]["skip_over_budget"]["found"] == 2
    assert result["results"]["skip_over_budget"]["recall"] == 1.0


# 非法工作量或标签抛错
@pytest.mark.parametrize(
    "rows, reason",
    [
        ([], "empty"),
        (_rows([0.9], [0], [1]), "zero_effort"),
        (_rows([0.9], [-1], [1]), "negative_effort"),
        (_rows([0.9], ["NaN"], [1]), "nan_effort"),
        (_rows([0.9], [1], [0]), "no_positive"),
        (_rows([0.9], [1], [2]), "non_binary_label"),
    ],
    ids=["empty", "zero_effort", "negative_effort", "nan_effort", "no_positive", "non_binary_label"],
)
def test_evaluate_rejects_invalid_inputs(rows, reason):
    # Act / Assert
    with pytest.raises(ValueError, match="Expected positive finite effort"):
        evaluate(rows)


# 按分数降序而非输入顺序
def test_evaluate_sorts_by_score_not_input_order():
    # Arrange：两条正例分数最高但排在输入末尾
    scores = [0.1] * 8 + [0.95, 0.85]
    labels = [0] * 8 + [1, 1]
    shuffled = _rows(scores, [1] * 10, labels)

    # Act
    result = evaluate(shuffled)

    # Assert：排序后前两条均为正例，预算 2 正好覆盖
    assert result["results"]["strict_prefix"]["reviewed"] == 2
    assert result["results"]["strict_prefix"]["found"] == 2
    assert Decimal(str(result["budget"])) == Decimal("2")
