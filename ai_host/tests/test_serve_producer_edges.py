import sys

from ai_host.tests.test_serve_producer_wiring_proposal import serving
from ai_host.tests.test_host_observation_cleanup_proposal import boundary, streams


def test_runtime_factory_is_registered_before_it_can_fail(serving, monkeypatch):
    def fail(*args, **kwargs):
        assert "runtime" in serving.fence.current_fence().snapshot().pending
        raise RuntimeError("synthetic factory failure")

    monkeypatch.setattr(sys.modules["ai_base_runtime"], "start_blocking", fail)
    assert serving.run() == 3
    status = serving.fence.current_fence().snapshot()
    assert status.state == "unknown" and status.pending == ("runtime",)
    assert "context-enter" not in serving.events
    assert not serving.boundary.released.exists()


def test_unreturned_http_factory_cannot_seal_from_runtime_http_result(serving, monkeypatch):
    context = sys.modules["ai_base_runtime"].start_blocking()

    def exit_context(self, *args):
        serving.handle.stop_result = serving.final_result
        serving.events.append("context-exit-return")
        return False

    monkeypatch.setattr(type(context), "__exit__", exit_context)

    def fail(*args, **kwargs):
        assert "http" in serving.fence.current_fence().snapshot().pending
        raise OSError("synthetic partially constructed HTTP server")

    monkeypatch.setattr(sys.modules["waitress"], "create_server", fail)
    assert serving.run() == 3
    assert serving.handle.stop_result.completed is True
    assert serving.fence.current_fence().snapshot().state == "unknown"
    assert "context-exit-return" in serving.events
    assert not serving.boundary.released.exists()


def test_body_failure_does_not_invent_a_runtime_context_exit_failure(serving, monkeypatch):
    from django.core.handlers import wsgi

    def fail():
        raise OSError("synthetic application construction failure")

    monkeypatch.setattr(wsgi, "WSGIHandler", fail)
    assert serving.run() == 1
    status = serving.fence.current_fence().snapshot()
    assert status.state == "sealed" and status.startup_error == "oserror"
    assert status.errors == ()
    assert "context-exit-return" in serving.events
    assert serving.boundary.released.exists()
