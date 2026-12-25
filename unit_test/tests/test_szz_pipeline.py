# [AI生成-人工修改] 来源：AI 生成初稿，人工补充真实 git 仓库与真实模型产物用例
# 覆盖：SZZ 标注、/datasets/generate、/models/train、训练产物注册并在仓库批量预测中使用
import hashlib
import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import database
import main
import models
from conftest import VALID_FEATURES
from szz_labeler import label_repo

FEATURES = "ns nd nf entropy la ld lt fix ndev age nuc exp rexp sexp".split()


def _git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def _init_repo(tmp_path, name="repo"):
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "tester")
    _git(repo, "config", "commit.gpgsign", "false")
    return repo


def _commit(repo, files, message):
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def test_szz_marks_introducing_commit(tmp_path):
    repo = _init_repo(tmp_path)
    root = _commit(repo, {"README.md": "demo\n"}, "init repo")
    intro = _commit(repo, {"calc.py": "def add(a, b):\n    return a + b\n"}, "add add()")
    other = _commit(repo, {"utils.py": "def f():\n    return 1\n"}, "add utils")
    fix = _commit(repo, {"calc.py": "def add(a, b):\n    return a - b\n"}, "fix: wrong operator in add (#1)")

    result = label_repo(str(repo))
    labels = result["labels"]

    assert labels[intro] == 1
    assert labels[fix] == 0      # 修复提交本身不是缺陷引入提交
    assert labels[root] == 0     # 根提交（初始导入）不作为缺陷引入
    assert labels[other] == 0
    assert result["stats"]["fix_commits"] == 1
    assert result["stats"]["positive_commits"] == 1


def test_szz_follows_rename(tmp_path):
    repo = _init_repo(tmp_path)
    _commit(repo, {"README.md": "demo\n"}, "init repo")
    intro = _commit(repo, {"old.py": "def run():\n    return 42\n"}, "add run()")
    _git(repo, "mv", "old.py", "new.py")
    _git(repo, "commit", "-m", "rename module")
    fix = _commit(repo, {"new.py": "def run():\n    return 0\n"}, "fix crash in run")

    result = label_repo(str(repo))
    assert result["labels"][intro] == 1
    assert result["labels"][fix] == 0


def _seed_repo_with_commits(db_session, count=20):
    now = datetime(2023, 1, 1)
    repo = models.Repository(name="demo-repo", url="https://example.com/demo.git", cloned_at=now)
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    hashes = []
    for i in range(count):
        h = f"{i:040x}"
        hashes.append(h)
        db_session.add(models.Commit(
            hash=h, author="dev", email="dev@example.com", message=f"change {i}",
            date=now + timedelta(days=i), repository_id=repo.id, **VALID_FEATURES,
        ))
    db_session.commit()
    return repo, hashes


def test_generate_dataset_and_train(client, db_session, isolated_environment, monkeypatch, tmp_path):
    repo, hashes = _seed_repo_with_commits(db_session)
    local_dir = tmp_path / "local_repo"
    local_dir.mkdir()
    labels = {h: (1 if i % 2 == 0 else 0) for i, h in enumerate(hashes)}
    monkeypatch.setattr(main, "repo_local_path", lambda url: str(local_dir))
    monkeypatch.setattr(main, "szz_label_repo", lambda path: {
        "labels": labels, "stats": {"label_source": "szz-heuristic-v1", "fix_commits": 2}
    })

    r = client.post("/datasets/generate", json={"repo_id": repo.id, "dataset_name": "demo-ds"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["rows"] == 20 and body["positives"] == 10 and body["negatives"] == 10
    assert body["label_source"] == "szz-heuristic-v1"
    assert body["trainable"] is True

    listed = client.get("/datasets").json()
    hit = [d for d in listed["datasets"] if d["dataset_id"] == body["dataset_id"]]
    assert listed["total"] >= 1 and len(hit) == 1
    assert hit[0]["dataset_name"] == "demo-ds" and hit[0]["rows"] == 20
    assert hit[0]["trainable"] is True and hit[0]["csv_exists"] is True

    meta = json.loads(Path(main._dataset_meta_path(body["dataset_id"])).read_text(encoding="utf-8"))
    csv_path = Path(meta["csv_path"])
    assert csv_path.exists()
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0].split(",") == ["project_id", "commit_hash", "commit_time", "is_bug_inducing", *FEATURES]
    assert len(lines) == 21
    db_session.expire_all()
    assert db_session.query(models.Commit).filter(models.Commit.is_bug_inducing == 1).count() == 10

    r = client.post("/models/train", json={
        "dataset_id": body["dataset_id"], "model_type": "logistic_regression",
        "train_ratio": 0.7, "val_ratio": 0.15, "test_ratio": 0.15,
    })
    assert r.status_code == 200, r.text
    task = client.get(f"/tasks/{r.json()['task_id']}").json()
    assert task["status"] == "success"
    assert task["dataset_id"] == body["dataset_id"]
    assert task["models"] == ["logistic_regression"]

    assert client.post("/models/train", json={"dataset_id": "ds_missing"}).status_code == 404
    assert client.post("/models/train", json={"dataset_id": body["dataset_id"], "model_type": "nope"}).status_code == 400


def test_generate_dataset_requires_cloned_repo(client, db_session, monkeypatch, tmp_path):
    repo, _ = _seed_repo_with_commits(db_session, count=2)
    monkeypatch.setattr(main, "repo_local_path", lambda url: str(tmp_path / "missing"))
    r = client.post("/datasets/generate", json={"repo_id": repo.id})
    assert r.status_code == 400
    assert "尚未克隆" in r.json()["detail"]
    assert client.post("/datasets/generate", json={"repo_id": 99999}).status_code == 404


def _write_user_run(run_dir: Path):
    """构造一个与真实训练产物同结构的 run 目录（含真实 sklearn 模型与 sha256）。"""
    model_dir = run_dir / "models" / "logistic_regression"
    model_dir.mkdir(parents=True)
    rows = []
    for i in range(20):
        row = [float(VALID_FEATURES[k]) + (i % 3 if k in ("ns", "nd", "nf", "la", "ld", "lt", "ndev", "nuc", "exp", "sexp") else 0.1 * i)
               for k in FEATURES]
        rows.append(row)
    x = np.array(rows)
    y = np.array([i % 2 for i in range(20)])
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(x, y)
    artifact = model_dir / "model.joblib"
    joblib.dump(model, artifact)
    manifest = {
        "package_version": "user-training-v1", "status": "experimental",
        "default_model": "logistic_regression",
        "models": {"logistic_regression": {
            "version": "user-custom-v1-run", "artifact": "models/logistic_regression/model.joblib",
            "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(), "threshold": 0.5,
            "feature_schema_version": "team-kamei14-v1",
        }},
    }
    schema = {
        "version": "team-kamei14-v1", "feature_order": FEATURES,
        "fields": {k: {"integer": k not in ("entropy", "age", "rexp"), "minimum": 0, "missing": "reject"}
                   for k in FEATURES},
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (run_dir / "feature_schema.json").write_text(json.dumps(schema), encoding="utf-8")
    return "logistic_regression"


def test_user_trained_model_used_for_repo_prediction(client, sample_data, isolated_environment, db_session):
    run_dir = Path(main.UPLOAD_DIR) / "run_demo0001"
    algorithm = _write_user_run(run_dir)
    model_key = f"run_demo0001:{algorithm}"

    predictor, name = main.resolve_model(model_key)
    assert predictor is not None and name == algorithm

    cid = sample_data["commits"][0].id
    r = client.get(f"/predictions/{cid}", params={"model_id": model_key})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["model_id"] == model_key
    assert 0.0 <= body["risk_score"] <= 1.0
    db_session.expire_all()
    stored = db_session.query(models.Prediction).filter(
        models.Prediction.commit_id == cid, models.Prediction.model_id == model_key
    ).first()
    assert stored is not None

    rid = sample_data["repo"].id
    r = client.post(f"/repos/{rid}/batch-predict", params={"model_id": model_key})
    assert r.status_code == 200, r.text
    batch = r.json()
    assert batch["successful"] == 2 and batch["failed"] == 0
    assert batch["model_id"] == model_key

    # 不存在的训练产物仍按未知模型拒绝
    r = client.post(f"/repos/{rid}/batch-predict", params={"model_id": "run_missing:logistic_regression"})
    assert r.status_code == 400 and "未知模型" in r.json()["detail"]

    listed = client.get("/models/").json()
    assert model_key in listed["predictable_model_ids"]


def test_full_repo_flow_with_real_training(client, db_session, isolated_environment, monkeypatch, tmp_path):
    """真实 git 仓库 → SZZ 标注 → 数据集 CSV → 真实训练引擎 → 注册模型 → 仓库批量预测。"""
    from datetime import timezone
    from feature_extractor import extract_features
    from ml.training.user_training import train_dataset as real_train_dataset

    repo_dir = _init_repo(tmp_path, "realdemo")
    base = datetime(2023, 1, 1, tzinfo=timezone.utc)
    tick = [0]

    def real_commit(message, files):
        for name, content in files.items():
            path = repo_dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        _git(repo_dir, "add", "-A")
        date = (base + timedelta(days=tick[0])).isoformat()
        tick[0] += 1
        done = subprocess.run(
            ["git", "-C", str(repo_dir), "commit", "-m", message],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env={**__import__("os").environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date},
        )
        assert done.returncode == 0, done.stderr
        return _git(repo_dir, "rev-parse", "HEAD")

    real_commit("init repo", {"README.md": "demo\n"})
    for i in range(12):
        real_commit(f"add module {i}", {f"mod{i}.py": f"def f{i}():\n    return {i}\n    # feature {i}\n"})
        real_commit(f"fix: wrong result in module {i} (#{i})", {f"mod{i}.py": f"def f{i}():\n    return {i + 1}\n    # feature {i}\n"})

    features = extract_features(str(repo_dir))
    hashes = _git(repo_dir, "rev-list", "--reverse", "HEAD").split()
    repo = models.Repository(name="realdemo", url="https://example.com/realdemo.git", cloned_at=base)
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    for sha in hashes:
        stamp = _git(repo_dir, "log", "-1", "--format=%cI", sha)
        db_session.add(models.Commit(
            hash=sha, author="dev", email="dev@example.com", message="commit",
            date=datetime.fromisoformat(stamp).astimezone(timezone.utc).replace(tzinfo=None),
            repository_id=repo.id, **{k: features[sha][k] for k in FEATURES},
        ))
    db_session.commit()

    monkeypatch.setattr(main, "repo_local_path", lambda url: str(repo_dir))
    monkeypatch.setattr(main, "train_dataset", real_train_dataset)

    gen = client.post("/datasets/generate", json={"repo_id": repo.id, "dataset_name": "real-ds"})
    assert gen.status_code == 200, gen.text
    dataset = gen.json()
    assert dataset["rows"] == 25 and dataset["positives"] == 12
    assert dataset["trainable"] is True, dataset["train_blocker"]

    trained = client.post("/models/train", json={"dataset_id": dataset["dataset_id"], "model_type": "logistic_regression"})
    assert trained.status_code == 200, trained.text
    task = client.get(f"/tasks/{trained.json()['task_id']}").json()
    assert task["status"] == "success", task
    assert task["metrics"]["logistic_regression"]["ap"] >= 0

    listed = client.get("/models/").json()
    assert len(listed["predictable_model_ids"]) == 1
    model_key = listed["predictable_model_ids"][0]

    predicted = client.post(f"/repos/{repo.id}/batch-predict", params={"model_id": model_key})
    assert predicted.status_code == 200, predicted.text
    body = predicted.json()
    assert body["successful"] == 25 and body["failed"] == 0
    assert body["model_id"] == model_key
