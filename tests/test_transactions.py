from goalcua.transactions import SideEffectTransaction


def test_transaction_commits_after_verify():
    transaction = SideEffectTransaction("tx-1")
    transaction.add_step("write", lambda: "done", verify=lambda: True)
    result = transaction.run()
    assert result.status == "committed"


def test_transaction_compensates_after_failed_verify():
    calls = []
    transaction = SideEffectTransaction("tx-1")
    transaction.add_step("write", lambda: calls.append("write"), verify=lambda: False, compensate=lambda: calls.append("undo"))
    result = transaction.run()
    assert result.status == "compensated"
    assert calls == ["write", "undo"]


def test_transaction_reports_compensation_failure():
    transaction = SideEffectTransaction("tx-1")
    transaction.add_step("write", lambda: None, verify=lambda: False, compensate=lambda: (_ for _ in ()).throw(RuntimeError("undo failed")))
    result = transaction.run()
    assert result.status == "compensation_failed"


def test_transaction_catches_action_exception():
    transaction = SideEffectTransaction("tx-1")
    transaction.add_step("write", lambda: (_ for _ in ()).throw(RuntimeError("write failed")), verify=lambda: True)
    result = transaction.run()
    assert result.status == "compensation_incomplete"


def test_transaction_compensates_current_step_after_partial_action():
    calls = []
    transaction = SideEffectTransaction("tx-1")
    transaction.add_step(
        "write",
        lambda: (calls.append("partial"), (_ for _ in ()).throw(RuntimeError("partial write"))),
        verify=lambda: True,
        compensate=lambda: calls.append("undo"),
    )
    result = transaction.run()
    assert result.status == "compensated"
    assert calls == ["partial", "undo"]


def test_transaction_reports_incomplete_compensation():
    transaction = SideEffectTransaction("tx-1")
    transaction.add_step("write", lambda: None, verify=lambda: False)
    result = transaction.run()
    assert result.status == "compensation_incomplete"
