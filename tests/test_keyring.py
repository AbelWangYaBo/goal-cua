import sys
from goalcua.keys import KeyRing, ReceiptVerifier
from goalcua.anchors import FileAnchor
import pytest


def test_keyring_rotates_and_verifies_old_receipts(tmp_path):
    ring = KeyRing.load_or_create(tmp_path / "keys")
    old = ring.active_key_id
    old_receipt = ring.sign({"goal_id": "g-1"})
    ring.rotate()
    new_receipt = ring.sign({"goal_id": "g-2"})
    verifier = ReceiptVerifier(ring.public_keys())
    assert verifier.verify({"goal_id": "g-1"}, old_receipt)
    assert verifier.verify({"goal_id": "g-2"}, new_receipt)
    assert old != ring.active_key_id


def test_file_anchor_is_tamper_evident(tmp_path):
    anchor = FileAnchor(tmp_path / "anchor.jsonl")
    first = anchor.anchor("a" * 64)
    second = anchor.anchor("b" * 64)
    assert first["sequence"] == 1
    assert second["previous_hash"] == first["hash"]
    assert anchor.verify()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows chmod does not expose POSIX mode bits")
def test_keyring_rejects_world_readable_key(tmp_path):
    ring = KeyRing.load_or_create(tmp_path / "keys")
    key_path = ring.directory / f"{ring.active_key_id}.pem"
    key_path.chmod(0o644)
    with pytest.raises(ValueError):
        KeyRing.load_or_create(ring.directory)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows symlink creation requires admin or developer mode")
def test_keyring_rejects_symlink_manifest(tmp_path):
    root = tmp_path / "keys"
    root.mkdir()
    target = tmp_path / "manifest"
    target.write_text("{}", encoding="utf-8")
    (root / "keyring.json").symlink_to(target)
    with pytest.raises(ValueError):
        KeyRing.load_or_create(root)


def test_keyring_concurrent_rotation_keeps_manifest_valid(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    root = tmp_path / "keys"
    ring = KeyRing.load_or_create(root)
    def rotate_one(_):
        return KeyRing.load_or_create(root).rotate()
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(rotate_one, range(8)))
    loaded = KeyRing.load_or_create(root)
    assert loaded.active_key_id in loaded.keys


def test_keyring_rejects_revoking_active_key(tmp_path):
    ring = KeyRing.load_or_create(tmp_path / "keys")
    with pytest.raises(ValueError):
        ring.revoke(ring.active_key_id)
