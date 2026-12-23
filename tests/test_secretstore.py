import sys
import types

from goalcua.secretstore import write_secret


def test_windows_dpapi_uses_explicit_none_promptstruct(tmp_path, monkeypatch):
    calls = []

    def protect(*args):
        calls.append(args)
        return b"blob"

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "win32crypt", types.SimpleNamespace(CryptProtectData=protect))
    write_secret(tmp_path / "key.bin", b"secret")
    assert calls[0][4] is None
    assert calls[0][5] == 0
