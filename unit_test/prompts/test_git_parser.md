# 提示词：git_parser 模块单元测试

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
git_parser 负责从 Git 仓库解析提交与 diff，新目录 clone_from、已存在目录 pull 更新，pull 失败时降级使用本地版本，提交超过 50 条截断。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 覆盖 clone_and_parse_repo 与 get_commit_diff 全部分支
- 用 SimpleNamespace 构造假 Commit/Repo，用 _stub_os 隔离 os.path.exists；Repo.remotes 是 property，需替换整个 git_parser.Repo 类
- 完全无网络/git 调用

## 输出格式
输出 `tests/test_git_parser.py`；附「生成结果」列出用例数、通过情况与模块覆盖率。

## 提示词（原始正文）
为 `backen/git_parser.py` 编写 `tests/test_git_parser.py`：
- 覆盖 `clone_and_parse_repo`：新目录 clone_from、已存在目录 pull 更新、pull 失败降级使用本地版本、超过 50 条截断。
- 覆盖 `get_commit_diff`：本地仓库不存在、有父提交返回 diff 文本、初始提交无父节点、空 diff、git 异常。
- 用 `SimpleNamespace` 构造假 Commit/Repo，用 `_stub_os` 隔离 `os.path.exists` 避免污染全局 os 模块；`Repo.remotes` 是 property，需替换整个 `git_parser.Repo` 类而非 setattr。
- AAA 结构、AI 来源标注、完全无网络/git 调用。

## 生成结果
- 8 个用例，全部通过，模块覆盖率 100%。
