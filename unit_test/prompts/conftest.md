# 提示词：搭建完全隔离的测试基础设施（conftest.py / pytest.ini）

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
jit-backend 是 JIT 缺陷预测后端，测试需覆盖 FastAPI 路由、冻结模型包适配器与真实训练引擎；原有 test_main.py 自建 TestClient，容易绕过隔离直连真实数据库。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 在导入 main 之前替换 database.engine 为内存 SQLite + StaticPool，避免主线程与 TestClient 工作线程表不可见
- 全局 dependency_overrides 覆盖 get_db，使所有 TestClient（含原有 test_main.py）都走内存库
- 提供 FakePredictor、临时 UPLOAD_DIR、task_status_db 清空与 sample_data 完整关联数据
- pytest.ini 限定 testpaths 避开源码目录历史同名测试文件收集冲突

## 输出格式
输出 `conftest.py` 与 `pytest.ini` 两个文件；附「生成结果」说明关键隔离决策。

## 提示词（原始正文）
为 `C:/Users/侯洁/jit-backend/backen` 创建 pytest 全局隔离夹具 `conftest.py`，满足评分标准中「依赖隔离 3 分：完全隔离外部依赖，不得直接连接真实数据库/网络」要求：

1. 在导入 `main` 之前把 `database.engine` 替换为内存 SQLite，使用 `StaticPool` 让主线程与 TestClient 工作线程共享同一连接，避免 `no such table` 报错；替换 `database.SessionLocal` 并在内存库建表。
2. 提供 autouse 夹具：每个测试前清空所有表（按外键逆序）、把 `main.UPLOAD_DIR` 指向 `tmp_path`、清空 `main.task_status_db`、用 `dependency_overrides` 全局覆盖 `get_db`（使原有 `test_main.py` 自建的 TestClient 也走内存库）。
3. 提供 `FakePredictor`：内存预测器，具备 `manifest`/`schema`/`calls`/`predict_batch_impl`，默认返回成功结果，允许测试覆写以模拟单条失败、整批 `ModelError`、未知异常。
4. 隔离 `clone_and_parse_repo`、`get_commit_diff`、`train_dataset` 等外部/耗时依赖。
5. 提供 `client`、`db_session`、`sample_data` 夹具，`sample_data` 预置项目→仓库→2 条带真实 14 维特征的提交→预测→审查的完整关联数据。
6. 创建 `pytest.ini` 设置 `testpaths = tests test_main.py`，避开源码目录中历史同名 `test_adapter.py`/`test_user_training.py` 的收集冲突。

## 生成结果
- 文件：`conftest.py`、`pytest.ini`
- 关键决策：`StaticPool` 共享内存连接；全局 `dependency_overrides` 放在 autouse 夹具中。
