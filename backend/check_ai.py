"""Run against a temporary workspace, without contacting Codex."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch


def run():
    with tempfile.TemporaryDirectory() as folder:
        os.environ["SHIGUANG_HOME"] = folder
        import ai_writer as ai
        import catalog
        import main
        from core import engine, now, transaction
        from migrate import migrate
        from starlette.requests import Request

        with (
            patch.object(ai.model_adapter.shutil, "which", return_value=None),
            patch.dict(os.environ, {"LOCALAPPDATA": folder}),
        ):
            cli = Path(folder) / "OpenAI/Codex/bin/test-version/codex.exe"
            cli.parent.mkdir(parents=True)
            cli.touch()
            assert ai.model_adapter.find_codex() == str(cli)
        migrate()
        with transaction() as db:
            pic = catalog.upload(db, "test.png", catalog.poster("测试"))
            brief = ai.Brief(
                topic="示例",
                business="自助洗车",
                rules="简短",
                images=[pic],
                banned="最低",
            )
            ai.enqueue(db, brief, now(), True)
        result = ai.Result(
            title="洗车", body="从车顶开始", picks=[1], sources=[], review="已检查"
        )
        with patch.object(ai, "compose", return_value=result):
            ai.tick()
            ws = main.workspace()
            assert ws["contents"][0]["state"] == "待审核"
            assert ws["contents"][0]["draft"]["images"] == [pic]
            plan = ws["aiJobs"][0]
            assert plan["daily"] and plan["due"] > now()
            req = Request(
                {"type": "http", "headers": [(b"origin", b"http://127.0.0.1:18763")]}
            )
            main.cancel_ai(plan["id"], req)
            main.create_ai(main.AIRequest(brief=brief), req)
            result.title = "最低"
            ai.tick()
            ws = main.workspace()
            assert ws["aiJobs"][0]["state"] == "失败" and len(ws["contents"]) == 1
            assert ws["aiJobs"][1]["state"] == "已取消"
        engine.dispose()


if __name__ == "__main__":
    run()
