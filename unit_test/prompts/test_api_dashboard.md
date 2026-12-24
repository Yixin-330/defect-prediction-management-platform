# 提示词：看板与项目统计接口单元测试

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
看板汇总提交、预测、风险分布与按日趋势，项目风险排名和预测列表按项目隔离，是前端首页数据来源。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 断言统计值严格来自内存库真实记录，无硬编码
- 覆盖空库边界、按预测日期聚合趋势、风险排名降序与项目隔离、预测列表过滤

## 输出格式
输出 `tests/test_api_dashboard.py`；附「生成结果」列出用例数与通过情况。

## 提示词（原始正文）
为 `backen/main.py` 的 `/dashboard/summary`、`/projects/{id}/risk-ranking`、`/projects/{id}/predictions` 编写 `tests/test_api_dashboard.py`：
- 断言统计值严格来自内存库真实记录（total_commits/total_repos/total_projects/predicted_commits/高风险数等），无硬编码。
- 覆盖空库边界、按预测日期聚合趋势、风险排名按分数降序且严格按项目过滤、项目预测列表过滤。
- AAA 结构、AI 来源标注。

## 生成结果
- 5 个用例，全部通过。
