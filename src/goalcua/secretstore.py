from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

DPAPI_HEADER = b"GOALCUA_DPAPI\x00"


def write_secret(path: str | Path, data: bytes) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    stored = data
    if sys.platform == "win32":  # pragma: no cover - Windows DPAPI
        import win32crypt

        stored = DPAPI_HEADER + win32crypt.CryptProtectData(data, "GoalCUA", None, None, None, 0)
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(stored)


def read_secret(path: str | Path) -> bytes:
    data = Path(path).read_bytes()
    if sys.platform == "win32":  # pragma: no cover - Windows DPAPI
        import win32crypt

        if not data.startswith(DPAPI_HEADER):
            return data
        return win32crypt.CryptUnprotectData(data[len(DPAPI_HEADER):], None, None, None, None, 0)[0]
    return data


def validate_secret_file(path: str | Path) -> None:
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("secret key must be a regular file")
    if sys.platform != "win32" and stat.S_IMODE(target.stat().st_mode) & 0o077:
        raise ValueError("secret key permissions must be owner-only")
    if sys.platform == "win32":  # pragma: no cover - Windows DPAPI
        if target.read_bytes().startswith(DPAPI_HEADER):
            try:
                read_secret(target)
            except Exception as exc:
                raise ValueError("secret key is not a valid DPAPI blob") from exc
