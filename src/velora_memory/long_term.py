from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .models import MemoryNote, utc_now
from .paths import MemoryPaths, get_paths
from .settings import load_env_local


class LongTermStore(Protocol):
    def upsert_note(self, note: MemoryNote, root: Path) -> str:
        ...

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        ...

    def delete(self, memory_id: str) -> None:
        ...


@dataclass(frozen=True)
class PineconeConfig:
    api_key: str | None
    index_name: str | None
    namespace: str = "velora-memory"

    @classmethod
    def from_env(cls, root: Path | None = None) -> "PineconeConfig":
        load_env_local(root)
        return cls(
            api_key=os.getenv("PINECONE_API_KEY"),
            index_name=os.getenv("PINECONE_INDEX_NAME"),
            namespace=os.getenv("PINECONE_NAMESPACE", "velora-memory"),
        )

    def missing(self) -> list[str]:
        missing: list[str] = []
        if not self.api_key:
            missing.append("PINECONE_API_KEY")
        if not self.index_name:
            missing.append("PINECONE_INDEX_NAME")
        return missing


class PineconeMemoryStore:
    def __init__(self, api_key: str, index_name: str, namespace: str = "velora-memory") -> None:
        self.api_key = api_key
        self.index_name = index_name
        self.namespace = namespace
        try:
            from pinecone import Pinecone
        except ImportError as exc:
            raise RuntimeError(
                "The Pinecone SDK is not installed. Run: uv sync --extra long-term"
            ) from exc
        self._client = Pinecone(api_key=api_key)
        self._index = self._client.Index(index_name)
        self._dimensions = self._resolve_dimensions()

    @classmethod
    def from_env(cls, root: Path | None = None) -> "PineconeMemoryStore":
        config = PineconeConfig.from_env(root)
        missing = config.missing()
        if missing:
            raise RuntimeError(f"Missing Pinecone environment variables: {', '.join(missing)}")
        return cls(config.api_key or "", config.index_name or "", config.namespace)

    def upsert_note(self, note: MemoryNote, root: Path) -> str:
        vector_id = note.memory_id
        vector = _text_to_deterministic_vector(note.title + "\n" + note.body, self._dimensions)
        self._index.upsert(
            vectors=[
                {
                    "id": vector_id,
                    "values": vector,
                    "metadata": note.pinecone_metadata(root),
                }
            ],
            namespace=self.namespace,
        )
        return vector_id

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        vector = _text_to_deterministic_vector(query, self._dimensions)
        result = self._index.query(
            vector=vector,
            top_k=top_k,
            include_metadata=True,
            namespace=self.namespace,
        )
        if hasattr(result, "to_dict"):
            return list(result.to_dict().get("matches", []))
        if isinstance(result, dict):
            return list(result.get("matches", []))
        return []

    def delete(self, memory_id: str) -> None:
        self._index.delete(ids=[memory_id], namespace=self.namespace)

    def _resolve_dimensions(self) -> int:
        try:
            description = self._client.describe_index(self.index_name)
            if hasattr(description, "to_dict"):
                dimension = description.to_dict().get("dimension")
            elif isinstance(description, dict):
                dimension = description.get("dimension")
            else:
                dimension = getattr(description, "dimension", None)
            if dimension:
                return int(dimension)
        except Exception:
            pass
        return int(os.getenv("PINECONE_VECTOR_DIMENSIONS", "384"))


class QueueMemoryStore:
    def __init__(self, paths: MemoryPaths | None = None) -> None:
        self.paths = paths or get_paths()

    def upsert_note(self, note: MemoryNote, root: Path) -> str:
        self.paths.long_term_queue_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "queued_at": utc_now(),
            "id": note.memory_id,
            "title": note.title,
            "body": note.body,
            "metadata": note.pinecone_metadata(root),
        }
        target = self.paths.long_term_queue_dir / f"{note.memory_id}.json"
        target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return note.memory_id

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        if not self.paths.long_term_queue_dir.exists():
            return []
        matches: list[dict[str, Any]] = []
        query_lower = query.lower()
        for path in sorted(self.paths.long_term_queue_dir.glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            haystack = f"{payload.get('title', '')}\n{payload.get('body', '')}".lower()
            if query_lower in haystack:
                matches.append({"id": payload.get("id"), "metadata": payload.get("metadata", {})})
        return matches[:top_k]

    def delete(self, memory_id: str) -> None:
        target = self.paths.long_term_queue_dir / f"{memory_id}.json"
        if target.exists():
            target.unlink()


def get_long_term_store(paths: MemoryPaths | None = None) -> LongTermStore:
    paths = paths or get_paths()
    config = PineconeConfig.from_env(paths.root)
    if config.missing():
        return QueueMemoryStore(paths)
    try:
        return PineconeMemoryStore.from_env(paths.root)
    except RuntimeError:
        return QueueMemoryStore(paths)


def _text_to_deterministic_vector(text: str, dimensions: int = 384) -> list[float]:
    """Small deterministic placeholder embedding until a model-backed embedder is added."""
    values: list[float] = []
    seed = text.encode("utf-8")
    counter = 0
    while len(values) < dimensions:
        digest = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        for byte in digest:
            values.append((byte / 127.5) - 1.0)
            if len(values) == dimensions:
                break
        counter += 1
    return values
