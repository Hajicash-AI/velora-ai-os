from __future__ import annotations

import re
from pathlib import Path

from .models import MemoryNote
from .paths import VAULT_CATEGORIES, MemoryPaths, get_paths


class VaultStore:
    def __init__(self, paths: MemoryPaths | None = None) -> None:
        self.paths = paths or get_paths()

    def add_note(self, note: MemoryNote) -> Path:
        category = normalize_category(note.memory_type)
        folder = self.paths.vault_dir / category
        folder.mkdir(parents=True, exist_ok=True)
        filename = f"{slugify(note.title)}.md"
        target = unique_path(folder / filename)
        target.write_text(note.to_markdown(), encoding="utf-8")
        return target

    def iter_notes(self) -> list[MemoryNote]:
        notes: list[MemoryNote] = []
        if not self.paths.vault_dir.exists():
            return notes
        for path in sorted(self.paths.vault_dir.rglob("*.md")):
            if path.name.lower() == "readme.md":
                continue
            notes.append(MemoryNote.from_markdown(path, path.read_text(encoding="utf-8")))
        return notes

    def search(self, query: str) -> list[MemoryNote]:
        query_lower = query.lower()
        return [
            note
            for note in self.iter_notes()
            if query_lower in note.title.lower()
            or query_lower in note.body.lower()
            or any(query_lower in tag.lower() for tag in note.tags)
        ]


def normalize_category(value: str) -> str:
    value_lower = value.lower().replace("_", " ").replace("-", " ").strip()
    for category in VAULT_CATEGORIES:
        if value_lower == category.lower():
            return category
    return "Projects"


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "untitled"


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    parent = path.parent
    counter = 2
    while True:
        candidate = parent / f"{stem}-{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1
