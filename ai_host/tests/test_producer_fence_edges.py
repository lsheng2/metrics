from importlib import import_module
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("producer", ["runtime", "project", "http"])
def test_truthy_completion_cannot_seal_a_producer(producer):
    subject = import_module("ai_host._producer_fence").ProducerFence()
    subject.begin(producer)
    result = SimpleNamespace(completed="yes", stopped="yes", unresolved=())
    if producer == "runtime":
        subject.runtime_exited(result, error=None)
    else:
        subject.resources_stopped(SimpleNamespace(
            exit_code=0, cleanup_errors=(), drain_completed=None,
            project_result=result, http_result=result, runtime_result=None,
        ))
    snapshot = subject.snapshot()
    assert snapshot.state == "unknown"
    assert producer in snapshot.pending
    assert snapshot.errors


def test_no_start_attempt_does_not_itself_prove_producers_are_sealed():
    subject = import_module("ai_host._producer_fence").ProducerFence()
    assert subject.snapshot().state == "unsealed"
    with pytest.raises(ValueError):
        subject.begin("unregistered-producer")
    assert subject.snapshot().state == "unsealed"
