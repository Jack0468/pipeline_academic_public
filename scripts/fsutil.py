"""File writes that can't leave a half-written file behind (docs/REFACTOR_PLAN.md, R5).

atomic_write_text writes to a temporary file in the same folder and then replaces the target in one step, so a
crash, Ctrl-C or a full disk leaves either the old file or the new one, never a truncated manifest or calendar state.
The bytes are exactly what Path.write_text would write (same encoding and newline handling).
"""
from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path


def atomic_write_text(path: Path, text: str, encoding: str = "utf-8", newline: str | None = None,
                      tries: int = 5) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline=newline) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(tries):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:          # Windows: the target is open in another program (OneDrive, an editor)
                if attempt == tries - 1:
                    raise
                time.sleep(0.2 * (attempt + 1))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
