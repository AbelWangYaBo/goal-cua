from goalcua.sandbox import MacOSSandbox
import pytest


def test_sandbox_profile_default_deny():
    profile = MacOSSandbox().profile(allowed_reads=["/tmp"], allowed_writes=["/tmp/goalcua"])
    assert "(version 1)" in profile
    assert "(deny default)" in profile
    assert "/tmp/goalcua" in profile


def test_sandbox_rejects_relative_or_traversal_paths():
    with pytest.raises(ValueError):
        MacOSSandbox().profile(allowed_reads=["../etc"], allowed_writes=["/tmp/goalcua"])


def test_sandbox_escapes_quotes_in_paths():
    profile = MacOSSandbox().profile(allowed_reads=['/tmp/a"b'], allowed_writes=["/tmp/goalcua"])
    assert 'a\\"b' in profile
