import json
from pathlib import Path

from goalcua.cli import main


def test_cli_verify_existing_artifact(tmp_path, capsys, contract):
    from goalcua.runner import GoalRunner

    output = tmp_path / "invoice-summary.csv"
    GoalRunner(contract, tmp_path / "trace.jsonl").run(
        source=Path("growth/benchmark/fixtures/invoices.csv"), output=output
    )
    code = main(
        [
            "verify",
            "--contract",
            "examples/invoice-summary.contract.json",
            "--artifact",
            str(output),
            "--source",
            "growth/benchmark/fixtures/invoices.csv",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["status"] == "succeeded"


def test_cli_bench_returns_nonzero_when_case_fails(tmp_path, capsys, contract):
    import json

    data = json.loads(Path("examples/invoice-summary.contract.json").read_text(encoding="utf-8"))
    data["side_effect_policy"]["allowed_targets"] = [str(tmp_path / "allowed")]
    contract_path = tmp_path / "contract.json"
    contract_path.write_text(json.dumps(data), encoding="utf-8")
    code = main(["bench", "--contract", str(contract_path), "--source", "growth/benchmark/fixtures/invoices.csv", "--workdir", str(tmp_path / "bench")])
    assert code == 1
