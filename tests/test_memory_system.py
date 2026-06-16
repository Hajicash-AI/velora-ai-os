from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from velora_memory.cli import main
from velora_memory.dream import DreamConsolidator
from velora_memory.long_term import QueueMemoryStore
from velora_memory.models import MemoryNote
from velora_memory.paths import MemoryPaths
from velora_memory.research import NotebookLMClient, resolve_nlm_command
from velora_memory.settings import load_env_local
from velora_memory.status import collect_status
from velora_memory.vault import VaultStore


class MemorySystemTests(unittest.TestCase):
    def test_status_reports_missing_env_without_failing_scaffold(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = MemoryPaths(root)
            for directory in paths.required_dirs:
                directory.mkdir(parents=True, exist_ok=True)
            for file_path in paths.required_files:
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text("# test\n", encoding="utf-8")

            with patch.dict(os.environ, {}, clear=True):
                report = collect_status(paths)

            self.assertTrue(report.ok)
            self.assertIn("PINECONE_API_KEY", report.missing_env)
            self.assertIn("PINECONE_INDEX_NAME", report.missing_env)

    def test_load_env_local_sets_pinecone_index_without_overriding_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env.local").write_text(
                "PINECONE_API_KEY=from-file\n"
                "PINECONE_INDEX_NAME=velora-memory\n",
                encoding="utf-8",
            )

            with patch.dict(os.environ, {"PINECONE_API_KEY": "from-env"}, clear=True):
                loaded = load_env_local(root)

                self.assertTrue(loaded)
                self.assertEqual(os.environ["PINECONE_API_KEY"], "from-env")
                self.assertEqual(os.environ["PINECONE_INDEX_NAME"], "velora-memory")

    def test_add_note_creates_frontmatter_note(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = MemoryPaths(root)
            note = MemoryNote(
                title="Launch Plan",
                body="Draft the launch checklist.",
                memory_type="Projects",
                tags=["velora", "planning"],
                promote_to_long_term=True,
            )

            target = VaultStore(paths).add_note(note)
            text = target.read_text(encoding="utf-8")

            self.assertEqual(target.parent.name, "Projects")
            self.assertIn("promote_to_long_term: true", text)
            self.assertIn("tags: [velora, planning]", text)
            self.assertIn("# Launch Plan", text)

    def test_dream_dry_run_promotes_without_mutating(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = MemoryPaths(root)
            note = MemoryNote(
                title="Durable Fact",
                body="Velora uses markdown as source of truth.",
                memory_type="Projects",
                tags=["architecture"],
                promote_to_long_term=True,
            )
            target = VaultStore(paths).add_note(note)

            result = DreamConsolidator(paths, QueueMemoryStore(paths)).run(dry_run=True)

            self.assertEqual(len(result.promotions), 1)
            self.assertTrue(target.exists())
            self.assertFalse(paths.long_term_queue_dir.exists())

    def test_dream_dry_run_does_not_connect_to_long_term_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = MemoryPaths(Path(tmp))
            note = MemoryNote(
                title="Dry Run Fact",
                body="Dry run should avoid Pinecone.",
                memory_type="Projects",
                promote_to_long_term=True,
            )
            VaultStore(paths).add_note(note)

            with patch("velora_memory.dream.get_long_term_store") as store_factory:
                result = DreamConsolidator(paths).run(dry_run=True)

            store_factory.assert_not_called()
            self.assertEqual(len(result.promotions), 1)

    def test_dream_without_promotions_does_not_connect_to_long_term_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = MemoryPaths(Path(tmp))

            with patch("velora_memory.dream.get_long_term_store") as store_factory:
                result = DreamConsolidator(paths).run(dry_run=False)

            store_factory.assert_not_called()
            self.assertEqual(len(result.promotions), 0)

    def test_dream_reviews_memory_md_promotions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = MemoryPaths(root)
            paths.memory_file.write_text(
                "# Short-Term\n\n"
                "```memory\n"
                "promote_to_long_term: true\n"
                "tags: [architecture]\n"
                "summary: Velora uses memory.md for short-term memory.\n"
                "```\n",
                encoding="utf-8",
            )

            result = DreamConsolidator(paths, QueueMemoryStore(paths)).run(dry_run=True)

            self.assertEqual(len(result.promotions), 1)
            self.assertEqual(result.promotions[0].source, "memory.md")

    def test_dream_queues_promoted_note(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = MemoryPaths(root)
            note = MemoryNote(
                title="Durable Fact",
                body="Velora uses Pinecone for long-term memory.",
                memory_type="Projects",
                promote_to_long_term=True,
            )
            VaultStore(paths).add_note(note)

            result = DreamConsolidator(paths, QueueMemoryStore(paths)).run(dry_run=False)

            self.assertEqual(len(result.queued_or_upserted), 1)
            self.assertEqual(len(list(paths.long_term_queue_dir.glob("*.json"))), 1)

    def test_notebooklm_sync_handles_missing_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = MemoryPaths(Path(tmp))
            with patch.dict(os.environ, {}, clear=True), patch(
                "velora_memory.research.shutil.which", return_value=None
            ), patch("velora_memory.research._common_nlm_paths", return_value=[]):
                result = NotebookLMClient(paths).sync()

            self.assertFalse(result.available)
            self.assertIn("notebooklm-mcp-cli", result.output)
            self.assertTrue((paths.research_dir / "sync_log.md").exists())

    def test_resolve_nlm_command_uses_configured_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            nlm_path = Path(tmp) / "nlm.exe"
            nlm_path.write_text("placeholder", encoding="utf-8")

            with patch.dict(os.environ, {"NOTEBOOKLM_NLM_PATH": str(nlm_path)}, clear=True):
                self.assertEqual(resolve_nlm_command(), str(nlm_path))

    def test_cli_note_add_and_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            add_code = main(
                [
                    "--root",
                    str(root),
                    "note",
                    "add",
                    "--type",
                    "Projects",
                    "--title",
                    "CLI Note",
                    "--body",
                    "Searchable body text.",
                    "--tags",
                    "cli,test",
                ]
            )
            search_code = main(["--root", str(root), "search", "searchable"])

            self.assertEqual(add_code, 0)
            self.assertEqual(search_code, 0)


if __name__ == "__main__":
    unittest.main()
