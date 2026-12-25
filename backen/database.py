import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# 使用 SQLite 数据库；路径按本文件位置固定，不依赖进程启动时的工作目录
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sql_app.db")
SQLALCHEMY_DATABASE_URL = "sqlite:///" + DB_PATH.replace("\\", "/")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()