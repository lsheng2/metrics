"""Control-session witnesses through real ownership code and raw IO doubles."""
import ctypes
from importlib import import_module
from pathlib import Path

import pytest

from service_lifecycle_engine.tests.owned_kernel_fake import Kernel as ProcessKernel
from service_lifecycle_engine.tests.test_owned_console_allocation import Kernel as ConsoleKernel

pytestmark = pytest.mark.xfail(reason="OWN-CONSOLE-SESSION pending")


class Kernel(ProcessKernel, ConsoleKernel):
    GetStdHandle = ConsoleKernel.GetStdHandle

    def __init__(self, native):
        ProcessKernel.__init__(self, native)
        self.stdio = {-10: 11, -11: 12, -12: 13}
        self.members = ()
        self.wait_status = 258
        self.now = 10.
        self.sends = []
        self.send_effect = None

    def CreateProcessW(self, *args):
        result = super().CreateProcessW(*args)
        if result:
            self.members = (987,)
        return result

    def GenerateConsoleCtrlEvent(self, event, group):
        self.sends.append((event, group, self.now))
        return self.send_effect() if self.send_effect else True


def wired(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Native IO forbidden in control-session witnesses")

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    api = import_module("service_lifecycle_engine")
    state = import_module("service_lifecycle_engine._control_state")
    native = import_module("service_lifecycle_engine._owned_win32")
    kernel = Kernel(native)
    monkeypatch.setattr(native, "_kernel", lambda: kernel)
    monkeypatch.setattr(state, "active", None)
    monkeypatch.setattr(state, "attempted", False)
    for name in ("_ownership", "_control_session", "_windows_job", "_windows_job_snapshot"):
        module = import_module("service_lifecycle_engine." + name)
        monkeypatch.setattr(module, "_monotonic", lambda: kernel.now)
    query = import_module("service_lifecycle_engine._windows_job_snapshot")
    monkeypatch.setattr(query, "_query_page",
                        lambda handle, size: (0, len(kernel.members), kernel.members))
    monkeypatch.setattr(query, "_query_active_count", lambda handle: len(kernel.members))
    spec = api.LaunchSpec(("worker",), Path("C:\\owned"), (), api.StdioSpec())
    session = api.ControlSession.open()
    scope = api.WorkloadScope.open()
    return api, kernel, spec, session, scope


def ready(session, scope, spec):
    root = session.launch(scope, spec)
    session.mark_ready(root)
    return root


def exited(kernel, code=0):
    kernel.wait_status, kernel.exit_code, kernel.members = 0, code, ()


def test_only_leased_creation_can_share_console_and_scope_is_sealed(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    foreign = api.WorkloadScope.open()
    with pytest.raises(api.ScopeStateError):
        foreign.launch(spec)
    root = session.launch(scope, spec)
    assert kernel.flags == 0x00080600
    assert kernel.attributes[0x2000D] == (100,)
    assert root.creation_pid == 987 and kernel.events.count("create") == 1
    for action in (lambda: scope.launch(spec), lambda: session.launch(foreign, spec),
                   lambda: session.mark_ready(987)):
        with pytest.raises(api.ScopeStateError):
            action()
    assert kernel.events.count("create") == 1 and not kernel.sends


def test_control_sequences_send_real_events_and_cache_only_identical_requests(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    first = session.send(root, event="break", sequence=1, deadline=11.)
    assert first.state == "requested" and first.sent_at == 10. and not first.errors
    assert session.send(root, event="break", sequence=1, deadline=11.) is first
    with pytest.raises(ValueError):
        session.send(root, event="interrupt", sequence=1, deadline=11.)
    with pytest.raises(ValueError):
        session.send(root, event="break", sequence=4, deadline=11.)
    second = session.send(root, event="interrupt", sequence=2, deadline=11.)
    assert second.state == "requested" and second is not first
    assert kernel.sends == [(1, 987, 10.), (0, 0, 10.)]


def test_no_control_delivery_before_consumer_confirms_handler_readiness(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = session.launch(scope, spec)
    with pytest.raises(api.ScopeStateError):
        session.send(root, event="interrupt", sequence=1, deadline=11.)
    assert not kernel.sends
    session.mark_ready(root)
    assert session.send(root, event="interrupt", sequence=1, deadline=11.).state == "requested"


@pytest.mark.parametrize("deadline", [10., float("inf"), float("nan")])
def test_expired_or_invalid_deadline_never_dispatches_or_renews(monkeypatch, deadline):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    result = session.send(root, event="break", sequence=1, deadline=deadline)
    assert result.state == "unknown" and result.sent_at is None and "deadline" in result.errors
    assert session.send(root, event="break", sequence=1, deadline=20.) is result
    with pytest.raises(api.ScopeStateError):
        session.send(root, event="break", sequence=2, deadline=20.)
    assert not kernel.sends


def test_exited_original_handle_prevents_control_delivery(monkeypatch):
    _, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    exited(kernel)
    result = session.send(root, event="break", sequence=1, deadline=11.)
    assert result.state == "already-exited" and result.sent_at is None
    assert not kernel.sends


def test_unknown_root_blocks_reuse_but_not_independent_proven_cleanup(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    kernel.failure = "wait"
    result = session.send(root, event="break", sequence=1, deadline=11.)
    assert result.state == "unknown" and result.errors and not kernel.sends
    kernel.failure = None
    exited(kernel)
    with pytest.raises(api.ScopeStateError):
        session.release(root, deadline=11.)
    session.close(deadline=11.)
    assert kernel.events.count("free") == 1 and result.state == "unknown"


@pytest.mark.parametrize("failure", ["native", "interrupt"])
def test_uncertain_send_is_retained_and_cannot_be_retried(monkeypatch, failure):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)

    def fail():
        if failure == "interrupt":
            raise KeyboardInterrupt()
        ctypes.set_last_error(5)
        return False

    kernel.send_effect = fail
    if failure == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            session.send(root, event="interrupt", sequence=1, deadline=11.)
    result = session.send(root, event="interrupt", sequence=1, deadline=11.)
    assert result.state == "unknown" and result.sent_at == 10. and result.errors
    with pytest.raises(api.ScopeStateError):
        session.send(root, event="interrupt", sequence=2, deadline=11.)
    assert kernel.sends == [(0, 0, 10.)]


def test_native_call_cannot_hide_elapsed_deadline_or_move_send_timestamp(monkeypatch):
    _, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)

    def late():
        kernel.now = 12.
        return True

    kernel.send_effect = late
    result = session.send(root, event="break", sequence=1, deadline=11.)
    assert result.state == "unknown" and result.sent_at == 10. and result.errors
    assert kernel.sends == [(1, 987, 10.)]


def test_reuse_requires_exited_root_and_complete_empty_not_exit_zero(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    with pytest.raises(api.ScopeStateError):
        session.release(root, deadline=11.)
    exited(kernel, 130)
    kernel.members = (555,)
    with pytest.raises(api.ScopeStateError):
        session.release(root, deadline=11.)
    with pytest.raises(api.ScopeStateError):
        session.close(deadline=11.)
    assert "free" not in kernel.events
    kernel.members = ()
    session.release(root, deadline=11.)
    assert not scope.normal_result(root, deadline=11.).normal
    other = api.WorkloadScope.open()
    kernel.wait_status = 258
    next_root = ready(session, other, spec)
    assert next_root is not root
    with pytest.raises(api.ScopeStateError):
        session.send(root, event="break", sequence=1, deadline=11.)
    exited(kernel)
    session.release(next_root, deadline=11.)
    session.close(deadline=11.)
    assert kernel.events.count("free") == 1


def test_attachment_uncertainty_never_sends_detaches_or_reacquires(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)
    session.invalidate_attachment()
    exited(kernel)
    for action in (
        lambda: session.send(root, event="interrupt", sequence=1, deadline=11.),
        lambda: session.close(deadline=11.),
        api.ControlSession.open,
    ):
        with pytest.raises(api.ScopeStateError):
            action()
    assert not kernel.sends and "free" not in kernel.events
    assert kernel.events.count("allocate") == 1


def test_allocation_is_one_attempt_per_process_even_after_clean_close(monkeypatch):
    api, kernel, _, session, _ = wired(monkeypatch)
    session.close(deadline=11.)
    with pytest.raises(api.ScopeStateError):
        api.ControlSession.open()
    with pytest.raises(api.UnsupportedProfileError):
        api.ControlSession.open(profile="linux")
    assert kernel.events.count("allocate") == kernel.events.count("free") == 1


def test_inflight_send_excludes_even_reentrant_release_and_detach(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    root = ready(session, scope, spec)

    def interleaved():
        exited(kernel)
        with pytest.raises(api.ScopeStateError):
            session.release(root, deadline=11.)
        with pytest.raises(api.ScopeStateError):
            session.close(deadline=11.)
        assert "free" not in kernel.events
        return True

    kernel.send_effect = interleaved
    assert session.send(root, event="break", sequence=1, deadline=11.).state == "requested"
    session.release(root, deadline=11.)
    session.close(deadline=11.)
    assert kernel.events.count("free") == 1


def test_failed_creation_keeps_scope_authority_but_forbids_session_reuse(monkeypatch):
    api, kernel, spec, session, scope = wired(monkeypatch)
    kernel.failure = "create"
    with pytest.raises(api.AdmissionError):
        session.launch(scope, spec)
    kernel.failure = None
    with pytest.raises(api.ScopeStateError):
        session.launch(api.WorkloadScope.open(), spec)
    session.close(deadline=11.)
    scope.close()
    assert kernel.events.count("create") == 1 and kernel.events.count("free") == 1
