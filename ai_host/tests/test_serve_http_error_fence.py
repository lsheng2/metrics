"""Exercise the real HTTP target's error channel before producer confirmation."""
import sys
from types import SimpleNamespace
import weakref

import pytest

from ai_host.tests.test_host_observation_cleanup_proposal import boundary, streams
from ai_host.tests.test_serve_producer_wiring_proposal import serving


@pytest.mark.parametrize("failure", ["normal", "body", "context-exit"])
def test_dispatcher_failure_blocks_dependent_cleanup_on_every_exit_path(
    serving, monkeypatch, tmp_path, failure,
):
    from ai_host import lifecycle
    from ai_host.management.commands import serve

    def shutdown(**kwargs):
        raise OSError("synthetic dispatcher shutdown failure")

    server = SimpleNamespace(
        run=lambda: None,
        task_dispatcher=SimpleNamespace(shutdown=shutdown, threads=set()),
    )
    monkeypatch.setattr(sys.modules["waitress"], "create_server", lambda *args, **kwargs: server)
    context = sys.modules["ai_base_runtime"].start_blocking()

    def exit_context(self, *args):
        assert serving.fence.current_fence().snapshot().state in {"unsealed", "unknown"}
        serving.handle.stop_result = serving.final_result
        if failure == "context-exit":
            raise RuntimeError("synthetic context exit failure")
        return False

    monkeypatch.setattr(type(context), "__exit__", exit_context)

    class InlineThread:
        def __init__(self, *, target, args, **kwargs):
            assert target is lifecycle.run_http_server
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)
            serving.command._stop_event.set()
            if failure == "body":
                raise RuntimeError("synthetic start acknowledgement failure")

        def is_alive(self):
            return False

        def join(self, timeout):
            pass

    monkeypatch.setattr(serve.threading, "Thread", InlineThread)
    finished = tmp_path / "independent-finalizer"

    def finish():
        finished.touch()

    class Resource:
        pass

    resource = Resource()
    serving.boundary.module.finish = finish
    monkeypatch.setattr(serving.boundary.settings, "HOST_EXIT_FINALIZERS",
                        (("synthetic_exit_owner", "finish", "required"),))
    finalizer = weakref.finalize(resource, finish)
    assert serving.run() == 3
    status = serving.fence.current_fence().snapshot()
    assert status.state == "unknown"
    assert "dispatcher_shutdown_failed" in status.errors
    assert not serving.boundary.released.exists()
    assert finished.exists() and not finalizer.alive
