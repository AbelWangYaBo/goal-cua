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
        assert args[3] is None
        assert args[4] == 0
        return (b"secret", "GoalCUA")

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "win32crypt", types.SimpleNamespace(CryptProtectData=protect, CryptUnprotectData=unprotect))
    path = tmp_path / "key.bin"
    write_secret(path, b"secret")
    assert calls[0][4] is None
    assert calls[0][5] == 0
    assert path.read_bytes().startswith(DPAPI_HEADER)
    assert read_secret(path) == b"secret"
