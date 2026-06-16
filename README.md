# Velora Memory

Velora Memory is a markdown-first memory system for Velora AI. It keeps working context readable in git while connecting research and long-term semantic memory to NotebookLM and Pinecone.

## Memory Architecture

The system has four memory layers plus a consolidation loop:

- Short-term memory lives in `memory.md` and tracks active goals, current tasks, working context, promotion candidates, and stale context.
- Mid-term memory lives in the Obsidian-style `vault/` directory for business docs, projects, clients, SOPs, research notes, and meeting notes.
- Research memory lives in `research/NotebookLM/` and stores NotebookLM source manifests, extraction outputs, and sync logs.
- Long-term memory lives in Pinecone for semantic search, cross-project recall, and durable historical knowledge.
- The dream function reviews markdown memory, promotes durable knowledge, archives stale notes, and upserts long-term memory when needed.

Markdown is the source of truth. Pinecone and NotebookLM are integration layers, not replacements for human-readable files.

## NotebookLM Integration

NotebookLM integration uses the `notebooklm-mcp-cli` package, which provides the `nlm` command.

Install and authenticate it on Windows:

```powershell
uv tool install notebooklm-mcp-cli
nlm login
```

If `nlm` is installed but not on PATH, set the executable path in `.env.local`:

```env
NOTEBOOKLM_NLM_PATH=C:\Users\nur30\.local\bin\nlm.exe
NOTEBOOKLM_PROFILE=default
```

Sync NotebookLM research state into the local research layer:

```powershell
uv run memory notebooklm sync
```

The sync command writes to `research/NotebookLM/sync_log.md` and records the command output without storing credentials.

## Pinecone Integration

Pinecone stores long-term semantic memory. The project reads Pinecone settings from `.env.local`, which is ignored by git.

Required variables:

```env
PINECONE_API_KEY=your-api-key
PINECONE_INDEX_NAME=velora-memory
PINECONE_NAMESPACE=velora-memory
```

Optional fallback:

```env
PINECONE_VECTOR_DIMENSIONS=384
```

Install the Pinecone SDK:

```powershell
uv sync --extra long-term
```

Verify the live Pinecone connection:

```powershell
uv run python scripts/live_pinecone_smoke.py
```

The Pinecone adapter lazy-loads the `pinecone` package so markdown-only commands can still run without the long-term dependency installed.

## Dream Function

The dream function is the local consolidation pass:

- Reads `memory.md` promotion blocks and vault notes marked `promote_to_long_term: true`.
- Queues or upserts durable knowledge into Pinecone.
- Archives vault notes tagged `stale`.
- Supports dry runs for safe inspection before mutation.

Run a preview:

```powershell
uv run memory dream --dry-run
```

Run consolidation:

```powershell
uv run memory dream
```

## Project Structure

```text
.
+-- memory.md                         # Short-term working memory
+-- vault/                            # Obsidian-style mid-term memory
|   +-- Business Docs/
|   +-- Projects/
|   +-- Clients/
|   +-- SOPs/
|   +-- Research/
|   +-- Meeting Notes/
+-- research/NotebookLM/              # NotebookLM research memory
|   +-- source_manifest.md
|   +-- extraction_outputs.md
|   +-- sync_log.md
+-- archive/                          # Stale memory archived by dream
+-- scripts/live_pinecone_smoke.py    # Live Pinecone verification
+-- src/velora_memory/                # Memory services and CLI
+-- tests/                            # Unit tests
```

Core service modules:

- `short_term` reads and writes `memory.md`.
- `vault` creates and searches markdown notes with frontmatter.
- `research` resolves and shells out to `nlm`.
- `long_term` wraps Pinecone and local queue fallback behavior.
- `dream` consolidates short-term and mid-term memory into long-term memory.
- `cli` exposes the `memory` command.

## Setup

Install `uv`, then create the local environment:

```powershell
uv python install 3.12
uv sync --extra long-term
```

Check the scaffold:

```powershell
uv run memory status
```

Useful commands:

```powershell
uv run memory note add --type Projects --title "Launch Plan" --body "Draft the next launch checklist." --tags velora,planning --promote
uv run memory search "launch"
uv run memory dream --dry-run
uv run memory notebooklm sync
```

## Security

- Do not commit `.env.local`, `.env`, `.venv`, API keys, cookies, or NotebookLM session artifacts.
- Keep durable memory human-readable in markdown before promoting it to Pinecone.
- Use `memory dream --dry-run` before consolidation when reviewing important project memory.
