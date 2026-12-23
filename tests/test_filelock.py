import sys
import types

from goalcua.filelock import exclusive_file_lock


def test_windows_lock_tolerates_concurrent_initialization_write(tmp_path, monkeypatch):
    locked = []

    def deny_write(*args):
        raise PermissionError("locked by another process")

    monkeypatch.setattr("goalcua.filelock.fcntl", None)
    monkeypatch.setattr("goalcua.filelock.os.write", deny_write)
    monkeypatch.setitem(sys.modules, "msvcrt", types.SimpleNamespace(LK_LOCK=1, LK_UNLCK=0, locking=lambda fd, mode, size: locked.append((fd, mode, size))))
    (tmp_path / "test.lock").write_bytes(b"")
    with exclusive_file_lock(tmp_path / "test.lock"):
        pass
    assert [item[1] for item in locked] == [1, 0]
