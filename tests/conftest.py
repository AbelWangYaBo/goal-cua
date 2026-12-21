from pathlib import Path

import pytest

from goalcua.contract import load_contract


@pytest.fixture
def contract(tmp_path):
    loaded = load_contract(Path("examples/invoice-summary.contract.json"))
    loaded.side_effect_policy.allowed_targets = [str(tmp_path)]
    loaded.artifact_specs[0].destination = str(tmp_path / "invoice-summary.csv")
    for criterion in loaded.acceptance_criteria:
        if criterion.check == "sha256":
            criterion.params["expected_sha256"] = "6a555d66df1a2fe3db392934a3e5406c1155a3d3e66c49f26d55244f34f34e33"
    return loaded
