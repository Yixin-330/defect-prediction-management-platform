# 提示词：预算评估模块单元测试

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
budget_metrics.evaluate 是纯函数，按审查预算策略（strict_prefix / skip_over_budget）计算 recall、spent、skipped 等指标，用于评估人工审查工作量。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 覆盖两种策略的预算计算与统计字段、skip_over_budget 跳过超预算项后继续审查后续小项
- 参数化覆盖 6 类非法输入均抛 ValueError；验证按 score 降序排序

## 输出格式
输出 `tests/test_budget_metrics.py`；附「生成结果」列出用例数、通过情况与模块覆盖率。

## 提示词（原始正文）
为 `backen/budget_metrics.py` 的 `evaluate` 编写 `tests/test_budget_metrics.py`：
- 覆盖两种策略 `strict_prefix` 与 `skip_over_budget` 的预算计算、reviewed/found/spent/recall/skipped 统计。
- 覆盖 `skip_over_budget` 跳过超预算项后继续审查后续小项。
- 参数化覆盖 6 类非法输入（空、零/负/NaN 工作量、无正例、非二值标签）均抛 ValueError。
- 验证按 score 降序排序而非输入顺序。
- 纯函数测试，AAA 结构、参数化、AI 来源标注。

## 生成结果
- 9 个用例，全部通过，覆盖率 87%。
