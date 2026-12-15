from database import SessionLocal
import models

db = SessionLocal()
commits = db.query(models.Commit).filter(models.Commit.repository_id == 1).all()

for i, c in enumerate(commits, start=1):
    c.ns = 1
    c.nd = 1
    c.nf = 1
    c.entropy = 0.5
    c.la = 10 + i
    c.ld = 1
    c.lt = 100
    c.fix = 0
    c.ndev = 1
    c.age = 1.0
    c.nuc = 1
    c.exp = 1
    c.rexp = 1.0
    c.sexp = 1

db.commit()
db.close()
print("✅ 已补齐 repo_id=1 的 5 条测试特征")