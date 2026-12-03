"""Pure lifecycle of the runner's single console acquisition."""
import json
from types import SimpleNamespace

import pytest


def wired(monkeypatch):
    from ai_host.tests import owned_console_session as subject

    events, clock = [], [100.]
    state = {}

    def close(*, deadline):
        events.append(("close", deadline))
        if state.get("close_error"):
            raise state["close_error"]
        clock[0] = state.get("closed_at", 101.)

    control = SimpleNamespace(close=close)

    def acquire(**kwargs):
        events.append("open")
        if state.get("open_error"):
            raise state["open_error"]
        return control

    monkeypatch.setattr(subject.ControlSession, "open", acquire)
    monkeypatch.setattr(subject, "monotonic", lambda: clock[0])
    return subject, control, events, state


def test_session_is_acquired_once_for_its_consumer_and_emits_actor_receipt(monkeypatch, tmp_path, capsys):
    subject, control, events, _ = wired(monkeypatch)
    with subject.owned_console_session(tmp_path) as session:
        assert session is control and events == ["open"]
        assert json.loads((tmp_path / "acquired.json").read_text())["actor_pid"] > 0
    assert events == ["open", ("close", 103.)]
    assert "owned_control_session_ready" in capsys.readouterr().out
    assert json.loads((tmp_path / "closed.json").read_text())["completed"]


def test_actor_receipt_remains_parseable_after_partial_pytest_progress(monkeypatch, tmp_path, capsys):
    from scripts.validation.owned_qualification_packet import check_console_output
    subject, _, _, _ = wired(monkeypatch)
    print("previous-test.py ...", end="")
    with subject.owned_console_session(tmp_path):
        pass
    output = tmp_path / "stdout.log"
    output.write_text(capsys.readouterr().out, encoding="utf-8")
    check_console_output(output)


def test_failed_acquisition_never_retries_or_claims_console_closed(monkeypatch, tmp_path):
    subject, _, events, state = wired(monkeypatch)
    fault = OSError("ambient-console")
    state["open_error"] = fault
    with pytest.raises(OSError) as caught:
        with subject.owned_console_session(tmp_path):
            pytest.fail("unacquired session yielded")
    assert caught.value is fault and events == ["open"]
    receipt = json.loads((tmp_path / "closed.json").read_text())
    assert not receipt["acquired"] and not receipt["closed"] and not receipt["completed"]


def test_session_preserves_body_and_close_failures(monkeypatch, tmp_path):
    subject, _, events, state = wired(monkeypatch)
    faults = [KeyboardInterrupt("body"), OSError("close")]
    state["close_error"] = faults[1]
    with pytest.raises(BaseExceptionGroup) as caught:
        with subject.owned_console_session(tmp_path):
            raise faults[0]
    assert list(caught.value.exceptions) == faults
    assert events == ["open", ("close", 103.)]


def test_late_console_close_is_not_qualification_success(monkeypatch, tmp_path):
    subject, _, _, state = wired(monkeypatch)
    state["closed_at"] = 104.
    with pytest.raises(TimeoutError):
        with subject.owned_console_session(tmp_path):
            pass
    assert not json.loads((tmp_path / "closed.json").read_text())["completed"]
