from pathlib import Path

import pytest

from goalcua.rsi import BoundedRSI


def test_rsi_rejects_changes_to_security_core(tmp_path):
    proposal = tmp_path / "proposal.diff"
    proposal.write_text("--- a/src/goalcua/policy.py\n+++ b/src/goalcua/policy.py\n", encoding="utf-8")
    with pytest.raises(ValueError):
        BoundedRSI().evaluate(proposal, approval="approved")


def test_rsi_requires_human_approval(tmp_path):
    proposal = tmp_path / "proposal.diff"
    proposal.write_text("--- a/prompts/planner.txt\n+++ b/prompts/planner.txt\n", encoding="utf-8")
    with pytest.raises(ValueError):
        BoundedRSI().evaluate(proposal, approval=None)


def test_rsi_accepts_allowed_prompt_change_with_approval(tmp_path):
    proposal = tmp_path / "proposal.diff"
    proposal.write_text("--- a/prompts/planner.txt\n+++ b/prompts/planner.txt\n", encoding="utf-8")
    result = BoundedRSI().evaluate(proposal, approval="abel-approved")
    assert result.accepted is True
    assert result.requires_canary is True


def test_rsi_rejects_path_traversal(tmp_path):
    proposal = tmp_path / "proposal.diff"
    proposal.write_text("--- a/prompts/../../src/goalcua/rsi.py\n+++ b/prompts/../../src/goalcua/rsi.py\n", encoding="utf-8")
    with pytest.raises(ValueError):
        BoundedRSI().evaluate(proposal, approval="abel-approved")


def test_rsi_rejects_protected_file_hidden_after_allowed_file(tmp_path):
    proposal = tmp_path / "proposal.diff"
    proposal.write_text(
        "--- a/prompts/planner.txt\n+++ b/prompts/planner.txt\n"
        "--- a/src/goalcua/runner.py\n+++ b/src/goalcua/runner.py\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        BoundedRSI().evaluate(proposal, approval="abel-approved")
