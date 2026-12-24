# 提示词：仓库与克隆接口单元测试

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
仓库与克隆接口负责拉取 Git 提交、异步克隆任务状态与提交 diff，是数据集生成与批量预测的前置数据来源。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 覆盖 /repos/、/repos/{id}/commits、/repos/clone、/repos/clone-async、/tasks/{id}、/commits/{id}/diff
- 三类 git 错误映射为可读提示；所有 git 操作通过 monkeypatch 隔离，不访问网络或真实仓库
- 参数化减少重复，断言 commit_count、project_id、任务状态与错误文案

## 输出格式
输出 `tests/test_api_repos.py`；附「生成结果」列出用例数与通过情况。

## 提示词（原始正文）
为 `backen/main.py` 的仓库相关路由编写 `tests/test_api_repos.py`：
- 覆盖 `GET /repos/`（含 commit_count 与 project_id、空列表）、`GET /repos/{id}/commits`（按日期倒序、不存在 404）、`POST /repos/clone`（新建/重复克隆刷新、三类 git 错误映射）、`POST /repos/clone-async` + `GET /tasks/{id}`（成功绑定 project_id、失败记录原因）、`GET /commits/{id}/diff`（成功/404）。
- 所有 git 操作通过 `monkeypatch.setattr(main, "clone_and_parse_repo", ...)` 与 `main.get_commit_diff` 隔离，不访问网络或真实仓库。
- AAA 结构、参数化测试、AI 来源标注注释。

## 生成结果
- 18 个用例，全部通过。
