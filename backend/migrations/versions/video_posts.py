from alembic import op

revision = "v5_video_posts"
down_revision = "v4_studio"


def upgrade():
    op.execute("""CREATE TABLE video_posts(
        id TEXT PRIMARY KEY REFERENCES renders(id),
        version INTEGER NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
        topics TEXT NOT NULL, due INTEGER, published INTEGER, cover BLOB,
        attempted INTEGER)""")


def downgrade():
    op.drop_table("video_posts")
