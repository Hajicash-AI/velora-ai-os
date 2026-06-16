from __future__ import annotations

import os
from pathlib import Path

from .paths import find_project_root


def load_env_local(root: Path | None = None) -> bool:
    env_path = (root or find_project_root()) / ".env.local"
    if not env_path.exists():
        return False

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        os.environ.setdefault(key, _clean_value(value.strip()))
    return True


def _clean_value(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value
