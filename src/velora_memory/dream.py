from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .long_term import LongTermStore, get_long_term_store
from .models import MemoryNote, utc_now
from .paths import MemoryPaths, get_paths
from .short_term import ShortTermMemory
from .vault import VaultStore


@dataclass(frozen=True)
class DreamPlan:
    promotions: list[MemoryNote] = field(default_factory=list)
    archives: list[Path] = field(default_factory=list)
    queued_or_upserted: list[str] = field(default_factory=list)


class DreamConsolidator:
    def __init__(
        self,
        paths: MemoryPaths | None = None,
        store: LongTermStore | None = None,
    ) -> None:
        self.paths = paths or get_paths()
        self.short_term = ShortTermMemory(self.paths)
        self.vault = VaultStore(self.paths)
        self.store = store

    def plan(self) -> DreamPlan:
        promotions = [
            *self.short_term.promotion_notes(),
            *[note for note in self.vault.iter_notes() if note.promote_to_long_term],
        ]
        stale_paths = self._stale_paths()
        return DreamPlan(promotions=promotions, archives=stale_paths)

    def run(self, dry_run: bool = False) -> DreamPlan:
        plan = self.plan()
        if dry_run:
            return plan

        upserted: list[str] = []
        if plan.promotions:
            store = self.store or get_long_term_store(self.paths)
            for note in plan.promotions:
                upserted.append(store.upsert_note(note, self.paths.root))

        for path in plan.archives:
            self._archive(path)

        return DreamPlan(
            promotions=plan.promotions,
            archives=plan.archives,
            queued_or_upserted=upserted,
        )

    def _stale_paths(self) -> list[Path]:
        stale: list[Path] = []
        for note in self.vault.iter_notes():
            if "stale" in {tag.lower() for tag in note.tags} and note.path:
                stale.append(note.path)
        return stale

    def _archive(self, path: Path) -> Path:
        relative = path.resolve().relative_to(self.paths.vault_dir.resolve())
        dated_archive = self.paths.archive_dir / utc_now()[:10] / relative
        dated_archive.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(dated_archive))
        return dated_archive
