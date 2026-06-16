from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from .frontmatter import build_frontmatter, parse_frontmatter


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_memory_id() -> str:
    return f"mem_{uuid4().hex}"


@dataclass(frozen=True)
class MemoryNote:
    title: str
    body: str
    memory_type: str
    tags: list[str] = field(default_factory=list)
    source: str = "manual"
    promote_to_long_term: bool = False
    memory_id: str = field(default_factory=new_memory_id)
    created: str = field(default_factory=utc_now)
    updated: str = field(default_factory=utc_now)
    path: Path | None = None

    def to_markdown(self) -> str:
        metadata = {
            "id": self.memory_id,
            "type": self.memory_type,
            "created": self.created,
            "updated": self.updated,
            "source": self.source,
            "tags": self.tags,
            "promote_to_long_term": self.promote_to_long_term,
        }
        return build_frontmatter(metadata, f"# {self.title}\n\n{self.body}".strip())

    @classmethod
    def from_markdown(cls, path: Path, text: str) -> "MemoryNote":
        parsed = parse_frontmatter(text)
        title = _extract_title(parsed.body) or path.stem.replace("-", " ").title()
        body = _strip_title(parsed.body)
        metadata = parsed.metadata
        return cls(
            title=title,
            body=body,
            memory_type=str(metadata.get("type", "Unknown")),
            tags=list(metadata.get("tags", [])),
            source=str(metadata.get("source", "unknown")),
            promote_to_long_term=bool(metadata.get("promote_to_long_term", False)),
            memory_id=str(metadata.get("id", path.stem)),
            created=str(metadata.get("created", "")),
            updated=str(metadata.get("updated", "")),
            path=path,
        )

    def summary(self, max_chars: int = 240) -> str:
        text = " ".join(self.body.split())
        if len(text) <= max_chars:
            return text
        return text[: max_chars - 3].rstrip() + "..."

    def pinecone_metadata(self, root: Path) -> dict[str, Any]:
        source_path = ""
        if self.path:
            source_path = self.path.resolve().relative_to(root.resolve()).as_posix()
        return {
            "memory_id": self.memory_id,
            "source_path": source_path,
            "memory_type": self.memory_type,
            "tags": self.tags,
            "created": self.created,
            "updated": self.updated,
            "summary": self.summary(),
        }


def _extract_title(body: str) -> str | None:
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def _strip_title(body: str) -> str:
    lines = body.splitlines()
    if lines and lines[0].startswith("# "):
        return "\n".join(lines[1:]).strip()
    return body.strip()
