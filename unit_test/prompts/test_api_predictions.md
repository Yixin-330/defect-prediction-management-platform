# 提示词：预测接口单元测试（组长任务②核心回归）

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
预测接口是组长任务②的核心验收点：8 个冻结模型独立预测，单条缓存必须按 model_id 隔离，批量预测每条结果都要有分数且失败要写明原因；此前已修复切换模型串缓存与失败伪装成功。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 验证连续切换 rbf_svm→random_forest→decision_tree→rbf_svm 不串缓存；force_refresh 只删目标模型缓存
- 批量预测 failures[] 含 commit_id / error_code / error_message；整批 ModelError 与未知异常逐条记录
- 风险等级阈值边界（0.7/0.4 及相邻值）参数化；请求体携带真实 14 维特征与小写 SHA；超过 1000 条按 1000 分批
- 使用 FakePredictor.predict_batch_impl 控制返回，完全隔离真实模型

## 输出格式
输出 `tests/test_api_predictions.py`；附「生成结果」列出用例数、通过情况与发现的真实缺陷。

## 提示词（原始正文）
为 `backen/main.py` 的单条预测与批量预测路由编写 `tests/test_api_predictions.py`，重点覆盖此前修复的两个核心缺陷：
1. `GET /predictions/{commit_id}` 缓存键必须包含 `model_id`：验证连续切换 `rbf_svm→random_forest→decision_tree→rbf_svm` 不串缓存；相同模型重复请求走缓存不调用预测器；`force_refresh=true` 只删目标模型缓存不影响其他模型。
2. `POST /repos/{repo_id}/batch-predict` 失败不得伪装成功：单条失败写入 `failures[]`（含 `commit_id`/`error_code`/`error_message`）、整批 `ModelError` 逐条记录、整批未知异常记录 `INFERENCE_FAILED`、未知模型直接 400。
3. 风险等级阈值边界（0.7/0.4 及相邻值）参数化覆盖；预测器为 None 返回 503；`ModelError` 返回 503；推理内部异常返回 500；请求体携带真实 14 维特征与小写 SHA；超过 1000 条按 1000 分批调用（保留批量推理优化）。
- 使用 `FakePredictor.predict_batch_impl` 控制预测返回，完全隔离真实模型；AAA 结构、参数化、AI 来源标注。

## 生成结果
- 25 个用例，全部通过。
- 本模块测试发现真实后端缺陷：`get_prediction` 内主动抛出的 `HTTPException(400)` 被 `except Exception` 吞成 500；已修复为 `except HTTPException: raise`。
