"""保存一致的离线快照。恢复时先解压至隔离目录，校验后切换。"""

import sqlite3
import tempfile
import zipfile
from pathlib import Path

from core import data, require, root, rows, storage, transaction, uid


def backup():
    target = root / "backups" / (uid() + ".zip")
    with tempfile.TemporaryDirectory() as folder, transaction() as db:
        snapshot = Path(folder) / "app.db"
        with (
            sqlite3.connect(data / "app.db") as source,
            sqlite3.connect(snapshot) as dest,
        ):
            source.backup(dest)
        source.close()
        dest.close()
        with zipfile.ZipFile(target, "w") as archive:
            archive.write(snapshot, "app.db")
            for row in rows(
                db,
                "SELECT filename FROM materials UNION SELECT filename FROM clips UNION SELECT thumb FROM clips UNION SELECT filename FROM renders WHERE filename IS NOT NULL UNION SELECT filename FROM tracks",
            ):
                archive.write(storage / row["filename"], "storage/" + row["filename"])
    return target


def restore(path):
    # 仅在服务停止后从本机受信任的备份恢复。
    with tempfile.TemporaryDirectory(dir=root) as folder:
        stage = Path(folder)
        (stage / "storage").mkdir()
        with zipfile.ZipFile(path) as archive:
            require(archive.testzip() is None, "压缩包损坏")
            archive.extract("app.db", stage)
            con = sqlite3.connect(stage / "app.db")
            try:
                require(
                    con.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
                    "数据库损坏",
                )
                require(
                    not con.execute("PRAGMA foreign_key_check").fetchall(), "关联损坏"
                )
                files = "SELECT filename FROM materials"
                if con.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='clips'"
                ).fetchone():
                    files += " UNION SELECT filename FROM clips UNION SELECT thumb FROM clips UNION SELECT filename FROM renders WHERE filename IS NOT NULL"
                if con.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='tracks'"
                ).fetchone():
                    files += " UNION SELECT filename FROM tracks"
                for (name,) in con.execute(files):
                    require(Path(name).name == name, "无效文件名")
                    archive.extract("storage/" + name, stage)
            finally:
                con.close()
        import core

        core.engine.dispose()
        previous = root / "backups" / uid()
        previous.mkdir()
        moved = []
        try:
            for dest in (data, storage):
                dest.rename(previous / dest.name)
                moved.append(dest)
                if dest == data:
                    dest.mkdir()
                    (stage / "app.db").rename(dest / "app.db")
                else:
                    (stage / "storage").rename(dest)
        except Exception:
            for dest in reversed(moved):
                if dest.exists():
                    dest.rename(stage / ("failed-" + dest.name))
                (previous / dest.name).rename(dest)
            raise


if __name__ == "__main__":
    import sys

    restore(sys.argv[1])
