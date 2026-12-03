"""Pending host producer evidence policy; no runtime, listener or model is started."""
from importlib import import_module
from types import SimpleNamespace

import pytest


pending = pytest.mark.xfail(reason="OWN-SEAL proposal; host producer fence absent")


def fence():
    return import_module("ai_host._producer_fence").ProducerFence()


def complete():
    return SimpleNamespace(completed=True)


@pending
@pytest.mark.parametrize("drain", [False, True], ids=["normal", "drain"])
def test_runtime_stop_inside_context_cannot_seal_until_context_exit(drain):
    subject = fence()
    for name in ("runtime", "project", "http"):
        subject.begin(name)
    outcome = SimpleNamespace(
        exit_code=0, cleanup_errors=(), drain_completed=True if drain else None,
        project_result=SimpleNamespace(stopped=True, unresolved=()),
        http_result=complete(), runtime_result=complete(),
    )
    subject.resources_stopped(outcome)
    assert subject.snapshot().state == "unsealed"
    subject.runtime_exited(complete(), error=None)
    assert subject.snapshot().state == "sealed"
    assert subject.snapshot().pending == ()
    with pytest.raises(RuntimeError, match="sealed"):
        subject.begin("http")


@pending
def test_no_producer_startup_failure_can_seal_but_not_report_startup_success():
    subject = fence()
    subject.startup_failed("configuration_invalid", rollback_result=None)
    result = subject.snapshot()
    assert result.state == "sealed"
    assert result.startup_error == "configuration_invalid"


@pending
def test_attempt_before_enter_needs_successful_rollback_not_a_missing_handle():
    subject = fence()
    subject.begin("runtime")
    subject.startup_failed("runtime_start_failed", rollback_result=complete())
    assert subject.snapshot().state == "sealed"
    assert subject.snapshot().startup_error == "runtime_start_failed"


@pending
@pytest.mark.parametrize("rollback", [None, SimpleNamespace(completed=False)],
                         ids=["missing", "incomplete"])
def test_unknown_partial_rollback_never_seals(rollback):
    subject = fence()
    subject.begin("runtime")
    subject.startup_failed("runtime_start_failed", rollback_result=rollback)
    assert subject.snapshot().state == "unknown"
    assert subject.snapshot().errors


@pending
def test_runtime_rollback_does_not_cover_a_started_project_producer():
    subject = fence()
    subject.begin("runtime")
    subject.begin("project")
    subject.startup_failed("project_start_failed", rollback_result=complete())
    assert subject.snapshot().state == "unknown"
    assert "project" in subject.snapshot().pending


@pending
def test_context_exit_failure_is_sticky_despite_completed_runtime_result():
    subject = fence()
    subject.begin("runtime")
    subject.runtime_exited(complete(), error=RuntimeError("context_exit_failed"))
    assert subject.snapshot().state == "unknown"
    subject.runtime_exited(complete(), error=None)
    assert subject.snapshot().state == "unknown"
    assert subject.snapshot().errors


@pending
def test_unresolved_project_or_drain_failure_cannot_be_hidden_by_runtime_stop():
    subject = fence()
    for name in ("runtime", "project", "http"):
        subject.begin(name)
    subject.resources_stopped(SimpleNamespace(
        exit_code=3, cleanup_errors=("runtime_drain_incomplete",),
        drain_completed=False, project_result=SimpleNamespace(stopped=False, unresolved=("op",)),
        http_result=complete(), runtime_result=complete(),
    ))
    subject.runtime_exited(complete(), error=None)
    assert subject.snapshot().state == "unknown"
    assert subject.snapshot().errors
