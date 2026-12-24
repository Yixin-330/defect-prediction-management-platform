# 提示词：真实训练引擎输入契约单元测试

> 说明：以下四要素结构化字段于 2026-12-24 依据当时实际生成任务与约束整理补全，原始提示词正文与生成结果保持原样。

## 角色设定
你是一名熟悉 FastAPI、SQLAlchemy、pytest 的后端测试工程师，负责 jit-backend 项目的单元测试编写与人工审核。

## 业务背景
ml/training/user_training.py 是真实训练引擎入口，负责 CSV 解析、14 维特征校验、7:1.5:1.5 时间切分、标签校验与训练产物落盘。

## 约束条件
- 全部依赖隔离：不得连接真实 sql_app.db、网络或真实模型文件，统一使用 conftest.py 夹具
- 用例体内遵循 AAA（Arrange / Act / Assert）三段结构，命名清晰，断言精准针对核心逻辑
- 覆盖正常 / 边界 / 异常三类场景，文件头标注来源与提示词归档路径
- 覆盖 read_dataset / split_dataset / validate_and_preview / train_dataset 参数校验全部错误码分支
- 补一个端到端真实训练单模型用例（临时目录、20 行数据、1 个算法），不依赖外部数据
- 注意 TrainingError 只有 code 属性、错误文案在 str(exc)；csv.DictWriter 需 extrasaction='ignore'

## 输出格式
输出 `tests/test_user_training.py`；附「生成结果」列出用例数、通过情况与模块覆盖率。

## 提示词（原始正文）
为 `backen/ml/training/user_training.py` 编写 `tests/test_user_training.py`：
- 覆盖 `read_dataset`：正常解析并按时间排序；缺列/重复表头 `INVALID_COLUMNS`；身份、时间、特征非法 `INVALID_DATASET`（参数化 9 类）；重复身份；标签非 0/1 `LABELS_REQUIRED`；空数据 `EMPTY_DATASET`。
- 覆盖 `split_dataset`：7:1.5:1.5 切分、显式时间边界、非法配置 `INVALID_SPLIT`（参数化 5 类）、样本过少导致空 split。
- 覆盖 `validate_and_preview`：单类别 `SINGLE_CLASS` 与摘要返回。
- 覆盖 `train_dataset` 参数校验 `VERSION_REQUIRED`/`INVALID_CONFIG`（参数化 6 类）。
- 补一个端到端真实训练单模型用例（临时目录、20 行数据、1 个算法），验证产出 status/manifest/metrics/splits/feature_schema/model 文件，不依赖外部数据。
- 注意 `TrainingError` 只有 `code` 属性、错误文案在 `str(exc)` 中；`csv.DictWriter` 需 `extrasaction="ignore"` 以支持少列测试；AAA 结构、参数化、AI 来源标注。

## 生成结果
- 31 个用例，全部通过，模块覆盖率 83%。
