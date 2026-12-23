import sqlite3
import sys
import types
import pytest

from goalcua.sor import FileSystemSoR, SQLiteSoR, Reconciler


def test_filesystem_sor_reads_hash(tmp_path):
    path = tmp_path / "record.txt"
    path.write_text("hello", encoding="utf-8")
    sor = FileSystemSoR(tmp_path)
    record = sor.read("record.txt")
    assert record["content"] == "hello"
    assert record["sha256"]


def test_filesystem_sor_windows_branch(tmp_path, monkeypatch):
    monkeypatch.setattr("goalcua.sor.os", types.SimpleNamespace(name="nt"))
    (tmp_path / "record.txt").write_text("hello", encoding="utf-8")
    record = FileSystemSoR(tmp_path).read("record.txt")
    assert record["content"] == "hello"


def test_sqlite_sor_reads_record(tmp_path):
    db = tmp_path / "records.db"
    with sqlite3.connect(db) as conn:
        conn.execute("create table records (id text, value text)")
        conn.execute("insert into records values ('a','ok')")
    sor = SQLiteSoR(db)
    assert sor.read("records", "a")["value"] == "ok"


def test_reconciler_commits_when_readback_matches():
    reconciler = Reconciler()
    result = reconciler.reconcile(expected={"status": "saved"}, actual={"status": "saved"})
    assert result == "commit"
    assert reconciler.reconcile(expected={"status": "saved"}, actual=None) == "block"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows symlink creation requires admin or developer mode")
def test_filesystem_sor_rejects_symlink_escape(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")
    (root / "link.txt").symlink_to(outside)
    with pytest.raises(ValueError):
        FileSystemSoR(root).read("link.txt")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows symlink creation requires admin or developer mode")
def test_filesystem_sor_rejects_intermediate_symlink(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    (root / "a").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        FileSystemSoR(root).read("a/secret.txt")
