"""Only known nonempty observations may consume the original settlement window."""
from types import SimpleNamespace

import pytest

from service_lifecycle_engine import ProcessScopeSnapshot


@pytest.fixture(params=["consumer", "oracle"])
def implementation(request):
    if request.param == "consumer":
        from scripts.validation import owned_workload_wait
        return owned_workload_wait, "wait_owned_empty"
    from service_lifecycle_engine.tests import owned_native_payload_proposal
    return owned_native_payload_proposal, "wait_empty"


def wired(monkeypatch, values, *, implementation, late=False):
    module, name = implementation
    clock, calls = [100.], []
    pending = iter(values)

    def snapshot(*, deadline, phase):
        calls.append(deadline)
        state, members, errors, complete = next(pending)
        if late:
            clock[0] = 102.
        return ProcessScopeSnapshot(
            state, members, errors, complete, "workload", "original-scope", None,
            99., clock[0], clock[0], phase,
        )

    timer = SimpleNamespace(
        monotonic=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    if name == "wait_empty":
        monkeypatch.setattr(module, "time", timer)
    else:
        monkeypatch.setattr(module, "monotonic", timer.monotonic)
        monkeypatch.setattr(module, "sleep", timer.sleep)
    subject = SimpleNamespace(wait_owned_empty=getattr(module, name))
    return subject, SimpleNamespace(snapshot=snapshot), calls, clock


def test_known_nonempty_may_settle_without_control_or_verdict_calls(monkeypatch, implementation):
    subject, scope, calls, _ = wired(monkeypatch, [
        ("complete-nonempty", (42,), (), True),
        ("complete-empty", (), (), True),
    ], implementation=implementation)
    result = subject.wait_owned_empty(scope, deadline=101.)
    assert result.state == "complete-empty" and calls == [101., 101.]


def test_unknown_after_nonempty_stops_before_later_empty(monkeypatch, implementation):
    subject, scope, calls, _ = wired(monkeypatch, [
        ("complete-nonempty", (42,), (), True),
        ("unknown", (), ("query-denied",), False),
        ("complete-empty", (), (), True),
    ], implementation=implementation)
    with pytest.raises(AssertionError, match="query-denied"):
        subject.wait_owned_empty(scope, deadline=101.)
    assert calls == [101., 101.]


def test_unsettled_members_expire_without_renewing_deadline(monkeypatch, implementation):
    subject, scope, calls, clock = wired(
        monkeypatch, [("complete-nonempty", (42,), (), True)] * 4, implementation=implementation)
    with pytest.raises(TimeoutError, match="original-scope"):
        subject.wait_owned_empty(scope, deadline=100.025)
    assert clock[0] == 100.025 and calls == [100.025] * 3


def test_late_empty_cannot_satisfy_original_deadline(monkeypatch, implementation):
    subject, scope, calls, _ = wired(
        monkeypatch, [("complete-empty", (), (), True)], implementation=implementation, late=True)
    with pytest.raises(TimeoutError):
        subject.wait_owned_empty(scope, deadline=101.)
    assert calls == [101.]


def test_expired_window_does_not_query_scope(monkeypatch, implementation):
    subject, scope, calls, _ = wired(monkeypatch, [], implementation=implementation)
    with pytest.raises(TimeoutError):
        subject.wait_owned_empty(scope, deadline=99.)
    assert calls == []
