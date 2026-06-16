from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .models import utc_now
from .paths import MemoryPaths, get_paths
from .settings import load_env_local


@dataclass(frozen=True)
class NotebookLMSyncResult:
    available: bool
    command: str
    returncode: int | None
    output: str


class NotebookLMClient:
    def __init__(self, paths: MemoryPaths | None = None) -> None:
        self.paths = paths or get_paths()
        load_env_local(self.paths.root)
        self.profile = os.getenv("NOTEBOOKLM_PROFILE", "default")

    def sync(self) -> NotebookLMSyncResult:
        command = resolve_nlm_command()
        if command is None:
            result = NotebookLMSyncResult(
                available=False,
                command="nlm notebook list",
                returncode=None,
                output=(
                    "NotebookLM CLI is not available. Install with "
                    "`uv tool install notebooklm-mcp-cli` or set NOTEBOOKLM_NLM_PATH."
                ),
            )
            self._write_sync_log(result)
            return result

        completed = subprocess.run(
            [command, "notebook", "list"],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        output = (completed.stdout + completed.stderr).strip()
        result = NotebookLMSyncResult(
            available=True,
            command=f"{command} notebook list",
            returncode=completed.returncode,
            output=output,
        )
        self._write_sync_log(result)
        return result

    def _write_sync_log(self, result: NotebookLMSyncResult) -> None:
        self.paths.research_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.paths.research_dir / "sync_log.md"
        log_entry = (
            f"\n## {utc_now()}\n\n"
            f"- Profile: `{self.profile}`\n"
            f"- Command: `{result.command}`\n"
            f"- Available: `{result.available}`\n"
            f"- Return code: `{result.returncode}`\n\n"
            "```text\n"
            f"{result.output}\n"
            "```\n"
        )
        existing = log_path.read_text(encoding="utf-8") if log_path.exists() else "# NotebookLM Sync Log\n"
        log_path.write_text(existing.rstrip() + "\n" + log_entry, encoding="utf-8")


def resolve_nlm_command() -> str | None:
    configured = os.getenv("NOTEBOOKLM_NLM_PATH", "").strip()
    if configured:
        configured_path = Path(configured)
        if configured_path.exists():
            return str(configured_path)

    discovered = shutil.which("nlm")
    if discovered:
        return discovered

    for candidate in _common_nlm_paths():
        if candidate.exists():
            return str(candidate)
    return None


def _common_nlm_paths() -> list[Path]:
    try:
        home = Path.home()
    except RuntimeError:
        configured_home = os.getenv("USERPROFILE") or os.getenv("HOME")
        if not configured_home:
            return []
        home = Path(configured_home)
    return [
        home / ".local" / "bin" / "nlm.exe",
        home / ".local" / "bin" / "nlm.cmd",
        home / "AppData" / "Roaming" / "Python" / "Python312" / "Scripts" / "nlm.exe",
        home / "AppData" / "Roaming" / "Python" / "Python312" / "Scripts" / "nlm.cmd",
    ]
