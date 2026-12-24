# [AI生成-人工修改] AI 来源标注：AI 生成初稿，人工修改 StaticPool 共享连接与全局 dependency_overrides 隔离方案
# 生成日期：2026-12-24
# 提示词归档：prompts/conftest.md
# 职责：完全隔离外部依赖（内存 SQLite、假预测器、假训练引擎、临时上传目录），
#       保证任何测试都不会连接真实数据库或网络。
"""Pytest 全局隔离夹具：在导入 main 之前替换数据库引擎。"""
import copy
import json
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# === Arrange：在 main 导入之前接管数据库（main 顶部会执行 create_all 与 PRAGMA） ===
import database  # noqa: E402

# StaticPool 让主线程与 TestClient 工作线程共享同一个内存连接
_TEST_ENGINE = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
database.engine = _TEST_ENGINE
database.SessionLocal = sessionmaker(
    autocommit=False, autoflush=False, bind=_TEST_ENGINE
)

import models  # noqa: E402
import main  # noqa: E402

models.Base.metadata.create_all(bind=_TEST_ENGINE)

FEATURES = "ns nd nf entropy la ld lt fix ndev age nuc exp rexp sexp".split()
VALID_FEATURES = {
    "ns": 5, "nd": 3, "nf": 2, "entropy": 1.6, "la": 100, "ld": 20,
    "lt": 10, "fix": 1, "ndev": 4, "age": 10.0, "nuc": 2,
    "exp": 3, "rexp": 4.0, "sexp": 1,
}
MODEL_IDS = [
    "logistic_regression", "decision_tree", "random_forest", "gradient_boosting",
    "knn", "rbf_svm", "gaussian_nb", "deep_mlp",
]


class FakePredictor:
    """内存预测器：完全隔离 joblib 模型文件与推理过程，行为可由测试覆写。"""

    def __init__(self):
        self.root = Path("jit-model-handoff-v1")
        self.manifest = {
            "package_version": "jit-model-handoff-v1",
            "default_model": "logistic_regression",
            "models": {
                mid: {"version": "experiment-v1", "threshold": 0.5, "artifact": f"models/{mid}/model.joblib"}
                for mid in MODEL_IDS
            },
        }
        self.schema = {
            "version": "jit14-v5-preliminary",
            "feature_order": FEATURES,
            "fields": {k: {"integer": k not in ("entropy", "age", "rexp"), "minimum": 0} for k in FEATURES},
        }
        self.calls = []
        self.predict_batch_impl = None

    def predict_batch(self, request):
        self.calls.append(copy.deepcopy(request))
        if self.predict_batch_impl is not None:
            return self.predict_batch_impl(request)
        model_id = request["model_id"]
        return {
            "package_version": self.manifest["package_version"],
            "model_id": model_id,
            "total": len(request["records"]),
            "successful": len(request["records"]),
            "failed": 0,
            "results": [
                {
                    "index": i,
                    "status": "success",
                    "model_id": model_id,
                    "risk_score": 0.5 + 0.01 * i,
                }
                for i in range(len(request["records"]))
            ],
        }


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    """每个测试前清空内存库、隔离上传目录与后台依赖，测试后还原。"""
    # Arrange：清空所有表（外键顺序：先子表后父表）
    with _TEST_ENGINE.begin() as conn:
        for table in reversed(models.Base.metadata.sorted_tables):
            conn.execute(table.delete())

    fake = FakePredictor()
    monkeypatch.setattr(main, "predictor", fake)
    monkeypatch.setattr(main, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(main, "task_status_db", {})
    monkeypatch.setattr(main, "clone_and_parse_repo", lambda url, local_dir=None: [])
    monkeypatch.setattr(main, "get_commit_diff", lambda url, sha: "mock diff")
    monkeypatch.setattr(main, "train_dataset", lambda *args, **kwargs: None)
    (tmp_path / "uploads").mkdir(exist_ok=True)

    # 全局覆盖 get_db：让任何 TestClient(app)（含原有 test_main.py）都走内存库
    def _override_get_db():
        db = database.SessionLocal()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[main.get_db] = _override_get_db
    yield fake
    main.app.dependency_overrides.clear()
    main.task_status_db.clear()


@pytest.fixture
def client():
    """Act：FastAPI TestClient（数据库已由 autouse 夹具隔离）。"""
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def db_session():
    """直接访问内存数据库的会话，用于精确断言与预置数据。"""
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def sample_data(db_session):
    """预置一套完整关联数据：项目 → 仓库 → 2 条提交 → 预测 → 审查。"""
    now = datetime(2023, 11, 9, 17, 15, 22)
    project = models.Project(name="demo-project", git_url="https://example.com/demo.git", owner="alice")
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    repo = models.Repository(
        name="demo-repo", url="https://example.com/demo.git", cloned_at=now, project_id=project.id
    )
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)

    commits = []
    for i, sha in enumerate(["a" * 40, "b" * 40]):
        commit = models.Commit(
            hash=sha, author="alice", email="alice@example.com",
            message=f"commit {i}", date=datetime(2023, 11, 9, 16, 0, i),
            repository_id=repo.id, **VALID_FEATURES,
        )
        db_session.add(commit)
        commits.append(commit)
    db_session.commit()
    for c in commits:
        db_session.refresh(c)

    prediction = models.Prediction(
        commit_id=commits[0].id, risk_score=0.82, level="高",
        model_id="logistic_regression", explanation_available=0, predicted_at=now,
    )
    db_session.add(prediction)
    db_session.commit()
    db_session.refresh(prediction)

    review = models.Review(
        commit_id=commits[0].id, status="待审查", handler="bob",
        risk_score_at_creation=0.82, created_at=now, updated_at=now,
    )
    db_session.add(review)
    db_session.commit()
    db_session.refresh(review)

    return {
        "project": project, "repo": repo, "commits": commits,
        "prediction": prediction, "review": review,
    }
