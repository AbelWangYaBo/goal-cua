import json
import os
import sys

import pytest

from goalcua.receipts import ReceiptSigner


def test_receipt_sign_and_verify(tmp_path):
    signer = ReceiptSigner.generate()
    payload = {"goal_id": "g-1", "status": "succeeded"}
    receipt = signer.sign(payload)
    assert signer.verify(payload, receipt) is True
    assert signer.verify({"goal_id": "g-2"}, receipt) is False


def test_receipt_key_roundtrip(tmp_path):
    path = tmp_path / "receipt_key.pem"
    signer = ReceiptSigner.load_or_create(path)
    loaded = ReceiptSigner.load_or_create(path)
    receipt = signer.sign({"x": 1})
    assert loaded.verify({"x": 1}, receipt)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows symlink creation requires admin or developer mode")
def test_receipt_rejects_symlink_key(tmp_path):
    target = tmp_path / "target"
    target.write_bytes(b"secret")
    link = tmp_path / "key.pem"
    link.symlink_to(target)
    with pytest.raises(ValueError):
        ReceiptSigner.load_or_create(link)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows chmod does not expose POSIX mode bits")
def test_receipt_rejects_world_readable_key(tmp_path):
    path = tmp_path / "key.pem"
    path.write_bytes(ReceiptSigner.generate().private_key.private_bytes_raw())
    path.chmod(0o644)
    with pytest.raises(ValueError):
        ReceiptSigner.load_or_create(path)
