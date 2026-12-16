from pathlib import Path

from alembic import command
from alembic.config import Config


def migrate():
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    command.upgrade(config, "head")


if __name__ == "__main__":
    migrate()
