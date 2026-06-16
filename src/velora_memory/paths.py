from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


VAULT_CATEGORIES = (
    "Business Docs",
    "Projects",
    "Clients",
    "SOPs",
    "Research",
    "Meeting Notes",
)


@dataclass(frozen=True)
class MemoryPaths:
    root: Path

    @property
    def memory_file(self) -> Path:
        return self.root / "memory.md"

    @property
    def vault_dir(self) -> Path:
        return self.root / "vault"

    @property
    def research_dir(self) -> Path:
        return self.root / "research" / "NotebookLM"

    @property
    def archive_dir(self) -> Path:
        return self.root / "archive"

    @property
    def long_term_queue_dir(self) -> Path:
        return self.root / "long_term_queue"

    @property
    def required_dirs(self) -> tuple[Path, ...]:
        return (
            self.vault_dir,
            *(self.vault_dir / category for category in VAULT_CATEGORIES),
            self.research_dir,
            self.archive_dir,
        )

    @property
    def required_files(self) -> tuple[Path, ...]:
        return (
            self.memory_file,
            self.research_dir / "source_manifest.md",
            self.research_dir / "extraction_outputs.md",
        )


def find_project_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    candidates = [current, *current.parents]
    for candidate in candidates:
        if (candidate / "pyproject.toml").exists() or (candidate / ".git").exists():
            return candidate
    return current


def get_paths(root: Path | None = None) -> MemoryPaths:
    return MemoryPaths((root or find_project_root()).resolve())
