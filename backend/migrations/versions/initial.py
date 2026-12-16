"""V1 仅存储本地单用户所需数据。版本快照内图片按 id 数组排序。"""

from alembic import op

revision = "v1"
down_revision = None


def upgrade():
    for sql in [
        "CREATE TABLE materials(id TEXT PRIMARY KEY,name TEXT,filename TEXT UNIQUE,created INTEGER)",
        "CREATE TABLE catalog(id TEXT PRIMARY KEY,kind TEXT,name TEXT,body TEXT)",
        "CREATE TABLE contents(id TEXT PRIMARY KEY,version INTEGER,state TEXT,updated INTEGER)",
        "CREATE TABLE versions(content TEXT REFERENCES contents,version INTEGER,payload TEXT,PRIMARY KEY(content,version))",
        "CREATE TABLE publications(id TEXT PRIMARY KEY,content TEXT,version INTEGER,due INTEGER,state TEXT,confirmed INTEGER,FOREIGN KEY(content,version) REFERENCES versions(content,version))",
        "CREATE UNIQUE INDEX active ON publications(content) WHERE state IN ('已排期','待发布')",
        "CREATE TABLE schedules(id TEXT PRIMARY KEY,payload TEXT,frequency TEXT,due INTEGER,enabled INTEGER)",
        "CREATE TABLE runs(id TEXT PRIMARY KEY,plan TEXT REFERENCES schedules,due INTEGER,state TEXT,message TEXT,content TEXT,UNIQUE(plan,due))",
        "CREATE TABLE imports(id TEXT PRIMARY KEY)",
    ]:
        op.execute(sql)
