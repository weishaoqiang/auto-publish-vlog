from alembic import context
from core import engine

with engine.begin() as connection:
    context.configure(connection=connection)
    context.run_migrations()
