from database import SessionLocal
import models

db = SessionLocal()
repos = db.query(models.Repository).all()
for r in repos:
    print("repo_id=", r.id, "name=", r.name, "project_id=", r.project_id)
db.close()