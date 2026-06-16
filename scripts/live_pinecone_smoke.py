"""Live Pinecone smoke test.

This script skips itself unless PINECONE_API_KEY and PINECONE_INDEX_NAME are set.
It does not create or delete Pinecone indexes.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from velora_memory.long_term import PineconeConfig, PineconeMemoryStore
from velora_memory.settings import load_env_local


def main() -> int:
    load_env_local(ROOT)
    missing = PineconeConfig.from_env(ROOT).missing()
    if missing:
        print(f"SKIP: missing {', '.join(missing)}.")
        return 0

    store = PineconeMemoryStore.from_env(ROOT)
    print(
        "OK: connected to Pinecone "
        f"index '{store.index_name}' namespace '{store.namespace}' "
        f"with {store._dimensions} dimensions."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
