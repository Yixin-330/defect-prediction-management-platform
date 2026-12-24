# 提示词：冻结模型包适配器单元测试

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
jit-model-handoff-v1/adapter.py 是 8 个冻结模型的加载与推理契约层，校验 manifest / feature_schema / SHA256 校验和，并输出 14 维特征向量与风险分数。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 用 tmp_path 构造最小合法模型包，monkeypatch adapter.joblib.load 返回 FakeModel，完全隔离真实 joblib 文件
- load 覆盖路径逃逸、校验和不匹配、元数据不匹配、缓存复用；vector 覆盖 14 维契约全部分支；predict_batch 覆盖请求与结果契约
- 注意 request 是 pytest 保留参数名，参数化时使用 payload

## 输出格式
输出 `tests/test_adapter.py`；附「生成结果」列出用例数、通过情况与模块覆盖率。

## 提示词（原始正文）
为 `backen/jit-model-handoff-v1/adapter.py` 编写 `tests/test_adapter.py`：
- 用 `tmp_path` 构造最小合法模型包（manifest.json + feature_schema.json + 校验和匹配的假 artifact），monkeypatch `adapter.joblib.load` 返回 `FakeModel`，完全隔离真实 joblib 文件。
- `load`：覆盖未注册模型、artifact 路径逃逸、SHA256 不匹配、模型元数据不匹配（特征数/类别顺序）、joblib 异常包装、缓存复用只加载一次。
- `vector`：覆盖非 dict 记录、身份字段缺失/非字符串、SHA-1 格式非法、features 缺失/多余/None、非数值与 bool、NaN/负数、非整数计数、fix 非 0/1、ns/nd/nf 为 0；正常场景验证按 `feature_order` 返回 14 维向量。
- `predict_batch`：覆盖非 dict 请求、schema 版本不匹配、records 数量 0/1001、model_id 非字符串、成功结果契约、重复记录、模型返回越界分数、推理异常。
- 注意 `request` 是 pytest 保留参数名，参数化时使用 `payload`；AAA 结构、参数化、AI 来源标注。

## 生成结果
- 43 个用例，全部通过，覆盖率 92%。
