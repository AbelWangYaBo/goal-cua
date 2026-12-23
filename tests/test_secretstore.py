import sys
import types

from goalcua.secretstore import DPAPI_HEADER, read_secret, write_secret


def test_windows_dpapi_uses_explicit_none_promptstruct(tmp_path, monkeypatch):
    calls = []

    def protect(*args):
        calls.append(args)
        return b"blob"

    def unprotect(data, *args):
        assert data == b"blob"
        assert args[3] == 0
        return ("GoalCUA", b"secret")

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "win32crypt", types.SimpleNamespace(CryptProtectData=protect, CryptUnprotectData=unprotect))
    path = tmp_path / "key.bin"
    write_secret(path, b"secret")
    assert calls[0][4] is None
    assert calls[0][5] == 0
    assert path.read_bytes().startswith(DPAPI_HEADER)
    assert read_secret(path) == b"secret"


def test_windows_reads_legacy_dpapi_blob(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "win32crypt", types.SimpleNamespace(CryptUnprotectData=lambda data, *args: ("GoalCUA", b"secret")))
    path = tmp_path / "legacy.key"
    path.write_bytes((1).to_bytes(4, "little") + b"x" * 64)
    assert read_secret(path) == b"secret"
