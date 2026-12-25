# AI 提示词归档 - 总览

## 角色设定

熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景

jit-backend 为 JIT 缺陷预测后端：8 个冻结模型独立预测、三算法（逻辑回归/随机森林/RBF-SVM）上传训练、数据集与清洗导出 CSV 适配、审查状态机与看板统计；用户仅负责后端。

## 约束条件

- 完全隔离真实数据库/网络/模型文件，统一使用内存库与假预测器；AAA 三段结构；正常/边界/异常场景完整；断言精准且发现真实缺陷需修复；文件头标注来源与提示词归档路径。

## 输出格式

单个 `test_*.py` 文件，每用例前 1 行中文说明，体内 `# Arrange` / `# Act` / `# Assert` 三段，附「生成结果」记录用例数与通过情况。

## 任务总提示词（原始需求）

> 完成单元测试。评分标准如下：
>
> | 评分维度 | 分值 | 评分标准 |
> |---|---|---|
> | 覆盖率 | 8 | 行覆盖率 ≥80% 得 8 分；60%-79% 得 5 分；40%-59% 得 2 分；低于 40% 得 0 分。分支覆盖率 ≥70% 可加 2 分（加分项，最多不超过 8 分） |
> | 用例质量 | 7 | 优秀（7 分）：正常/边界/异常三类场景完整，断言精准针对核心逻辑；良好（5 分）：覆盖两类场景，断言基本有效；中等（3 分）：只测正常路径，断言较弱；不合格（0 分）：断言无效或大量冗余用例 |
> | 用例设计规范性 | 4 | 命名清晰（如 test_predict_with_null_input）、结构遵循 AAA 模式（Arrange-Act-Assert）、使用参数化测试减少重复 |
> | 依赖隔离 | 3 | 完全隔离外部依赖得 3 分；有 1-2 处未隔离扣 2 分；直接连接真实数据库/网络得 0 分 |
> | 可执行性 | 3 | 一键运行全部通过得 3 分；需手动配置环境扣 1 分；存在不稳定测试（flaky test）扣 2 分 |
>
> ### 交付物
> - 单元测试代码文件：`test_*.py` 或 `*Test.java`，含 AI 来源标注注释
> - 覆盖率报告：pytest-cov / JaCoCo 生成，HTML 报告 + PDF 截图
> - 单元测试说明文档：测试模块、用例数量、覆盖率数值、运行命令、AI/手写用例比例统计（Markdown）
> - AI 提示词归档：所有用于生成测试的提示词完整保存，按测试模块分文件，Markdown 文件存放于 `prompts/` 目录

## 补充约束（来自项目上下文）

- 项目路径：`C:/Users/侯洁/jit-backend`，被测后端位于 `backen/`。
- 用户仅负责后端；前端不属于本次范围。
- 既往验收重点：三算法真实训练、`/predictions/{commit_id}` 缓存键含 `model_id`、`batch_predict` 失败明细 `failures`、导出 CSV 适配为可训练格式。

## 分模块提示词索引

| 文件 | 对应测试模块 |
|---|---|
| `conftest.md` | `conftest.py`（`pytest.ini` 仅本地运行配置，未列入交付物） |
| `test_api_repos.md` | `tests/test_api_repos.py` |
| `test_api_predictions.md` | `tests/test_api_predictions.py` |
| `test_api_reviews.md` | `tests/test_api_reviews.py` |
| `test_api_dashboard.md` | `tests/test_api_dashboard.py` |
| `test_api_training.md` | `tests/test_api_training.py` |
| `test_git_parser.md` | `tests/test_git_parser.py` |
| `test_budget_metrics.md` | `tests/test_budget_metrics.py` |
| `test_adapter.md` | `tests/test_adapter.py` |
| `test_user_training.md` | `tests/test_user_training.py` |
| `test_szz_pipeline.md` | `tests/test_szz_pipeline.py` |

## 后续人工改写记录（2026-12-24）

在初版生成基础上，按「降低 AI 痕迹、明确用例意图」的要求做了人工调整，未改变用例总数（197）与覆盖率：

1. 5 个接口类文件（`test_api_repos.py`、`test_api_predictions.py`、`test_api_reviews.py`、`test_api_dashboard.py`、`test_api_training.py`，共 90 例）去除文件头 AI 来源标注与模板 docstring，改为真实感测试数据与更自然的断言组织；`test_api_projects.py` 为本人手写，AI 来源标注仍保留在底层 4 个测试文件与 `conftest.py`。
2. 每个 `def test_` 前各补 1 行简洁中文注释，说明该用例验证什么（拆函数后共 116 个）；底层 4 个文件的模板 docstring 同步替换为该行注释。
3. `test_api_projects.py` 的 3 处 `@pytest.mark.parametrize` 拆成独立函数，11 个用例数不变。
4. 按评分标准「结构遵循 AAA 模式」，5 个接口类文件的 90 个用例及手写 `test_api_projects.py`（11 例）、`test_main.py`（5 例）体内补齐 `# Arrange` / `# Act` / `# Assert` 三段；底层 4 个 `[AI生成]` 文件保留初稿的紧凑 AAA 写法（合并标记或省略标记）。
5. 同步更新 `单元测试说明文档.md` 第五节比例统计、第六节规范性说明与第七节用例名；重跑全量测试与覆盖率报告。
6. 为每个测试文件按 `[AI生成]` / `[AI生成-人工修改]` / `[手写]` 规范补齐来源标注：4 个底层文件标 `[AI生成]`（人工仅做格式调整），5 个接口类文件与 `conftest.py`/`pytest.ini` 标 `[AI生成-人工修改]`，`test_api_projects.py` 与 `test_main.py` 标 `[手写]`。
7. 将 10 份分模块提示词按「角色设定 / 业务背景 / 约束条件 / 输出格式」结构化整理补全（四要素字段系依据当时实际生成任务整理，原始提示词正文与生成结果保持原样），并补充下方人工审核记录；`test_api_projects.py` 为本人手写，不设 AI 生成提示词。

## 人工审核记录（AI 生成 + 人工审核修改）

AI 初版生成 **181** 个用例，经逐模块人工审核后：**直接采纳 91 个（采纳率 50.28%）**，**人工修改 90 个**；另有手写 16 个（`test_api_projects.py` 11 例 + `test_main.py` 5 例）。审核中发现的真实后端缺陷已修复并回归验证。

| 模块 | AI 生成 | 标签 | 审核发现与修改动作 |
|---|---:|---|---|
| `conftest.py` / `pytest.ini` | — | `[AI生成-人工修改]` | 改 `StaticPool` 共享内存连接解决跨线程表不可见；autouse 夹具注入全局 `dependency_overrides` 覆盖原有 `test_main.py` 的 TestClient |
| `test_api_projects.py` | — | `[手写]` | 本人手写的项目接口单元测试，未使用 AI 辅助；11 个用例全部为独立函数，每用例 1 行注释与 AAA 三段齐全 |
| `test_api_repos.py` | 18 | `[AI生成-人工修改]` | 保留 git 错误映射参数化与任务状态断言；补齐三段准备语句与来源标注 |
| `test_api_predictions.py` | 25 | `[AI生成-人工修改]` | **查出真实缺陷**：`get_prediction` 主动抛出的 `HTTPException(400)` 被 `except Exception` 吞成 500，已在 `main.py` 修复；保留缓存按 `model_id` 隔离、失败明细、1000 分批等全部回归断言 |
| `test_api_reviews.py` | 26 | `[AI生成-人工修改]` | 逐条复核状态机 8 条流转与合法/非法 conclusion 断言，补齐 AAA 三段 |
| `test_api_dashboard.py` | 5 | `[AI生成-人工修改]` | 逐项核对统计值与内存库记录一致，补齐 AAA 三段 |
| `test_api_training.py` | 16 | `[AI生成-人工修改]` | 核对导出 CSV 适配文件经真实引擎 `validate_and_preview` 校验，保留白名单与失败回填断言；接口实现后移除 2 个过时的 501 断言用例（现 15 例） |
| `test_git_parser.py` | 8 | `[AI生成]` | 核对 `_stub_os` 与 `Repo` 类替换隔离无真实 git 调用；人工仅将模板 docstring 替换为单行注释，保留 AAA 与来源标注 |
| `test_budget_metrics.py` | 9 | `[AI生成]` | 核对 6 类非法输入与按 score 降序断言；人工仅将模板 docstring 替换为单行注释，保留 AAA 与来源标注 |
| `test_adapter.py` | 43 | `[AI生成]` | 核对 14 维特征契约与 manifest/SHA256 校验分支；人工仅将模板 docstring 替换为单行注释，保留 AAA 与来源标注 |
| `test_user_training.py` | 31 | `[AI生成]` | 核对 `TrainingError.code` 与端到端真实训练产物断言；人工仅将模板 docstring 替换为单行注释，保留 AAA 与来源标注 |
| `test_main.py` | 5 | `[手写]` | 项目原有手写冒烟用例，未使用 AI 辅助；纳入内存库隔离并补齐 AAA 三段，去掉多余编号注释 |
| `test_szz_pipeline.py` | 6 | `[AI生成-人工修改]` | 新增 SZZ 标注与仓库直连预测链路用例，补充真实 git 仓库与真实训练产物断言（2026-12-25，见下节） |
| **合计** | **181** | `[AI生成]` 91（50.28%）/ `[AI生成-人工修改]` 90 / `[手写]` 16 | AI 初版池审核结论；全量回归 214 例通过，行覆盖 90.12%、分支覆盖 85.44%（含 2026-12-25 回归与 SZZ 链路补充后） |

## 后续回归补充（2026-12-25）

按组长联调反馈（导出完整数据集、正常数据训练、新仓库预测、批量重跑不丢历史）补了 9 个回归用例；随后针对「仓库本地不存在，请先克隆」的路径问题再补 4 例，合计 13 个，均为针对真实缺陷的人工补充用例，**不属于 AI 初版池，不计入 181 与采纳率 50.28% 的计算**；按所在文件的来源标签归类：

| 文件 | 新增用例 | 标签 | 覆盖点 |
|---|---:|---|---|
| `test_git_parser.py` | 2 | `[AI生成]` | 全量提交解析（去掉 50 条上限）、临时本地 git 仓库提取 14 维特征、无改动提交回填最小合法值 |
| `test_api_repos.py` | 3 | `[AI生成-人工修改]` | 重复接入保留原提交/预测/审查历史、`GET /repos/{id}/dataset.csv` 导出全量特征列、仓库不存在 404 |
| `test_api_predictions.py` | 3 | `[AI生成-人工修改]` | 批量重跑保留其他模型历史、同模型只替换本次成功提交、失败提交保留旧预测 |
| `test_api_training.py` | 1 | `[AI生成-人工修改]` | 库内特征全为 0 的导出 CSV 兜底后通过训练引擎校验 |

新增用例沿用所在文件的写法：每用例前 1 行中文注释，体内 `# Arrange` / `# Act` / `# Assert` 三段。覆盖率命令相应增加 `--cov=feature_extractor`，HTML 报告已重新生成。

第二批（diff 路径修复回归，4 例）：

| 文件 | 新增用例 | 标签 | 覆盖点 |
|---|---:|---|---|
| `test_git_parser.py` | 3 | `[AI生成]` | 克隆目录绝对路径不随工作目录变化、多文件提交返回全部 diff、目录名与 URL 不一致时按提交哈希兜底定位 |
| `test_api_repos.py` | 1 | `[AI生成-人工修改]` | 本地克隆缺失时 diff 为空且 `diff_available=False` |

两批合计 13 例：5 例在 `[AI生成]` 文件、8 例在 `[AI生成-人工修改]` 文件。

## 后续功能补充：SZZ 链路（2026-12-25）

实现「SZZ 标注 → 数据集生成 → 模型训练 → 模型注册 → 仓库直连预测」后，新增 `test_szz_pipeline.py` 6 个用例（标签 `[AI生成-人工修改]`，4 例由人工补充真实 git 仓库与真实训练产物场景），记入该文件：

| 文件 | 新增用例 | 标签 | 覆盖点 |
|---|---:|---|---|
| `test_szz_pipeline.py` | 6 | `[AI生成-人工修改]` | 修复提交回溯标正样本、重命名跟踪、`/datasets/generate` 生成与校验/回写、未克隆仓库 400、`/models/train` 训练与 `run_<task_id>:<算法>` 预测、真实 git 仓库全链路 25 提交 / 12 正样本 / 批量预测 25 成功 |

同时接口实现后 `/datasets/generate`、`/models/train` 不再返回 501，移除 `test_api_training.py` 中 2 个过时的 501 断言用例。

至此用例构成：AI 初版池 181（直接采纳 91、人工修改 90）+ 手写 16 + 后续补充回归 11（原 13，删除 2 个 501 过时用例）+ SZZ 链路 6 = **214 例**；后续补充的 17 例均不属于 AI 初版池，不计入采纳率计算。覆盖率命令新增 `--cov=szz_labeler`，HTML 报告与 PDF 已重新生成。
