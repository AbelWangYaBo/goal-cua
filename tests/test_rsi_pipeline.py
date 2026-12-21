from goalcua.rsi import CanaryDeployer, OfflineEvaluator


def test_offline_evaluator_runs_command(tmp_path):
    evaluator = OfflineEvaluator()
    result = evaluator.run(["python3", "-c", "print('ok')"])
    assert result.passed is True
    assert "ok" in result.stdout


def test_canary_promotes_on_pass(tmp_path):
    deployer = CanaryDeployer(tmp_path)
    artifact = tmp_path / "artifact.bin"
    artifact.write_bytes(b"candidate-content")
    result = deployer.promote("candidate", ["python3", "-c", "print('ok')"], artifact)
    assert result.status == "promoted"
    assert result.provenance["predicateType"] == "https://slsa.dev/provenance/v1"
    import hashlib
    assert result.provenance["subject"][0]["digest"]["sha256"] == hashlib.sha256(b"candidate-content").hexdigest()


def test_canary_rolls_back_on_failure(tmp_path):
    deployer = CanaryDeployer(tmp_path)
    result = deployer.promote("candidate", ["python3", "-c", "raise SystemExit(1)"], tmp_path / "artifact.bin")
    assert result.status == "rolled_back"


def test_offline_evaluator_does_not_inherit_secrets(monkeypatch):
    monkeypatch.setenv("GOALCUA_TEST_SECRET", "secret-value")
    result = OfflineEvaluator().run(["python3", "-c", "import os; print(os.environ.get('GOALCUA_TEST_SECRET','missing'))"])
    assert "secret-value" not in result.stdout


def test_canary_restores_state_after_evaluator_exception(tmp_path, monkeypatch):
    deployer = CanaryDeployer(tmp_path)
    deployer._write_state({"active": "stable"})
    def boom(command, timeout=60, env=None):
        raise RuntimeError("boom")
    monkeypatch.setattr("goalcua.rsi.OfflineEvaluator.run", boom)
    result = deployer.promote("candidate", ["unused"], tmp_path / "artifact.bin")
    assert result.status == "rolled_back"
    assert deployer._read_state()["active"] == "stable"


def test_canary_rolls_back_filesystem_side_effects(tmp_path):
    root = tmp_path / "rsi"
    deployer = CanaryDeployer(root)
    marker = root / "marker.txt"
    marker.write_text("stable", encoding="utf-8")
    result = deployer.promote("candidate", ["python3", "-c", f"open({str(marker)!r},'w').write('changed'); raise SystemExit(1)"], tmp_path / "artifact.bin")
    assert result.status == "rolled_back"
    assert marker.read_text(encoding="utf-8") == "stable"


def test_canary_evaluates_inside_snapshot_root(tmp_path):
    root = tmp_path / "rsi"
    deployer = CanaryDeployer(root)
    result = deployer.promote("candidate", ["python3", "-c", "open('relative.txt','w').write('x'); raise SystemExit(1)"], tmp_path / "artifact.bin")
    assert result.status == "rolled_back"
    assert not (root / "relative.txt").exists()


def test_directory_artifact_digest_has_no_concatenation_collision(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "a").write_bytes(b"bc")
    (second / "ab").write_bytes(b"c")
    assert CanaryDeployer._artifact_digest(first) != CanaryDeployer._artifact_digest(second)


def test_canary_rolls_back_when_artifact_missing_after_eval(tmp_path):
    root = tmp_path / "rsi"
    deployer = CanaryDeployer(root)
    deployer._write_state({"active": "stable"})
    result = deployer.promote("candidate", ["python3", "-c", "pass"], tmp_path / "missing.bin")
    assert result.status == "rolled_back"
    assert deployer._read_state()["active"] == "stable"


def test_canary_provenance_uses_utc_z_timestamps(tmp_path):
    artifact = tmp_path / "artifact.bin"
    artifact.write_bytes(b"x")
    result = CanaryDeployer(tmp_path / "rsi").promote("candidate", ["python3", "-c", "pass"], artifact)
    metadata = result.provenance["predicate"]["runDetails"]["metadata"]
    assert metadata["startedOn"].endswith("Z")
    assert metadata["finishedOn"].endswith("Z")
