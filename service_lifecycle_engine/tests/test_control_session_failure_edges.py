"""Counterexamples for creation reentry and late native observations."""
from importlib import import_module

import pytest

from service_lifecycle_engine.tests.test_control_session import exited, ready, wired


@pytest.mark.parametrize("action", ["launch", "close"])
def test_inflight_creation_cannot_reenter_admission_or_detach(monkeypatch, action):
    api, kernel, spec, session, scope = wired(monkeypatch)
    original = kernel.CreateProcessW
    reentered = False

    def creating(*args):
        nonlocal reentered
        if not reentered:
            reentered = True
            with pytest.raises(api.ScopeStateError):
                if action == "launch":
                    scope.launch(spec)
                else:
                    session.close(deadline=11.)
        return original(*args)

    monkeypatch.setattr(kernel, "CreateProcessW", creating)
    root = session.launch(scope, spec)
    assert root.creation_pid == 987
    assert kernel.events.count("create") == 1 and "free" not in kernel.events


def test_attachment_invalidation_during_send_cannot_be_overwritten_by_success(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)

    def invalidate():
        session.invalidate_attachment()
        return True

    kernel.send_effect = invalidate
    result = session.send(root, event="interrupt", sequence=1, deadline=11.)
    assert result.state == "unknown" and result.errors
    with pytest.raises(api.ScopeStateError):
        session.close(deadline=11.)
    assert "free" not in kernel.events


def test_late_root_exit_observation_does_not_bypass_original_deadline(monkeypatch):
    _, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    original = kernel.WaitForSingleObject

    def late(*args):
        exited(kernel)
        kernel.now = 12.
        return original(*args)

    monkeypatch.setattr(kernel, "WaitForSingleObject", late)
    result = session.send(root, event="break", sequence=1, deadline=11.)
    assert result.state == "unknown" and "deadline" in result.errors
    assert not kernel.sends


def test_expired_send_timestamp_prevents_native_dispatch(monkeypatch):
    _, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    subject = import_module("service_lifecycle_engine._control_session")
    ticks = iter((10., 10., 12.))
    monkeypatch.setattr(subject, "_monotonic", lambda: next(ticks, 12.))
    result = session.send(root, event="break", sequence=1, deadline=11.)
    assert result.state == "unknown" and result.sent_at is None
    assert not kernel.sends


@pytest.mark.parametrize("action", ["send", "release", "close"])
def test_root_observation_is_inside_the_control_transaction(monkeypatch, action):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    original = kernel.WaitForSingleObject
    reentered = False

    def observing(*args):
        nonlocal reentered
        if not reentered:
            reentered = True
            if action != "send":
                exited(kernel)
            with pytest.raises(api.ScopeStateError):
                if action == "send":
                    session.send(root, event="break", sequence=1, deadline=11.)
                elif action == "release":
                    session.release(root, deadline=11.)
                else:
                    session.close(deadline=11.)
        return original(*args)

    monkeypatch.setattr(kernel, "WaitForSingleObject", observing)
    result = session.send(root, event="break", sequence=1, deadline=11.)
    assert result.state == ("requested" if action == "send" else "already-exited")
    assert len(kernel.sends) == (1 if action == "send" else 0)
    assert "free" not in kernel.events


def test_host_interrupt_restoration_cannot_disable_controller_ignore_state(monkeypatch):
    api, kernel, _, _, _ = wired(monkeypatch)
    calls = tuple(kernel.events)
    with pytest.raises(api.ScopeStateError):
        api.enable_console_interrupts()
    assert tuple(kernel.events) == calls
