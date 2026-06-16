from __future__ import annotations

from pathlib import Path

from .frontmatter import parse_key_value_lines
from .models import MemoryNote
from .paths import MemoryPaths, get_paths


class ShortTermMemory:
    def __init__(self, paths: MemoryPaths | None = None) -> None:
        self.paths = paths or get_paths()

    def read(self) -> str:
        return self.paths.memory_file.read_text(encoding="utf-8")

    def append(self, heading: str, body: str) -> None:
        existing = self.read() if self.paths.memory_file.exists() else "# Velora Short-Term Memory\n"
        addition = f"\n\n## {heading.strip()}\n\n{body.strip()}\n"
        self.paths.memory_file.write_text(existing.rstrip() + addition, encoding="utf-8")

    def promotion_blocks(self) -> list[str]:
        if not self.paths.memory_file.exists():
            return []
        text = self.read()
        blocks: list[str] = []
        in_block = False
        current: list[str] = []
        for line in text.splitlines():
            if line.strip() == "```memory":
                in_block = True
                current = []
                continue
            if in_block and line.strip() == "```":
                in_block = False
                block = "\n".join(current).strip()
                if "promote_to_long_term: true" in block:
                    blocks.append(block)
                continue
            if in_block:
                current.append(line)
        return blocks

    def promotion_notes(self) -> list[MemoryNote]:
        notes: list[MemoryNote] = []
        for block in self.promotion_blocks():
            metadata = parse_key_value_lines(block)
            summary = str(metadata.get("summary", "")).strip()
            title = str(metadata.get("title", "")).strip() or _title_from_summary(summary)
            body = summary or block
            tags = metadata.get("tags", [])
            if not isinstance(tags, list):
                tags = [str(tags)]
            notes.append(
                MemoryNote(
                    title=title,
                    body=body,
                    memory_type="Short-Term",
                    tags=[str(tag) for tag in tags],
                    source="memory.md",
                    promote_to_long_term=True,
                    path=self.paths.memory_file,
                )
            )
        return notes


def ensure_memory_file(path: Path) -> None:
    if path.exists():
        return
    path.write_text(
        "# Velora Short-Term Memory\n\n"
        "## Current Goals\n\n"
        "- Capture active working context here.\n\n"
        "## Current Tasks\n\n"
        "- Add near-term tasks here.\n",
        encoding="utf-8",
    )


def _title_from_summary(summary: str) -> str:
    if not summary:
        return "Short-Term Promotion"
    words = summary.split()
    return " ".join(words[:8]).rstrip(".") or "Short-Term Promotion"
