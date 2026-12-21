import pytest

from goalcua.anchors import FileAnchor, HTTPSAnchor


def test_file_anchor_detects_truncation(tmp_path):
    anchor = FileAnchor(tmp_path / "anchor.jsonl")
    anchor.anchor("a" * 64)
    anchor.anchor("b" * 64)
    lines = anchor.path.read_text(encoding="utf-8").splitlines()
    anchor.path.write_text(lines[0] + "\n", encoding="utf-8")
    assert anchor.verify() is False


def test_file_anchor_serializes_concurrent_writers(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    anchor = FileAnchor(tmp_path / "anchor.jsonl")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda i: anchor.anchor(f"{i:064x}"), range(8)))
    assert anchor.verify() is True


def test_https_anchor_requires_https_and_public_host():
    with pytest.raises(ValueError):
        HTTPSAnchor("http://example.com", ["example.com"])
    with pytest.raises(ValueError):
        HTTPSAnchor("https://127.0.0.1", ["127.0.0.1"])
