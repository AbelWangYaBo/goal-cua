from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None


def _hash_record(record: dict[str, Any], previous_hash: str) -> str:
    payload = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256((previous_hash + payload).encode("utf-8")).hexdigest()


class AuditTrace:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self._lock_fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        if fcntl is not None:
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX)
        else:  # pragma: no cover - Windows fallback
            import msvcrt

            try:
                os.write(self._lock_fd, b"\0")
            except PermissionError:
                # Another process may already hold the lock on this file.
                pass
            os.lseek(self._lock_fd, 0, os.SEEK_SET)
            msvcrt.locking(self._lock_fd, msvcrt.LK_LOCK, 1)
        self.previous_hash = "0" * 64
        if self.path.is_file() and self.path.stat().st_size:
            self.previous_hash = verify_trace(self.path)[-1]["hash"]

    def emit(self, event_type: str, **fields: Any) -> dict[str, Any]:
        record = {"t": round(time.time(), 6), "type": event_type, **fields}
        record["prev_hash"] = self.previous_hash
        record["hash"] = _hash_record({k: v for k, v in record.items() if k != "prev_hash"}, self.previous_hash)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
            os.chmod(self.path, 0o600)
        self.previous_hash = record["hash"]
        return record

    def close(self) -> None:
        if getattr(self, "_lock_fd", None) is None:
            return
        if fcntl is not None:
            fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
        else:  # pragma: no cover - Windows fallback
            import msvcrt

            os.lseek(self._lock_fd, 0, os.SEEK_SET)
            msvcrt.locking(self._lock_fd, msvcrt.LK_UNLCK, 1)
        os.close(self._lock_fd)
        self._lock_fd = None

    def __del__(self):
        self.close()


def verify_trace(path: str | Path) -> list[dict[str, Any]]:
    trace_path = Path(path)
    previous = "0" * 64
    records: list[dict[str, Any]] = []
    for line in trace_path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        expected = _hash_record({k: v for k, v in record.items() if k not in {"hash", "prev_hash"}}, previous)
        if record.get("prev_hash") != previous or record.get("hash") != expected:
            raise ValueError("audit trace hash chain is invalid")
        previous = expected
        records.append(record)
    return records
