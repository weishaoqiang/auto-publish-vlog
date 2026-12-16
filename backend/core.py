"""共享连接配置。写事务先取得 SQLite 写锁，防止并行领取同一任务。"""

import os
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

root = Path(os.getenv("SHIGUANG_HOME", Path(__file__).resolve().parents[1]))
storage = root / "storage"
data = root / "data"
for folder in (data, storage, root / "backups"):
    folder.mkdir(parents=True, exist_ok=True)
engine = create_engine(
    "sqlite:///" + (data / "app.db").as_posix(), connect_args={"timeout": 10}
)


@event.listens_for(engine, "connect")
def configure(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA journal_mode=WAL")


def uid():
    return str(uuid.uuid4())


def now():
    return int(time.time())


class BusinessError(Exception):
    def __init__(self, message, status=422):
        super().__init__(message)
        self.status = status


def require(ok, message, status=422):
    if not ok:
        raise BusinessError(message, status)


@contextmanager
def transaction():
    with Session(engine) as db:
        try:
            with db.begin():
                db.execute(text("BEGIN IMMEDIATE"))
                yield db
        except Exception:
            # 导入多张图片中途失败时，同步清理本次新建的文件。
            for path in db.info.get("createdFiles", []):
                path.unlink(missing_ok=True)
            raise


def rows(db, sql, **args):
    return [dict(row) for row in db.execute(text(sql), args).mappings()]


def one(db, table, id):
    # 表名只由内部模块提供，外部输入均绑定参数。
    found = rows(db, f"SELECT * FROM {table} WHERE id=:id", id=id)
    require(found, "记录不存在", 404)
    return found[0]
