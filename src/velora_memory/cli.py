from __future__ import annotations

import argparse
from pathlib import Path

from .dream import DreamConsolidator
from .long_term import get_long_term_store
from .models import MemoryNote
from .paths import get_paths
from .research import NotebookLMClient
from .status import collect_status
from .vault import VAULT_CATEGORIES, VaultStore


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="memory", description="Velora memory CLI")
    parser.add_argument("--root", type=Path, default=None, help="Project root. Defaults to current repo.")
    subparsers = parser.add_subparsers(required=True)

    status_parser = subparsers.add_parser("status", help="Check memory scaffold status.")
    status_parser.set_defaults(func=cmd_status)

    note_parser = subparsers.add_parser("note", help="Manage vault notes.")
    note_subparsers = note_parser.add_subparsers(required=True)
    add_parser = note_subparsers.add_parser("add", help="Add an Obsidian-style vault note.")
    add_parser.add_argument("--type", choices=VAULT_CATEGORIES, default="Projects")
    add_parser.add_argument("--title", required=True)
    add_parser.add_argument("--body", required=True)
    add_parser.add_argument("--source", default="manual")
    add_parser.add_argument("--tags", default="", help="Comma-separated tags.")
    add_parser.add_argument("--promote", action="store_true", help="Mark for long-term promotion.")
    add_parser.set_defaults(func=cmd_note_add)

    search_parser = subparsers.add_parser("search", help="Search vault notes and queued long-term memory.")
    search_parser.add_argument("query")
    search_parser.add_argument("--top-k", type=int, default=5)
    search_parser.set_defaults(func=cmd_search)

    dream_parser = subparsers.add_parser("dream", help="Consolidate durable markdown memory.")
    dream_parser.add_argument("--dry-run", action="store_true")
    dream_parser.set_defaults(func=cmd_dream)

    notebooklm_parser = subparsers.add_parser("notebooklm", help="NotebookLM integration commands.")
    notebooklm_subparsers = notebooklm_parser.add_subparsers(required=True)
    sync_parser = notebooklm_subparsers.add_parser("sync", help="Sync NotebookLM status into research memory.")
    sync_parser.set_defaults(func=cmd_notebooklm_sync)

    return parser


def cmd_status(args: argparse.Namespace) -> int:
    paths = get_paths(args.root)
    report = collect_status(paths)
    print("Velora memory status")
    print(f"Root: {paths.root}")
    print(f"Scaffold: {'ok' if report.ok else 'incomplete'}")
    print(f".env.local: {'present' if report.env_local_present else 'missing'}")
    if report.missing_dirs:
        print("Missing directories:")
        for item in report.missing_dirs:
            print(f"- {item}")
    if report.missing_files:
        print("Missing files:")
        for item in report.missing_files:
            print(f"- {item}")
    if report.missing_env:
        print("Missing Pinecone env:")
        for item in report.missing_env:
            print(f"- {item}")
    print(f"NotebookLM CLI: {'available' if report.nlm_available else 'not found'}")
    return 0 if report.ok else 1


def cmd_note_add(args: argparse.Namespace) -> int:
    paths = get_paths(args.root)
    tags = [tag.strip() for tag in args.tags.split(",") if tag.strip()]
    note = MemoryNote(
        title=args.title,
        body=args.body,
        memory_type=args.type,
        tags=tags,
        source=args.source,
        promote_to_long_term=args.promote,
    )
    target = VaultStore(paths).add_note(note)
    print(f"Added note: {target.relative_to(paths.root)}")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    paths = get_paths(args.root)
    vault_matches = VaultStore(paths).search(args.query)
    long_term_matches = get_long_term_store(paths).search(args.query, args.top_k)
    if not vault_matches and not long_term_matches:
        print("No matches found.")
        return 0
    for note in vault_matches[: args.top_k]:
        path = note.path.relative_to(paths.root) if note.path else "(unknown)"
        print(f"[vault] {note.title} - {path}")
        if note.summary():
            print(f"  {note.summary()}")
    for match in long_term_matches[: args.top_k]:
        metadata = match.get("metadata", {})
        print(f"[long-term] {match.get('id')} - {metadata.get('source_path', '')}")
        if metadata.get("summary"):
            print(f"  {metadata['summary']}")
    return 0


def cmd_dream(args: argparse.Namespace) -> int:
    paths = get_paths(args.root)
    result = DreamConsolidator(paths).run(dry_run=args.dry_run)
    mode = "dry run" if args.dry_run else "executed"
    print(f"Dream {mode}")
    print(f"Promotion candidates: {len(result.promotions)}")
    for note in result.promotions:
        path = note.path.relative_to(paths.root) if note.path else "(unknown)"
        print(f"- {note.title} ({path})")
    print(f"Archive candidates: {len(result.archives)}")
    for path in result.archives:
        print(f"- {path.relative_to(paths.root)}")
    if result.queued_or_upserted:
        print("Queued or upserted:")
        for memory_id in result.queued_or_upserted:
            print(f"- {memory_id}")
    return 0


def cmd_notebooklm_sync(args: argparse.Namespace) -> int:
    paths = get_paths(args.root)
    result = NotebookLMClient(paths).sync()
    print(result.output)
    return result.returncode or 0


if __name__ == "__main__":
    raise SystemExit(main())
