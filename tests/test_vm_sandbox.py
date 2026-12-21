from goalcua.vm_sandbox import VMSandbox
import pytest


class FakeRunner:
    def __init__(self):
        self.calls = []

    def run(self, args):
        self.calls.append(args)
        return {"status": "ok", "args": args}


def test_vm_sandbox_lifecycle():
    runner = FakeRunner()
    sandbox = VMSandbox(runner, vm_name="goalcua-vm")
    sandbox.start()
    sandbox.snapshot("clean")
    sandbox.restore("clean")
    sandbox.stop()
    assert runner.calls[0] == ["start", "goalcua-vm"]
    assert runner.calls[1] == ["snapshot", "goalcua-vm", "clean"]
    assert runner.calls[2] == ["restore", "goalcua-vm", "clean"]
    assert runner.calls[3] == ["stop", "goalcua-vm"]


def test_vm_sandbox_rejects_option_like_names():
    with pytest.raises(ValueError):
        VMSandbox(FakeRunner(), "--help")
