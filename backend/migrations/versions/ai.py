from alembic import op

revision = "v2_ai"
down_revision = "v1"


def upgrade():
    op.execute("""CREATE TABLE ai_jobs(
        id TEXT PRIMARY KEY, brief TEXT NOT NULL, due INTEGER NOT NULL,
        state TEXT NOT NULL, message TEXT DEFAULT '', content TEXT REFERENCES contents,
        result TEXT, started INTEGER, daily INTEGER DEFAULT 0)""")
    op.execute("CREATE INDEX ai_due ON ai_jobs(state,due)")


def downgrade():
    op.drop_table("ai_jobs")
