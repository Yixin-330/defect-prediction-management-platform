import pandas as pd
from sqlalchemy.orm import Session
from database import SessionLocal, engine
import models
from datetime import datetime

# 确保表建好了
models.Base.metadata.create_all(bind=engine)
db = SessionLocal()

# 读取 A 同学的 CSV (注意路径，如果文件不在 backen 下，填绝对路径)
csv_path = "data/feature_dataset_all.csv" 
df = pd.read_csv(csv_path)

# 随便建一个测试仓库
repo = db.query(models.Repository).filter(models.Repository.url == "https://gitee.com/test").first()
if not repo:
    repo = models.Repository(name="demo_repo", url="https://gitee.com/test", cloned_at=datetime.now())
    db.add(repo)
    db.commit()
    db.refresh(repo)

# 遍历 CSV，把数据塞进数据库
count = 0
for index, row in df.iterrows():
    commit = db.query(models.Commit).filter(models.Commit.hash == row['commit_hash']).first()
    if not commit:
        commit = models.Commit(
            hash=row['commit_hash'],
            author=row['author'],
            email="test@test.com",
            message="imported from A",
            date=datetime.fromisoformat(row['commit_time'].replace('Z', '+00:00')),
            repository_id=repo.id,
            # 14维真实特征
            ns=int(row['ns']), nd=int(row['nd']), nf=int(row['nf']),
            entropy=float(row['entropy']), la=int(row['la']), ld=int(row['ld']),
            lt=int(row['lt']), fix=int(row['fix']), ndev=int(row['ndev']),
            age=float(row['age']), nuc=int(row['nuc']), exp=int(row['exp']),
            rexp=float(row['rexp']), sexp=int(row['sexp']),
            is_bug_inducing=int(row['is_bug_inducing'])
        )
        db.add(commit)
        count += 1

db.commit()
db.close()
print(f"✅ 成功导入 {count} 条真实特征数据！")