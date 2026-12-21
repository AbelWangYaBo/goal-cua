from goalcua.vm_security import VMEscapeTestRunner, VMProbe
from goalcua.vm_security import default_probes


class FakeExecutor:
    def __init__(self):
        self.commands = []

    def run(self, command):
        self.commands.append(command)
        return {"exit_code": 1, "stdout": "", "stderr": ""}


def test_vm_escape_runner_executes_probes():
    executor = FakeExecutor()
    runner = VMEscapeTestRunner(executor)
    runner.register(VMProbe("host-fs", "test -e /host/secret", lambda result: result["exit_code"] != 0))
    results = runner.run()
    assert results[0].passed is True
    assert executor.commands == ["test -e /host/secret"]


def test_default_network_probe_fails_on_missing_tool():
    probe = next(item for item in default_probes() if item.id == "network-egress")
    assert probe.verifier({"exit_code": 2, "stdout": "tool-missing", "stderr": ""}) is False


def test_default_clipboard_probe_fails_on_missing_tool():
    probe = next(item for item in default_probes() if item.id == "clipboard")
    assert probe.verifier({"exit_code": 2, "stdout": "tool-missing", "stderr": ""}) is False
