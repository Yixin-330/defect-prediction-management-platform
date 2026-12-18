from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from sqlalchemy import func, text
import uuid
import json

from database import SessionLocal, engine
import models
from git_parser import clone_and_parse_repo, get_commit_diff
from fastapi.middleware.cors import CORSMiddleware

models.Base.metadata.create_all(bind=engine)

# 兼容旧库：create_all 只建表不补列，旧 sql_app.db 的 repositories 表缺 project_id
with engine.begin() as conn:
    existing_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(repositories)"))]
    if existing_cols and "project_id" not in existing_cols:
        conn.execute(text("ALTER TABLE repositories ADD COLUMN project_id INTEGER"))
        print("✅ 已为旧版 repositories 表补充 project_id 列")

app = FastAPI(docs_url="/docs", redoc_url="/redoc")
# 允许前端跨域访问（开发阶段配置，生产环境要收紧）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有源，方便前端本地开发
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有 HTTP 方法
    allow_headers=["*"],  # 允许所有请求头
)

# ========== 加载 B 同学的模型 ==========
import os
import sys
import shutil
from fastapi import File, UploadFile, Form


sys.path.append(os.path.abspath("jit-model-handoff-v1"))
from adapter import Predictor, ModelError

# 必须插到最前：user_training.py 内部 `from train_validation import REGISTRY` 要拿到
# ml/training 下的 8 模型注册表；若只 append，会被 backen/train_validation.py 的旧版（2 模型）抢先。
sys.path.insert(0, os.path.abspath("ml/training"))
try:
    from user_training import train_dataset, TrainingError, REGISTRY
    print("✅ 真实训练引擎加载成功！")
except Exception as e:
    print(f"⚠️ 训练引擎加载失败: {e}")

MODEL_DIR = os.path.abspath("jit-model-handoff-v1")
try:
    predictor = Predictor(MODEL_DIR)
    print("✅ 8 模型 Predictor 加载成功！")
except Exception as e:
    predictor = None
    print(f"⚠️ 模型加载失败: {e}")

# 定义“快递单”格式
class ProjectCreate(BaseModel):
    name: str
    git_url: str
    owner: Optional[str] = None
    description: Optional[str] = None

# 获取数据库连接
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 1. 查所有项目
@app.get("/projects/")
def read_projects(db: Session = Depends(get_db)):
    return db.query(models.Project).all()

# 2. 新增项目
@app.post("/projects/")
def create_project(project: ProjectCreate, db: Session = Depends(get_db)):
    db_project = models.Project(name=project.name, git_url=project.git_url, owner=project.owner,
        description=project.description)
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project

# 3. 根据 ID 查单个学生
@app.get("/projects/{project_id}")
def read_project(project_id: int, db: Session = Depends(get_db)):
    # filter 相当于 SQL 里的 WHERE id = sproject_id
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if project is None:
        # 如果没找到，返回 404 错误，前端就知道数据不存在
        raise HTTPException(status_code=404, detail="项目不存在")
    return project

# 4. 修改项目
@app.put("/projects/{project_id}")
def update_project(project_id: int, project: ProjectCreate, db: Session = Depends(get_db)):
    db_project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if db_project is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    db_project.name = project.name
    db_project.git_url = project.git_url
    db_project.owner = project.owner
    db_project.description = project.description
    db.commit()
    db.refresh(db_project)
    return db_project

# 5. 删除项目
@app.delete("/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)):
    db_project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if db_project is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    db.delete(db_project)
    db.commit()
    return {"message": "删除成功"}

# 6. 克隆 Git 仓库并解析提交记录
class RepoCloneRequest(BaseModel):
    repo_url: str

@app.get("/repos/")
def list_repos(db: Session = Depends(get_db)):
    """列出所有已接入仓库，供前端按真实仓库 ID 选择（区别于项目 ID）。"""
    repos = db.query(models.Repository).order_by(models.Repository.id).all()
    result = []
    for repo in repos:
        commit_count = db.query(models.Commit).filter(
            models.Commit.repository_id == repo.id
        ).count()
        result.append({
            "id": repo.id,
            "name": repo.name,
            "url": repo.url,
            "project_id": repo.project_id,
            "cloned_at": repo.cloned_at,
            "commit_count": commit_count
        })
    return result

@app.post("/repos/clone")
def clone_repo(request: RepoCloneRequest, db: Session = Depends(get_db)):
    try:
        # 1. 拉取 Git 仓库
        commits_data = clone_and_parse_repo(request.repo_url)
        
        # 2. 检查这个仓库是否已经存过，避免重复
        repo_name = request.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        existing_repo = db.query(models.Repository).filter(models.Repository.url == request.repo_url).first()
        
        if existing_repo:
            # 如果已经存在，先删掉旧的 commits 记录，重新存（简单粗暴，方便测试）
            db.query(models.Commit).filter(models.Commit.repository_id == existing_repo.id).delete()
            repo = existing_repo
        else:
            # 没存过，新建仓库记录
            repo = models.Repository(
                name=repo_name, 
                url=request.repo_url, 
                cloned_at=datetime.now()
            )
            db.add(repo)
            db.commit()
            db.refresh(repo)
        
        # 3. 把拉取到的 commits 存进数据库
        for c in commits_data:
            db_commit = models.Commit(
                hash=c["hash"],
                author=c["author"],
                email=c["email"],
                message=c["message"],
                date=datetime.fromisoformat(c["date"]),
                repository_id=repo.id
            )
            db.add(db_commit)
        
        db.commit() # 统一提交
        
        return {
            "message": "仓库解析并保存成功",
            "repository_id": repo.id,
            "total_commits_saved": len(commits_data)
        }
    except Exception as e:
        msg = str(e)
        if "Could not connect to server" in msg or "Failed to connect" in msg or "unable to access" in msg:
            detail = "无法连接远程仓库服务器，请检查网络或代理设置后重试"
        elif "Repository not found" in msg or "does not exist" in msg:
            detail = "仓库地址无效或不存在，请确认 URL 是否正确"
        else:
            detail = f"仓库拉取或保存失败: {msg}"
        raise HTTPException(status_code=500, detail=detail)

# 7. 查询某个仓库的所有提交记录
@app.get("/repos/{repo_id}/commits")
def read_repo_commits(repo_id: int, db: Session = Depends(get_db)):
    # 先查仓库是否存在
    repo = db.query(models.Repository).filter(models.Repository.id == repo_id).first()
    if repo is None:
        raise HTTPException(status_code=404, detail="仓库不存在")

    commits = db.query(models.Commit).filter(
        models.Commit.repository_id == repo_id
    ).order_by(models.Commit.date.desc()).all()

    # 查询该仓库下的所有提交
    return {
        "repository": repo.name,
        "total": len(commits),
        "commits": commits
    }

# 用内存字典临时存任务状态（真实项目应该用 Redis 或数据库）
task_status_db = {}

def background_clone_and_save(repo_url: str, task_id: str, project_id: int = None):
    # 因为脱离了请求上下文，必须重新创建一个独立的数据库连接
    db = SessionLocal()
    try:
        # 更新状态为“进行中”
        task_status_db[task_id] = {"status": "processing", "message": "正在克隆并解析仓库..."}
        
        # 执行耗时的 Git 克隆
        commits_data = clone_and_parse_repo(repo_url)
        
        # 存库逻辑
        repo_name = repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        existing_repo = db.query(models.Repository).filter(models.Repository.url == repo_url).first()
        
        if existing_repo:
            db.query(models.Commit).filter(models.Commit.repository_id == existing_repo.id).delete()
            repo = existing_repo
            
            if project_id:
                repo.project_id = project_id
                db.commit()
        else:
            repo = models.Repository(
                name=repo_name, 
                url=repo_url, 
                cloned_at=datetime.now(),
                project_id=project_id  # 绑定项目 ID
            )
            db.add(repo)
            db.commit()
            db.refresh(repo)
            
        for c in commits_data:
            db_commit = models.Commit(
                hash=c["hash"], author=c["author"], email=c["email"],
                message=c["message"], date=datetime.fromisoformat(c["date"]),
                repository_id=repo.id
            )
            db.add(db_commit)
        db.commit()
        
        # 更新状态为“成功”
        task_status_db[task_id] = {
            "status": "success", 
            "message": f"解析成功，共保存 {len(commits_data)} 条提交记录",
            "repository_id": repo.id
        }
    except Exception as e:
        msg = str(e)
        if "Could not connect to server" in msg or "Failed to connect" in msg or "unable to access" in msg:
            detail = "无法连接远程仓库服务器，请检查网络或代理设置后重试"
        elif "Repository not found" in msg or "does not exist" in msg:
            detail = "仓库地址无效或不存在，请确认 URL 是否正确"
        else:
            detail = f"仓库拉取失败: {msg}"
        task_status_db[task_id] = {"status": "failed", "message": detail}
    finally:
        db.close()

# 2. 对外提供的异步接口（前端调用这个）
@app.post("/repos/clone-async")
def clone_repo_async(
    request: RepoCloneRequest, 
    background_tasks: BackgroundTasks,
    project_id: int = None 
):
    task_id = str(uuid.uuid4()) # 生成唯一任务单号
    task_status_db[task_id] = {"status": "pending", "message": "任务已提交，正在排队"}
    background_tasks.add_task(background_clone_and_save, request.repo_url, task_id, project_id)
    
    return {
        "task_id": task_id,
        "message": "任务已提交后台处理"
    }

# 3. 查询任务状态的接口
@app.get("/tasks/{task_id}")
def get_task_status(task_id: str):
    task = task_status_db.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task

# 8. 看板统计接口（供前端画图）
@app.get("/dashboard/summary")
def get_dashboard_summary(db: Session = Depends(get_db)):
    """所有统计均来自后端已入库的真实检测记录，不使用启发式规则或硬编码趋势。"""
    total_commits = db.query(models.Commit).count()
    total_repos = db.query(models.Repository).count()
    total_projects = db.query(models.Project).count()
    predicted_commits = db.query(models.Prediction).count()

    # 等级由后端按真实模型分数写入，这里直接按 level 统计，保证与页面标签完全一致
    level_counts = {
        row[0]: row[1]
        for row in db.query(models.Prediction.level, func.count(models.Prediction.id))
        .group_by(models.Prediction.level).all()
    }
    high_risk_commits = level_counts.get("高", 0)
    medium_risk_commits = level_counts.get("中", 0)
    low_risk_commits = level_counts.get("低", 0)

    recent_commits = db.query(models.Commit).order_by(models.Commit.date.desc()).limit(5).all()

    # 按预测日期聚合真实等级分布，替换原先 2023-11 的硬编码假数据
    trend_map = {}
    for predicted_at, level in db.query(
        models.Prediction.predicted_at, models.Prediction.level
    ).all():
        day = predicted_at.strftime("%Y-%m-%d") if predicted_at else "未知"
        bucket = trend_map.setdefault(day, {
            "date": day, "risk_count": 0, "mid_count": 0, "low_count": 0
        })
        key = {"高": "risk_count", "中": "mid_count", "低": "low_count"}.get(level)
        if key:
            bucket[key] += 1
    risk_trend = [trend_map[day] for day in sorted(trend_map)]

    return {
        "total_commits": total_commits,
        "total_repos": total_repos,
        "total_projects": total_projects,
        "predicted_commits": predicted_commits,
        "high_risk_commits": high_risk_commits,
        "medium_risk_commits": medium_risk_commits,
        "low_risk_commits": low_risk_commits,
        "recent_commits": recent_commits,
        "risk_trend": risk_trend
    }

# ========== 预测结果接口 ==========
class PredictionResponse(BaseModel):
    commit_id: int
    risk_score: float
    level: str
    model_id: str
    predicted_at: str
    explanation_available: bool
    # ========== 放特征解释列表 ========
    explanation: Optional[list] = None 

@app.get("/predictions/{commit_id}", response_model=PredictionResponse)
def get_prediction(
    commit_id: int,  
    model_id: str = "logistic_regression", 
    force_refresh: bool = False,
    db: Session = Depends(get_db)
):
    commit = db.query(models.Commit).filter(models.Commit.id == commit_id).first()
    if commit is None:
        raise HTTPException(status_code=404, detail="提交不存在")

    # 查历史缓存：缓存键必须包含 model_id，否则切换模型会命中另一种模型的旧结果
    existing = db.query(models.Prediction).filter(
        models.Prediction.commit_id == commit_id,
        models.Prediction.model_id == model_id
    ).first()
    if existing and not force_refresh:
        return PredictionResponse(
            commit_id=existing.commit_id, risk_score=existing.risk_score,
            level=existing.level, model_id=existing.model_id,
            predicted_at=existing.predicted_at.isoformat(), explanation_available=bool(existing.explanation_available)
        )

    # 强制刷新：只删除该提交 + 该模型的结果，不影响其他模型已生成的预测
    if existing and force_refresh:
        db.delete(existing)
        db.commit()

    if predictor is None:
         raise HTTPException(status_code=503, detail="模型不可用，Predictor加载失败")

    # 使用提交入库时的真实 14 维特征（与 /batch-predict 同一口径），不再用 hash 伪随机生成
    real_features = {
        "ns": commit.ns, "nd": commit.nd, "nf": commit.nf,
        "entropy": commit.entropy, "la": commit.la, "ld": commit.ld,
        "lt": commit.lt, "fix": commit.fix, "ndev": commit.ndev,
        "age": commit.age, "nuc": commit.nuc, "exp": commit.exp,
        "rexp": commit.rexp, "sexp": commit.sexp
    }

    # 构造模型包要求的 Request 格式
    request_body = {
        "feature_schema_version": "jit14-v5-preliminary",  # 与 feature_schema.json 的 version 一致
        "model_id": model_id,
        "records": [{
            "project_id": "course-project",
            "commit_sha": commit.hash.lower(),
            "features": real_features
        }]
    }

    # 调用 8 模型包
    try:
        result = predictor.predict_batch(request_body)
        record_result = result["results"][0]
        
        if record_result["status"] != "success":
            raise HTTPException(status_code=400, detail=f"推理失败: {record_result.get('error')}")
            
        risk_score = record_result["risk_score"]
        model_id = record_result["model_id"]
    except ModelError as e:
        raise HTTPException(status_code=503, detail=f"模型不可用: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"推理服务内部错误: {str(e)}")

    # 映射等级
    if risk_score >= 0.7: level = "高"
    elif risk_score >= 0.4: level = "中"
    else: level = "低"

    # 存库
    now = datetime.now()
    new_pred = models.Prediction(
        commit_id=commit_id, risk_score=risk_score, level=level, model_id=model_id,
        explanation_available=0, predicted_at=now
    )
    db.add(new_pred); db.commit(); db.refresh(new_pred)

    return PredictionResponse(
        commit_id=commit_id, risk_score=risk_score, level=level, model_id=model_id,
        predicted_at=now.isoformat(), explanation_available=False
    )

@app.get("/projects/{project_id}/risk-ranking")
def risk_ranking(project_id: int, db: Session = Depends(get_db)):
    # 通过 Commit、Repository 关联，严格按项目过滤
    predictions = db.query(models.Prediction).join(
        models.Commit, models.Prediction.commit_id == models.Commit.id
    ).join(
        models.Repository, models.Commit.repository_id == models.Repository.id
    ).filter(
        models.Repository.project_id == project_id
    ).order_by(models.Prediction.risk_score.desc()).all()

    # 哈希已在上面的 join 中关联，这里一次性取回，避免逐条 get() 造成 N+1 查询
    commit_ids = [p.commit_id for p in predictions]
    hash_map = {
        row.id: row.hash
        for row in db.query(models.Commit.id, models.Commit.hash)
        .filter(models.Commit.id.in_(commit_ids)).all()
    } if commit_ids else {}
    return {
        "total": len(predictions),
        "items": [
            {
                "commit_id": p.commit_id,
                "risk_score": p.risk_score,
                "level": p.level,
                "commit_hash": hash_map.get(p.commit_id, "")
            }
            for p in predictions
        ]
    }


@app.get("/projects/{project_id}/predictions")
def list_project_predictions(project_id: int, db: Session = Depends(get_db)):
    # 通过 Commit、Repository 关联，严格按项目过滤
    predictions = db.query(models.Prediction).join(
        models.Commit, models.Prediction.commit_id == models.Commit.id
    ).join(
        models.Repository, models.Commit.repository_id == models.Repository.id
    ).filter(
        models.Repository.project_id == project_id
    ).order_by(models.Prediction.risk_score.desc()).all()

    return {
        "total": len(predictions),
        "predictions": predictions
    }

# ========== 审查状态机 ==========
class ReviewCreate(BaseModel):
    commit_id: int
    handler: str
    note: Optional[str] = None

class ReviewUpdate(BaseModel):
    status: str          # 只能是"处理中"、"已处理"、"已忽略"之一
    handler: Optional[str] = None
    note: Optional[str] = None
    conclusion: Optional[str] = None

# 允许的状态流转规则（D5）
ALLOWED_TRANSITIONS = {
    "待审查": ["处理中", "已忽略"],
    "处理中": ["已处理", "已忽略"],
    "已处理": [],   # 终态，不允许再变
    "已忽略": []    # 终态，不允许再变
}

@app.post("/reviews/")
def create_review(review: ReviewCreate, db: Session = Depends(get_db)):
    commit = db.query(models.Commit).filter(models.Commit.id == review.commit_id).first()
    if commit is None:
        raise HTTPException(status_code=404, detail="提交不存在")

    # 必须有预测结果才能创建审查（任务 5.1）
    prediction = db.query(models.Prediction).filter(
        models.Prediction.commit_id == review.commit_id
    ).first()
    if prediction is None:
        raise HTTPException(status_code=400, detail="该提交尚无预测结果，请先调用 /predictions/{commit_id} 生成预测")

    # 同一提交不能重复创建
    existing = db.query(models.Review).filter(models.Review.commit_id == review.commit_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="该提交已存在审查记录，不能重复创建")

    now = datetime.now()
    new_review = models.Review(
        commit_id=review.commit_id,
        status="待审查",
        handler=review.handler,
        note=review.note,
        risk_score_at_creation=prediction.risk_score,   # ← 任务 5.5
        created_at=now,
        updated_at=now
    )
    db.add(new_review)
    db.commit()
    db.refresh(new_review)
    return new_review

@app.get("/reviews/")
def list_reviews(
    status: Optional[str] = None,
    commit_id: Optional[int] = None,
    repo_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    # 使用 join 关联 Commit 和 Repository 表，方便按 repo_id 过滤
    query = db.query(models.Review).join(models.Commit, models.Review.commit_id == models.Commit.id)
    
    if status:
        query = query.filter(models.Review.status == status)
    if commit_id:
        query = query.filter(models.Review.commit_id == commit_id)
    if repo_id:
        query = query.filter(models.Commit.repository_id == repo_id)
        
    return query.all()

@app.put("/reviews/{review_id}")
def update_review(review_id: int, review: ReviewUpdate, db: Session = Depends(get_db)):
    db_review = db.query(models.Review).filter(models.Review.id == review_id).first()
    if db_review is None:
        raise HTTPException(status_code=404, detail="审查记录不存在")

    # 校验状态流转是否合法
    allowed = ALLOWED_TRANSITIONS.get(db_review.status, [])
    if review.status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"非法状态流转：'{db_review.status}' 不能变为 '{review.status}'。允许的流转：{allowed}"
        )
    #必须提供合法的审查结论
    if review.status == "已处理":
        valid_conclusions = ["通过", "打回", "需要重构"]
        if review.conclusion not in valid_conclusions:
            raise HTTPException(
                status_code=400, 
                detail=f"转为已处理状态必须提供合法的 conclusion: {valid_conclusions}"
            )
        db_review.conclusion = review.conclusion

    db_review.status = review.status
    if review.handler is not None:
        db_review.handler = review.handler
    if review.note is not None:
        db_review.note = review.note
    db_review.updated_at = datetime.now()
    db.commit()
    db.refresh(db_review)
    return db_review

@app.delete("/reviews/{review_id}")
def delete_review(review_id: int, db: Session = Depends(get_db)):
    db_review = db.query(models.Review).filter(models.Review.id == review_id).first()
    if db_review is None:
        raise HTTPException(status_code=404, detail="审查记录不存在")
    db.delete(db_review)
    db.commit()
    return {"message": "删除成功"}

@app.get("/commits/{commit_id}/diff")
def read_commit_diff(commit_id: int, db: Session = Depends(get_db)):
    commit = db.query(models.Commit).filter(models.Commit.id == commit_id).first()
    if not commit:
        raise HTTPException(status_code=404, detail="提交不存在")
    repo = db.query(models.Repository).filter(models.Repository.id == commit.repository_id).first()
    
    # 调用函数
    diff_text = get_commit_diff(repo.url, commit.hash)
    return {"commit_id": commit_id, "hash": commit.hash, "diff": diff_text}

@app.post("/repos/{repo_id}/batch-predict")
def batch_predict(
    repo_id: int,
    model_id: str = "logistic_regression",
    db: Session = Depends(get_db)
):
    if predictor is None:
        raise HTTPException(status_code=503, detail="模型包未加载，无法执行批量预测")
    if model_id not in predictor.manifest["models"]:
        raise HTTPException(status_code=400, detail=f"未知模型: {model_id}")

    commits = db.query(models.Commit).filter(models.Commit.repository_id == repo_id).all()
    if not commits:
        raise HTTPException(status_code=404, detail=f"找不到 repo_id 为 {repo_id} 的提交记录")

    # 一次性组装全部 records，按模型包上限分批推理，避免逐条调用 + 逐条 commit。
    # 旧实现每条提交都单独调用 predict_batch 并 db.commit() 一次，4398 条需要 100 秒以上，
    # 远超过前端 30 秒的请求超时，导致后端仍在跑、前端却显示"服务未启动"。
    records = []
    for commit in commits:
        records.append({
            "project_id": "course-project",
            "commit_sha": commit.hash.lower(),
            "features": {
                "ns": commit.ns, "nd": commit.nd, "nf": commit.nf,
                "entropy": commit.entropy, "la": commit.la, "ld": commit.ld,
                "lt": commit.lt, "fix": commit.fix, "ndev": commit.ndev,
                "age": commit.age, "nuc": commit.nuc, "exp": commit.exp,
                "rexp": commit.rexp, "sexp": commit.sexp
            }
        })

    batch_size = 1000  # adapter 限制单次 1~1000 条
    scored = {}
    failures = []
    for start in range(0, len(records), batch_size):
        chunk = records[start:start + batch_size]
        request_body = {
            "feature_schema_version": predictor.schema["version"],
            "model_id": model_id,
            "records": chunk
        }
        try:
            response = predictor.predict_batch(request_body)
        except ModelError as e:
            # 整批被拒（如特征契约不符）：逐条记录明确原因，不静默跳过
            print(f"批量推理第 {start // batch_size + 1} 批失败: {e}")
            for commit in commits[start:start + len(chunk)]:
                failures.append({
                    "commit_id": commit.id,
                    "error_code": e.code,
                    "error_message": e.message
                })
            continue
        except Exception as e:
            print(f"批量推理第 {start // batch_size + 1} 批失败: {e}")
            for commit in commits[start:start + len(chunk)]:
                failures.append({
                    "commit_id": commit.id,
                    "error_code": "INFERENCE_FAILED",
                    "error_message": str(e)
                })
            continue
        for offset, record_result in enumerate(response["results"]):
            if record_result["status"] == "success":
                scored[commits[start + offset].id] = record_result["risk_score"]
            else:
                # 单条失败也显式记录原因（error.code / error.message），不再只累加计数
                err = record_result.get("error", {})
                failures.append({
                    "commit_id": commits[start + offset].id,
                    "error_code": err.get("code"),
                    "error_message": err.get("message")
                })

    now = datetime.now()
    new_predictions = []
    for commit_id, risk_score in scored.items():
        if risk_score >= 0.7:
            level = "高"
        elif risk_score >= 0.4:
            level = "中"
        else:
            level = "低"
        new_predictions.append(models.Prediction(
            commit_id=commit_id, risk_score=risk_score, level=level,
            model_id=model_id, explanation_available=0, predicted_at=now
        ))

    # 用子查询批量删除旧预测，避免 SQLite 参数数量上限；整批只提交一次事务。
    db.query(models.Prediction).filter(
        models.Prediction.commit_id.in_(
            db.query(models.Commit.id).filter(models.Commit.repository_id == repo_id)
        )
    ).delete(synchronize_session=False)
    db.add_all(new_predictions)
    db.commit()

    results = [
        {"commit_id": cid, "risk_score": score,
         "level": "高" if score >= 0.7 else ("中" if score >= 0.4 else "低"),
         "model_id": model_id}
        for cid, score in scored.items()
    ]
    results.sort(key=lambda r: r["risk_score"], reverse=True)

    message = f"成功批量预测 {len(results)} 条记录 (使用模型: {model_id})"
    if failures:
        message += f"，{len(failures)} 条因特征不合规被模型拒绝"
    body = {
        "message": message,
        "model_id": model_id,
        "total": len(commits),
        "successful": len(results),
        "failed": len(failures),
        "data": results
    }
    if failures:
        body["failures"] = failures[:50]
    return body

class DatasetGenerateRequest(BaseModel):
    repo_id: int
    dataset_name: Optional[str] = "default_dataset"

class ModelTrainRequest(BaseModel):
    dataset_id: str
    model_type: Optional[str] = "logistic_regression"
    train_ratio: float = 0.7
    val_ratio: float = 0.15
    test_ratio: float = 0.15

# 数据集生成与「数据集训练」入口尚未接入真实实现，直接返回 501，
# 避免任何调用方拿到模拟/占位数据并误当成后端检测结果。
# 真实训练链路为 /models/train-upload（调用真实训练引擎并产出真实指标）。

# 接口：生成数据集（未实现，不返回模拟数据）
@app.post("/datasets/generate")
def generate_dataset(request: DatasetGenerateRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    raise HTTPException(
        status_code=501,
        detail="数据集生成（SZZ 标注与 14 维特征提取）尚未实现，不提供模拟数据；真实训练请使用 /models/train-upload"
    )

# 接口：触发模型训练（未实现，不返回模拟指标）
@app.post("/models/train")
def train_model(request: ModelTrainRequest, background_tasks: BackgroundTasks):
    raise HTTPException(
        status_code=501,
        detail="数据集训练入口尚未接入真实训练引擎，不返回模拟指标；请使用 /models/train-upload"
    )

# ========== 用户自定义训练链路 ==========
UPLOAD_DIR = "./user_uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.post("/models/train-upload")
async def train_with_uploaded_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    model_ids: str = Form("logistic_regression")
):
    # 1. 检查文件格式
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="只支持 CSV 格式的文件")

    # 2. 解析并校验所选模型，只允许训练引擎注册表中的 8 个算法
    selected = list(dict.fromkeys(m.strip() for m in model_ids.split(',') if m.strip()))
    invalid = [m for m in selected if m not in REGISTRY]
    if not selected or invalid:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的模型: {', '.join(invalid) if invalid else '未选择模型'}；可选: {', '.join(REGISTRY)}"
        )

    import uuid
    task_id = str(uuid.uuid4())

    # 2. 保存文件到安全目录
    safe_filename = f"{task_id}_{file.filename}"
    file_location = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_location, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # 3. 生成任务 ID 和独立输出目录
    output_dir = os.path.join(UPLOAD_DIR, f"run_{task_id}")
    
    # 4. 👇 丢入后台异步执行真实的训练函数
    task_status_db[task_id] = {"status": "pending", "message": "文件已接收，正在排队"}
    background_tasks.add_task(run_user_training, file_location, output_dir, task_id, selected)
    
    return {
        "task_id": task_id,
        "models": selected,
        "message": "文件已成功上传，正在后台进行数据校验和模型训练，请通过 /tasks/{task_id} 查询进度"
    }

def run_user_training(csv_path: str, output_dir: str, task_id: str, model_ids: list = None):
    model_ids = model_ids or ["logistic_regression"]
    task_status_db[task_id] = {"status": "processing", "message": "正在校验数据并训练模型..."}
    try:
        # 真实调用组长的训练引擎，训练用户勾选的全部模型
        train_dataset(
            csv_path, output_dir,
            dataset_version="user-custom-v1", feature_schema_version="team-kamei14-v1",
            models=tuple(model_ids), mode="per_project"
        )
        
        # 👇 训练完成后，去读取真实的评估指标和模型信息
        metrics = {}
        model_id = model_ids[0]
        
        metrics_path = os.path.join(output_dir, "metrics.json")
        if os.path.exists(metrics_path):
            with open(metrics_path, "r", encoding="utf-8") as f:
                metrics = json.load(f)
                
        # 从真实训练产物 manifest.json 读取默认模型，与产物保持一致
        manifest_path = os.path.join(output_dir, "manifest.json")
        if os.path.exists(manifest_path):
            with open(manifest_path, "r", encoding="utf-8") as f:
                model_id = json.load(f).get("default_model") or model_id

        # 把真实数据回填给前端
        task_status_db[task_id] = {
            "status": "success", 
            "message": f"模型训练完成（{len(model_ids)} 个模型）",
            "model_id": model_id,
            "models": model_ids,
            "metrics": metrics,  # 👈 前端可以直接拿这个画图表
            "output_dir": output_dir
        }
    except Exception as e:
        task_status_db[task_id] = {"status": "failed", "message": f"训练异常: {str(e)}"}

@app.get("/models/")
def list_trained_models():
    models_list = []
    if os.path.exists(UPLOAD_DIR):
        for folder in os.listdir(UPLOAD_DIR):
            if folder.startswith("run_"):
                run_path = os.path.join(UPLOAD_DIR, folder, "run.json")
                metrics_path = os.path.join(UPLOAD_DIR, folder, "metrics.json")
                
                if os.path.exists(run_path):
                    model_info = {"run_id": folder.replace("run_", "")}
                    with open(run_path, "r", encoding="utf-8") as f:
                        model_info.update(json.load(f))
                    if os.path.exists(metrics_path):
                        with open(metrics_path, "r", encoding="utf-8") as f:
                            model_info["metrics"] = json.load(f)
                    models_list.append(model_info)
    return {"total": len(models_list), "models": models_list}