"""Successful disconnect orchestration must consume the new owned receipt."""
from contextlib import contextmanager
import json
from types import SimpleNamespace


def test_successful_disconnect_reads_owned_receipt_without_legacy_file(monkeypatch, tmp_path):
    from ai_host.tests import test_serve_native_disconnect as cases

    state = {"active": 0, "done": 0}
    session = object()
    receipt = {"completed": True, "normal_exit": True, "creation_pid": 123}
    limits = {"heartbeat": 2., "streams": 4, "requests": 4, "terminal_grace": 2.}

    def snapshot():
        return {
            "limits": limits, "counts": {"streams": state["active"], "streams_done": state["done"]},
            "pending_bytes": 0, "tasks": [], "threads": [],
        }

    def close():
        state["active"] = 0
        state["done"] += 1

    def stream(path):
        state["active"] = 1
        return SimpleNamespace(close=close)

    records = [
        {"event": "stream_host_ready", "threads": 14},
        {"event": "stream_stop_finished", "outcome": {
            "exit_code": 0, "cleanup_errors": [],
            "http_result": {"completed": True, "unfinished_stream_ids": [],
                            "undelivered_stream_ids": [], "error_codes": []},
        }},
    ]
    host = SimpleNamespace(
        snapshot=snapshot, records=lambda: records, stream=stream,
        request=lambda *args: {"streamInFlightCount": state["active"]},
        trigger_stop=lambda: None, wait_stopped=lambda: 1.,
    )

    @contextmanager
    def owned(root, *, control, trigger):
        assert root == tmp_path and control is session and trigger == "stop-file"
        yield host
        (tmp_path / "owned-process.json").write_text(json.dumps(receipt))

    monkeypatch.setattr(cases, "native_stream_host", owned)
    cases.test_real_serve_repeated_stream_disconnects_release_runtime_slots_and_exit_cleanly(
        tmp_path, session,
    )
    proof = json.loads((tmp_path / "disconnects.json").read_text())
    assert proof["process"] == receipt and len(proof["cycles"]) == 20
    assert not (tmp_path / "process.json").exists()
