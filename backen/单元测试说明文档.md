# jit-backend 后端单元测试说明文档

> 更新日期：2026-12-25
> 交付目录：`unit_test/`

## 〇、交付目录结构

```
unit_test/
├── tests/              # 测试代码（12 个测试文件 + conftest.py，文件头含来源标注注释）
├── coverage_report/    # 覆盖率报告（HTML 逐行明细 + PDF 截图）
├── prompts/            # AI 提示词归档（总览 + 11 份分模块提示词）
└── README.md           # 测试说明（含 AI / 手写用例比例统计，即本文档）
```

---

## 一、测试模块与用例数量

共 **12 个测试文件 + conftest.py、214 个用例**（135 个 `def test_` 函数），全部通过（0 失败、0 跳过、0 flaky）。

| 测试模块                            |     用例数 | 主要覆盖内容                                        |
| ------------------------------- | ------: | --------------------------------------------- |
| `conftest.py`                   |       — | 全局隔离夹具（内存 SQLite、假预测器、临时上传目录）                   |
| `tests/test_main.py`            |       5 | 项目 CRUD、404 路径、看板与提交预览冒烟                      |
| `tests/test_api_projects.py`    |      11 | 项目 CRUD、必填字段校验、边界 ID（全部拆为独立函数，无参数化）           |
| `tests/test_api_repos.py`       |      22 | 仓库列表、同步/异步克隆、错误映射、提交预览、diff、任务状态              |
| `tests/test_api_predictions.py` |      28 | 单条预测缓存按 `model_id` 隔离、强制刷新、等级阈值、批量预测失败明细与分批优化 |
| `tests/test_api_reviews.py`     |      26 | 审查状态机全部流转、结论校验、创建前置校验、多维过滤、删除                 |
| `tests/test_api_dashboard.py`   |       5 | 看板统计、按日趋势、项目风险排名与预测列表                         |
| `tests/test_api_training.py`    |      15 | 上传训练白名单、导出 CSV 适配为可训练格式、任务回填、模型目录              |
| `tests/test_git_parser.py`      |      13 | clone/pull 降级、全量提交解析、在线特征提取、绝对路径与兜底定位、多文件 diff、diff 各分支                 |
| `tests/test_budget_metrics.py`  |       9 | 两种预算策略、非法输入、分数排序                              |
| `tests/test_adapter.py`         |      43 | 模型加载校验、14 维特征契约、批量推理全部契约分支                    |
| `tests/test_user_training.py`   |      31 | 训练 CSV 校验、切分、标签校验、端到端单模型训练                    |
| `tests/test_szz_pipeline.py`    |       6 | SZZ 启发式标注、`/datasets/generate`、`/models/train`、用户训练模型预测、真实 git 仓库全链路 |
| **合计**                          | **214** |                                               |

## 二、覆盖率数值

由 `pytest-cov` 生成（含分支统计 `--cov-branch`）：

| 被测模块                              |                 行覆盖 |                分支覆盖 |
| --------------------------------- | ------------------: | ------------------: |
| `database.py`                     |         8/8（100.0%） |                 0/0 |
| `feature_extractor.py`            |       79/82（96.3%） |        27/30（90.0%） |
| `git_parser.py`                   |       63/72（87.5%） |        19/28（67.9%） |
| `models.py`                       |       65/65（100.0%） |                 0/0 |
| `jit-model-handoff-v1/adapter.py` |       99/111（89.2%） |        47/48（97.9%） |
| `main.py`                         |      676/740（91.4%） |      204/238（85.7%） |
| `ml/training/budget_metrics.py`   |        29/34（85.3%） |        11/12（91.7%） |
| `ml/training/user_training.py`    |      177/212（83.5%） |        71/86（82.6%） |
| `szz_labeler.py`                  |        63/73（86.3%） |        26/32（81.3%） |
| **总计**                            | **1259/1397（90.12%）** | **405/474（85.44%）** |

- **行覆盖率 90.12% ≥ 80%**
- **分支覆盖率 85.44% ≥ 70%**

> 终端 TOTAL 行的 `Cover 89%` 是语句+分支合并口径（1664/1871）；上表以 HTML/JSON 报告的 Statements / Branches 两列为准。

覆盖率报告交付物：

- HTML：`coverage_report/html/index.html`
- PDF：`coverage_report/覆盖率报告.pdf`（pytest 执行结果与覆盖率终端统计，2 页）

## 三、运行命令

> 说明：本目录 `tests/` 是 `backen/tests/` 的交付归档副本，两者内容一致。测试运行仍以 `backen/` 为工作目录（`main.py`、模型包、训练引擎按该目录相对路径加载），不要在本目录直接执行 pytest。

在 `backen/` 目录下执行（命令带 `tests` 指定测试目录）：

```bash
# 一键运行全部测试
../venv/Scripts/python.exe -m pytest tests

# 生成 HTML + 终端覆盖率报告（含分支统计）
../venv/Scripts/python.exe -m pytest tests \
  --cov=main --cov=git_parser --cov=budget_metrics --cov=models \
  --cov=database --cov=adapter --cov=user_training --cov=feature_extractor \
  --cov=szz_labeler \
  --cov-branch --cov-report=html:../unit_test/coverage_report/html --cov-report=term
```

> 为什么要带 `tests`：`backen/` 下还有两个历史同名文件（`ml/handoff_v1/test_adapter.py`、`ml/training/test_user_training.py`），不带路径直接跑 `pytest` 会因模块重名收集中断（3 errors）；指定 `tests` 只收集本套件。

> 依赖：`pytest`、`pytest-cov`、`fastapi`、`sqlalchemy`、`scikit-learn`、`joblib`、`GitPython`（均已在项目 `venv` 中就绪）。

## 四、依赖隔离说明

评分项「依赖隔离」按**完全隔离**设计：

- **数据库**：`conftest.py` 在导入 `main` 之前把 `database.engine` 替换为内存 SQLite（`StaticPool` 共享连接），并通过 `dependency_overrides` 全局覆盖 `get_db`，任何 `TestClient(app)` 都走内存库，**不连接 `sql_app.db`**。
- **网络 / Git**：`clone_and_parse_repo`、`get_commit_diff` 全部由 `monkeypatch` 替换为假实现；特征提取与 SZZ 用例只在 `tmp_path` 下临时构造本地 git 仓库（`git init` 本地提交），不访问网络、不读项目已有克隆目录；数据集生成用例通过 `monkeypatch` 替换 `repo_local_path` 指向临时目录。
- **模型文件 / joblib**：`main.predictor` 替换为 `FakePredictor`；适配器单元测试使用临时构造的模型包与 `FakeModel`；用户模型预测用例使用沙箱中的假训练产物。
- **训练引擎 / 文件系统**：`main.train_dataset` 默认替换为假产物写入函数；`UPLOAD_DIR` 指向 `tmp_path`；端到端训练用例只写临时目录（其中 SZZ 全链路用例显式使用真实训练引擎，但数据集与产物均落在 `tmp_path`）。
- 每个测试结束自动清空内存表与任务字典，无状态残留、无执行顺序依赖。

## 五、AI / 手写用例比例统计

标签按以下规范填写，与每个测试文件头部的标注一致：

| 标签            |     用例数 |       占比 | 对应文件                                                                                                                                 |
| ------------- | ------: | -------: | ------------------------------------------------------------------------------------------------------------------------------------ |
| `[AI生成-人工修改]` |     102 |   47.66% | 5 个 `test_api_*.py`（`repos`/`predictions`/`reviews`/`dashboard`/`training`）与 `test_szz_pipeline.py`：AI 生成初稿后人工重写断言逻辑、补充业务场景与测试数据，保留 AAA 三段结构 |
| `[AI生成]`      |      96 |   44.86% | `test_adapter.py`、`test_user_training.py`、`test_git_parser.py`、`test_budget_metrics.py`：人工仅做格式调整（模板 docstring 换单行注释），参数化矩阵与 AAA 分段不变 |
| `[手写]`        |      16 |    7.48% | `test_api_projects.py`（11 例，本人手写项目接口用例）与 `test_main.py`（5 例，项目原有手写冒烟用例），均未使用 AI 辅助                                                   |
| **合计**        | **214** | **100%** |                                                                                                                                      |

**AI 用例采纳率口径**：AI 初版生成 181 个用例，人工逐条审核后**直接采纳 91 个（标签 `[AI生成]`）**，采纳率 **91 / 181 = 50.28%**（落在 40%–70% 合理区间）；其余 90 个由人工修改断言逻辑与测试数据（标签 `[AI生成-人工修改]`），手写 16 个（标签 `[手写]`）不计入 AI 生成池。后续补充的 17 个用例（组长反馈回归用例 11 个 + SZZ 链路 6 个；另有 2 个过时的 501 断言用例已随接口实现删除）属于初版之后的新增功能与回归，**不属于 AI 初版池，不计入采纳率计算**。逐模块审核与修改记录见 `prompts/README.md` 末尾「人工审核记录」及「后续功能补充」。

所有用于生成测试的提示词按模块完整保存于 `prompts/` 目录（共 12 个 Markdown 文件，含总提示词 `prompts/README.md` 与 11 份分模块提示词，覆盖全部 AI 参与模块；手写的 `test_api_projects.py` 与 `test_main.py` 不设生成提示词）；提示词按「角色设定 / 业务背景 / 约束条件 / 输出格式」结构化整理，人工改写与审核记录见 `prompts/README.md` 末尾。

## 六、用例设计规范性

- **命名**：`test_<动作>_<预期>` 格式，如 `test_switch_model_does_not_return_stale_cache`、`test_vector_rejects_invalid_sha1`。
- **注释**：每个用例函数前恰好 1 行简洁中文注释，说明该用例验证什么；每个测试文件头部均按 `[AI生成]` / `[AI生成-人工修改]` / `[手写]` 规范标注来源与对应提示词归档路径，无模板化 docstring。
- **组织**：接口类文件采用真实感数据（如 `https://github.com/houjie/jit-test.git`）；手写的 `test_api_projects.py` 11 个用例全部为独立函数，其余接口文件按实际需要保留参数化。
- **参数化**：底层 4 个文件保留 `@pytest.mark.parametrize` 矩阵，覆盖阈值边界、非法输入、状态流转；接口类文件保留错误映射、状态机、阈值等必要参数化。
- **结构**：全部用例遵循 AAA 模式（Arrange-Act-Assert）。其中 5 个 `[AI生成-人工修改]` 接口文件（96 例）、手写的 `test_api_projects.py`（11 例）与 `tests/test_main.py`（5 例）显式划分 `# Arrange` / `# Act` / `# Assert` 三段；`test_szz_pipeline.py`（6 例）与底层 4 个 `[AI生成]` 文件沿用紧凑写法（`# Act / Assert` 合并标记或省略标记）。
- **场景完整**：正常 / 边界 / 异常三类场景齐备，断言针对核心逻辑与 `detail`/`error_code` 文案。

## 七、测试过程中发现的真实缺陷

1. 在编写预测接口回归测试时发现：`main.get_prediction` 中主动抛出的 `HTTPException(400)`（推理失败）被随后的 `except Exception` 捕获并改写成 500。已修复：

```python
except HTTPException:
    raise  # 推理失败(400)等主动抛出的 HTTP 异常应原样返回，不能被下面的兜底改写成 500
```

修复后 `test_prediction_failed_result_returns_400` 通过，接口可按预期返回 400 与明确原因。

2. 在 SZZ 全链路测试中发现：克隆目录放在 `backen/cloned_repos` 时，`uvicorn --reload` 会监视 `backen/` 下所有 `*.py`，克隆任何含 `.py` 的仓库都会触发后端重载，导致内存任务表被清空（前端轮询报「任务不存在」）。已将克隆目录调整到项目根 `jit-backend/cloned_repos`，测试内的 `repo_local_path` 断言同步更新。

## 八、交付物清单

| 交付物          | 路径（相对 `unit_test/`）                                        | 状态                                 |
| ------------ | ---------------------------------------------------------- | ---------------------------------- |
| 单元测试代码文件     | `tests/`（12 个测试文件 + `conftest.py`）                          | 214 通过，135 个用例函数均有 1 行注释，接口类与手写用例遵循 AAA 三段 |
| 覆盖率报告 HTML   | `coverage_report/html/index.html`                          | 行覆盖 90.12%、分支覆盖 85.44%             |
| 覆盖率报告 PDF   | `coverage_report/覆盖率报告.pdf`                               | pytest 执行结果与覆盖率终端统计（2 页）          |
| 单元测试说明文档     | `README.md`                                                | 本文档                                |
| AI 提示词归档     | `prompts/`（12 个 Markdown）                                  | 按模块归档，覆盖全部 AI 参与模块，含总览与人工改写记录      |
