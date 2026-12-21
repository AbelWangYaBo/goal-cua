import pytest

from goalcua.framework_cli import main


@pytest.mark.parametrize("command", [["sor", "read", "--key", "etc/passwd"], ["vm", "start"], ["keyring", "rotate"], ["receipt", "--payload", "{}"], ["rsi", "promote"]])
def test_agent_cli_rejects_sensitive_or_eval_commands(command):
    with pytest.raises(SystemExit) as exc:
        main(command)
    assert exc.value.code != 0
