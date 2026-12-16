"""Structured generation adapter. Only local Codex is enabled."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol, TypeVar

from core import BusinessError
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class Generator(Protocol):
    def generate(
        self, prompt: str, paths: list[Path], web: bool, output: type[T]
    ) -> T: ...


def find_codex():
    # Explorer-launched workers may not inherit the desktop app's PATH.
    cli = shutil.which("codex.exe") or shutil.which("codex")
    if cli:
        return cli
    local = os.getenv("LOCALAPPDATA")
    if local:
        folder = Path(local) / "OpenAI" / "Codex" / "bin"
        candidates = [folder / "codex.exe", *folder.glob("*/codex.exe")]
        installed = [path for path in candidates if path.is_file()]
        if installed:
            return str(max(installed, key=lambda path: path.stat().st_mtime))
    raise BusinessError("未找到 Codex 可执行文件，请检查本机安装目录或 PATH。")


class Codex:
    def generate(self, prompt: str, paths: list[Path], web: bool, output: type[T]) -> T:
        cli = find_codex()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            schema = output.model_json_schema()
            if "Source" in schema.get("$defs", {}):
                schema["$defs"]["Source"]["properties"]["url"] = {"type": "string"}
            (folder / "schema.json").write_text(json.dumps(schema), encoding="utf8")
            args = [
                cli,
                "exec",
                "--ignore-user-config",
                "--ephemeral",
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "-c",
                "features.shell_tool=false",
                "-c",
                'web_search="' + ("live" if web else "disabled") + '"',
                "--output-schema",
                "schema.json",
                "-o",
                "result.json",
            ]
            for path in paths:
                args.extend(["--image", str(path.resolve())])
            run = subprocess.run(
                [*args, "-"],
                check=False,
                cwd=folder,
                input=prompt.encode(),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=300,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if run.returncode:
                error = run.stderr.decode(errors="replace").lower()
                if "login" in error or "401" in error:
                    raise BusinessError("请在本机登录 Codex CLI 后重试。")
                if "usage limit" in error or "quota" in error:
                    raise BusinessError("Codex 额度不足，请稍后重试。")
                raise BusinessError("Codex 调用失败，请检查网络、账号及命令行版本。")
            return output.model_validate_json((folder / "result.json").read_bytes())


provider: Generator = Codex()
