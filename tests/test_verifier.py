from goalcua.verifier import verify_artifact


def test_verifier_returns_failed_for_missing_artifact(tmp_path, contract):
    result = verify_artifact(contract, tmp_path / "missing.csv")
    assert result["status"] == "failed"
    assert all(value is False for value in result["checks"].values())
