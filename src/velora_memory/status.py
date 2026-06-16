from __future__ import annotations

from dataclasses import dataclass

from .long_term import PineconeConfig
from .paths import MemoryPaths, get_paths
from .research import resolve_nlm_command
from .settings import load_env_local


@dataclass(frozen=True)
class StatusReport:
    missing_dirs: list[str]
    missing_files: list[str]
    missing_env: list[str]
    nlm_available: bool
    env_local_present: bool

    @property
    def ok(self) -> bool:
        return not self.missing_dirs and not self.missing_files


def collect_status(paths: MemoryPaths | None = None) -> StatusReport:
    paths = paths or get_paths()
    env_local_present = load_env_local(paths.root)
    missing_dirs = [
        str(path.relative_to(paths.root))
        for path in paths.required_dirs
        if not path.exists() or not path.is_dir()
    ]
    missing_files = [
        str(path.relative_to(paths.root))
        for path in paths.required_files
        if not path.exists() or not path.is_file()
    ]
    return StatusReport(
        missing_dirs=missing_dirs,
        missing_files=missing_files,
        missing_env=PineconeConfig.from_env(paths.root).missing(),
        nlm_available=resolve_nlm_command() is not None,
        env_local_present=env_local_present,
    )
