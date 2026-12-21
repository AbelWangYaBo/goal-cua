from pathlib import Path

from goalcua.contract import load_contract
from goalcua.policy import PolicyEngine


def test_policy_allows_write_inside_scope(tmp_path):
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    policy = PolicyEngine(contract)
    target = Path(contract.side_effect_policy.allowed_targets[0]) / "summary.csv"
    assert policy.check_file_write(target).allowed


def test_policy_denies_write_outside_scope(tmp_path):
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    policy = PolicyEngine(contract)
    assert not policy.check_file_write(tmp_path / "outside.csv").allowed


def test_policy_denies_network_by_default():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    policy = PolicyEngine(contract)
    assert not policy.check_network("https://example.com").allowed


def test_policy_denies_destructive_action_even_without_network():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    policy = PolicyEngine(contract)
    decision = policy.check_action("delete", target="examples/out/invoice-summary.csv")
    assert not decision.allowed


def test_policy_allows_read_inside_resource_scope():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    policy = PolicyEngine(contract)
    decision = policy.check_action("read", target="growth/benchmark/fixtures/invoices.csv")
    assert decision.allowed


def test_network_policy_checks_scheme_port_and_path():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    contract.side_effect_policy.allow_external_communication = True
    contract.side_effect_policy.allowed_targets = ["https://api.example.com:8443/v1"]
    policy = PolicyEngine(contract)
    assert policy.check_network("https://api.example.com:8443/v1/models").allowed
    assert not policy.check_network("http://api.example.com:8443/v1/models").allowed
    assert not policy.check_network("https://api.example.com:9999/v1/models").allowed
    assert not policy.check_network("https://api.example.com:8443/v2/models").allowed


def test_network_policy_normalizes_dot_segments():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    contract.side_effect_policy.allow_external_communication = True
    contract.side_effect_policy.allowed_targets = ["https://api.example.com:8443/v1"]
    policy = PolicyEngine(contract)
    assert not policy.check_network("https://api.example.com:8443/v1/../v2/admin").allowed
    assert not policy.check_network("https://api.example.com:8443/v1/%2e%2e/v2/admin").allowed


def test_require_approval_applies_to_write_actions():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    contract.side_effect_policy.require_approval = ["write"]
    decision = PolicyEngine(contract).check_action("write", target="examples/out/summary.csv")
    assert decision.allowed
    assert decision.requires_approval


def test_policy_canonicalizes_file_write_alias():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    contract.scope["denied_actions"] = ["file_write"]
    assert not PolicyEngine(contract).check_action("write", target="examples/out/summary.csv").allowed


def test_policy_canonicalizes_file_read_alias():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    contract.scope["denied_actions"] = ["file_read"]
    assert not PolicyEngine(contract).check_action("read", target="growth/benchmark/fixtures/invoices.csv").allowed
