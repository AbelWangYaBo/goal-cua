import sys
import pytest

from goalcua.approvals import ApprovalStore
from goalcua.keys import KeyRing


def test_approval_binds_proposal_and_command(tmp_path):
    proposal = tmp_path / "proposal.diff"
    proposal.write_text("--- a/prompts/x.txt\n+++ b/prompts/x.txt\n", encoding="utf-8")
    approval = tmp_path / "approval.json"
    keyring = KeyRing.load_or_create(tmp_path / "keys")
    private_key = tmp_path / "approval_private.pem"
    public_key = tmp_path / "approval_public.pem"
    private_key.write_bytes(keyring.keys[keyring.active_key_id].private_bytes_raw())
    public_key.write_bytes(keyring.keys[keyring.active_key_id].public_key().public_bytes_raw())
    private_key.chmod(0o600)
    public_key.chmod(0o600)
    command = ["python3", "-c", "print('ok')"]
    ApprovalStore.issue(approval, proposal, command, "abel", private_key)
    assert ApprovalStore.verify(approval, proposal, command, public_key)
    assert not ApprovalStore.verify(approval, proposal, ["python3", "-c", "print('evil')"], public_key)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows symlink creation requires admin or developer mode")
def test_approval_rejects_symlink(tmp_path):
    proposal = tmp_path / "proposal.diff"
    proposal.write_text("--- a/prompts/x.txt\n+++ b/prompts/x.txt\n", encoding="utf-8")
    target = tmp_path / "approval.json"
    keyring = KeyRing.load_or_create(tmp_path / "keys")
    private_key = tmp_path / "approval_private.pem"
    private_key.write_bytes(keyring.keys[keyring.active_key_id].private_bytes_raw())
    private_key.chmod(0o600)
    ApprovalStore.issue(target, proposal, ["python3", "-c", "pass"], "abel", private_key)
    link = tmp_path / "link.json"
    link.symlink_to(target)
    with pytest.raises(ValueError):
        ApprovalStore.verify(link, proposal, ["python3", "-c", "pass"], tmp_path / "missing_public.pem")


def test_approval_rejects_untrusted_signature(tmp_path):
    proposal = tmp_path / "proposal.diff"
    proposal.write_text("--- a/prompts/x.txt\n+++ b/prompts/x.txt\n", encoding="utf-8")
    signer = KeyRing.load_or_create(tmp_path / "signer")
    trusted = KeyRing.load_or_create(tmp_path / "trusted")
    private_key = tmp_path / "private.pem"
    public_key = tmp_path / "public.pem"
    trusted_public = tmp_path / "trusted_public.pem"
    private_key.write_bytes(signer.keys[signer.active_key_id].private_bytes_raw())
    public_key.write_bytes(signer.keys[signer.active_key_id].public_key().public_bytes_raw())
    trusted_public.write_bytes(trusted.keys[trusted.active_key_id].public_key().public_bytes_raw())
    private_key.chmod(0o600)
    public_key.chmod(0o600)
    trusted_public.chmod(0o600)
    approval = tmp_path / "approval.json"
    ApprovalStore.issue(approval, proposal, ["python3", "-c", "pass"], "abel", private_key)
    assert not ApprovalStore.verify(approval, proposal, ["python3", "-c", "pass"], trusted_public)
