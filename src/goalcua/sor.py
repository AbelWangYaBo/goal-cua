from __future__ import annotations

import hashlib
import errno
import os
import stat
import sqlite3
from pathlib import Path, PurePosixPath
from typing import Any


class FileSystemSoR:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def read(self, relative_path: str) -> dict[str, Any] | None:
        pure = PurePosixPath(relative_path)
        if pure.is_absolute() or ".." in pure.parts:
            raise ValueError("path is outside the system-of-record root")
        if os.name == "nt":  # pragma: no cover - Windows path branch
            target = (self.root / relative_path).resolve()
            if target != self.root and not target.is_relative_to(self.root):
                raise ValueError("path is outside the system-of-record root")
            if not target.exists():
                return None
            if not target.is_file():
                raise ValueError("system-of-record path must be a regular file")
            data = target.read_bytes()
            return {
                "path": str(target),
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "content": data.decode("utf-8", errors="replace"),
            }
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            dir_fd = os.open(self.root, flags | getattr(os, "O_DIRECTORY", 0))
        except FileNotFoundError:
            return None
        except OSError as exc:
            if exc.errno == errno.ELOOP:
                raise ValueError("system-of-record root must not be a symlink") from exc
            raise
        try:
            for part in pure.parts:
                try:
                    next_fd = os.open(part, flags, dir_fd=dir_fd)
                except FileNotFoundError:
                    return None
                except OSError as exc:
                    if exc.errno == errno.ELOOP:
                        raise ValueError("symbolic links are not allowed in SoR paths") from exc
                    raise
                os.close(dir_fd)
                dir_fd = next_fd
            if not stat.S_ISREG(os.fstat(dir_fd).st_mode):
                raise ValueError("system-of-record path must be a regular file")
            with os.fdopen(dir_fd, "rb") as handle:
                dir_fd = -1
                data = handle.read()
        finally:
            if dir_fd >= 0:
                os.close(dir_fd)
        return {
            "path": str(self.root / relative_path),
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "content": data.decode("utf-8", errors="replace"),
        }


class SQLiteSoR:
    def __init__(self, database: str | Path):
        self.database = str(database)

    def read(self, table: str, key: str) -> dict[str, Any] | None:
        if not table.replace("_", "").isalnum():
            raise ValueError("invalid table name")
        uri = Path(self.database).resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        try:
            conn.row_factory = sqlite3.Row
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (key,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


class Reconciler:
    def reconcile(self, expected: dict[str, Any], actual: dict[str, Any] | None) -> str:
        if actual is None:
            return "block"
        return "commit" if actual == expected else "compensate"
