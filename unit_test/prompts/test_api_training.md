# 提示词：上传训练与导出 CSV 适配单元测试

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
组长任务①要求上传训练接口接收算法参数并返回算法名、唯一 run_id、真实指标；「数据集与清洗」页导出的 4 列 CSV 需经纯后端适配后可直接用于训练，不改动前端。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 参数化覆盖 model_ids 白名单校验、去重、非法模型 400、空字符串默认算法、非 CSV 扩展名 400
- 核心验收：适配生成的 CSV 必须通过真实训练引擎 validate_and_preview（14 特征 + 标签 + 切分非空）
- 覆盖训练失败原因回填、标准 CSV 走 user_csv、两个未实现入口 501、/models/ 读取 run 产物
- 用 _write_fake_artifacts 替代真实训练引擎，完全隔离磁盘与耗时训练

## 输出格式
输出 `tests/test_api_training.py`；附「生成结果」列出用例数与通过情况。

## 提示词（原始正文）
为 `backen/main.py` 的训练相关路由与 `_fit_export_csv_to_trainable` 编写 `tests/test_api_training.py`：
- 参数化覆盖 `model_ids` 白名单校验、去重、非法模型 400、空字符串走默认算法、非 CSV 扩展名 400。
- 覆盖导出的 4 列 CSV（`hash/author/date/message`）上传后训练成功并回填 `data_source=mock_fit` 与指标；训练异常时 `status=failed` 且 message 含原因。
- 核心验收：适配函数生成的 CSV 必须能通过真实训练引擎 `validate_and_preview`（14 特征 + 标签 + 切分非空 + train/validation 双类别）。
- 覆盖非法列/空数据拒绝、标准训练 CSV 原样通过（`data_source=user_csv`）、`/datasets/generate` 与 `/models/train` 返回 501、`/models/` 读取 run 产物。
- 用 `_write_fake_artifacts` 替代真实训练引擎，完全隔离磁盘与耗时训练；AAA 结构、参数化、AI 来源标注。

## 生成结果
- 16 个用例，全部通过。
