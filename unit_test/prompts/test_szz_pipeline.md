# 提示词：SZZ 标注与仓库直连预测链路单元测试

> 说明：四要素结构化字段依据 2026-12-25 实际生成任务与约束整理，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest、GitPython 的后端测试工程师，负责为 jit-backend 新增的「SZZ 标注 → 数据集生成 → 模型训练 → 模型注册 → 仓库直连预测」链路编写单元测试与集成测试。

## 业务背景
原来 `/datasets/generate` 与 `/models/train` 返回 501，系统只能上传 CSV 训练、只能用 8 个冻结模型预测。本次新增 `szz_labeler.label_repo`（启发式 SZZ 标注）并实现上述两个接口与用户训练产物（`run_<task_id>:<算法>`）的预测解析，需要测试保证整条链路可用且不破坏原有冻结模型预测。

## 约束条件
- 依赖隔离：不连接真实 sql_app.db、不访问网络；需要真实 git 行为的用例只在 `tmp_path` 下临时构造仓库；预测器使用 conftest 的 FakePredictor
- 用例覆盖正常 / 边界 / 异常场景，断言针对响应字段、数据库回写与任务状态
- 真实训练用例可替换 `main.train_dataset` 为真实训练引擎 `ml.training.user_training.train_dataset`，产物写入临时目录
- 文件头标注 `[AI生成-人工修改]` 来源；每用例前 1 行中文注释
- git 子进程输出显式指定 UTF-8 编码，避免中文 Windows 下 GBK 解码失败

## 输出格式
输出 `tests/test_szz_pipeline.py`，附「生成结果」列出用例数、通过情况与端到端验证结论。

## 提示词（原始正文）
为 jit-backend 新增链路编写 `backen/tests/test_szz_pipeline.py`：
- `szz_labeler.label_repo`：修复提交（fix/bug/hotfix/patch/resolve 等关键词）修改的行经 `git blame -M -C` 回溯到的引入提交标为正样本；根提交与修复提交本身不标；能跟随文件重命名。
- `POST /datasets/generate`：从库内提交特征 + SZZ 标签生成 14 维训练 CSV，校验 `rows/positives/negatives/trainable/label_source`，标签回写 `commits.is_bug_inducing`；仓库本地克隆不存在时返回 400；正样本或样本不足时 `trainable=false` 并返回 `train_blocker`。
- `POST /models/train`：按 `dataset_id` 复用真实训练引擎，任务状态可从 `/tasks/{task_id}` 查询到 `success`，产物注册为 `run_<task_id>:<算法>`。
- 用户训练模型预测：`/predictions/{commit_id}` 与 `/repos/{id}/batch-predict` 可用 `run_<task_id>:<算法>`；未知 `run_` 模型仍返回 400；`/models/` 的 `predictable_model_ids` 包含新模型。
- 真实 git 仓库全链路：在 `tmp_path` 构造 25 个提交（12 功能 + 12 fix），走完 SZZ 标注 → 数据集生成（25 条 / 12 正样本 / trainable）→ 真实训练 → 批量预测 25/25 成功。

## 生成结果
- 生成 `backen/tests/test_szz_pipeline.py`，6 个用例（SZZ 引入提交标注、重命名跟踪、数据集生成与训练、未克隆仓库 400、用户模型预测与模型目录、真实 git 仓库全链路），全部通过。
- 人工补充：真实 git 仓库用例的提交时间与断言细节、`tmp_path` 克隆目录隔离、真实训练引擎产物路径；统一 `subprocess.run` 的 `encoding="utf-8", errors="replace"` 修复 PowerShell 下 GBK 解码报错。
