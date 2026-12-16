from alembic import op

revision = "v3_video"
down_revision = "v2_ai"


def upgrade():
    op.execute("""CREATE TABLE clips(
        id TEXT PRIMARY KEY,name TEXT NOT NULL,filename TEXT UNIQUE NOT NULL,
        thumb TEXT NOT NULL,duration REAL,width INTEGER,height INTEGER,bytes INTEGER,created INTEGER)""")
    op.execute("""CREATE TABLE renders(
        id TEXT PRIMARY KEY,clip TEXT REFERENCES clips NOT NULL,settings TEXT NOT NULL,
        state TEXT,created INTEGER,filename TEXT,message TEXT DEFAULT '',started INTEGER)""")


def downgrade():
    op.drop_table("renders")
    op.drop_table("clips")
