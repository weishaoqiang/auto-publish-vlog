from alembic import op

revision = "v4_studio"
down_revision = "v3_video"


def upgrade():
    op.execute(
        "CREATE TABLE tracks(id TEXT PRIMARY KEY, name TEXT NOT NULL, filename TEXT UNIQUE NOT NULL)"
    )
    op.execute(
        "CREATE TABLE video_templates(id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, settings TEXT NOT NULL)"
    )


def downgrade():
    op.drop_table("video_templates")
    op.drop_table("tracks")
