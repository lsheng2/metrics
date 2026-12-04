"""Exercise native-oracle file transport without launching any workload."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from service_lifecycle_engine.tests import owned_native_payload_proposal as payload
from service_lifecycle_engine.tests import test_owned_native_proposal as witness


@pytest.fixture
def clock(monkeypatch):
    state = SimpleNamespace(now=0.)

    def sleep(seconds):
        state.now += seconds

    timer = SimpleNamespace(monotonic=lambda: state.now, sleep=sleep)
    monkeypatch.setattr(witness, "time", timer)
    monkeypatch.setattr(payload, "time", timer)
    return state


@pytest.mark.parametrize("error", [PermissionError(13, "busy"), FileNotFoundError(2, "moved")])
def test_handshake_retries_unreadable_owned_file_within_original_deadline(
        monkeypatch, tmp_path, clock, error):
    path = tmp_path / "worker-ack"
    path.write_text('{"nonce":"expected","pid":17}', encoding="utf-8")
    original = Path.read_text
    reads = []

    def read(target, *args, **kwargs):
        if target == path:
            reads.append(clock.now)
            if len(reads) == 1:
                raise error
        return original(target, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    assert witness.read(path, .025) == {"nonce": "expected", "pid": 17}
    assert reads == [0., .01]


def test_persistent_denial_expires_with_original_io_cause(monkeypatch, tmp_path, clock):
    path = tmp_path / "worker-ack"
    path.touch()
    denied = PermissionError(13, "busy")

    def read(*args, **kwargs):
        raise denied

    monkeypatch.setattr(Path, "read_text", read)
    with pytest.raises(TimeoutError) as caught:
        witness.read(path, .025)
    assert caught.value.__cause__ is denied
    assert clock.now == .025


def test_handshake_read_finishing_after_deadline_is_not_accepted(monkeypatch, tmp_path, clock):
    path = tmp_path / "worker-ack"
    path.touch()

    def read(*args, **kwargs):
        clock.now = 1.
        return '{"pid":17}'

    monkeypatch.setattr(Path, "read_text", read)
    with pytest.raises(TimeoutError):
        witness.read(path, .025)


@pytest.mark.parametrize("failure", ["malformed-json", "unexpected-io"])
def test_handshake_does_not_retry_invalid_content_or_unexpected_io(
        monkeypatch, tmp_path, clock, failure):
    path = tmp_path / "worker-ack"
    path.write_text("{", encoding="utf-8")
    expected = json.JSONDecodeError
    if failure == "unexpected-io":
        expected = OSError

        def read(*args, **kwargs):
            raise OSError(5, "unexpected IO failure")

        monkeypatch.setattr(Path, "read_text", read)
    with pytest.raises(expected):
        witness.read(path, .025)
    assert clock.now == 0.


def test_challenge_never_publishes_partial_nonce(monkeypatch, tmp_path, clock):
    challenge = tmp_path / "worker-challenge"
    original = Path.write_text
    exposed = []

    def write(path, value, *args, **kwargs):
        if path.name.startswith("worker-challenge"):
            original(path, value[:1], *args, **kwargs)
            exposed.append(challenge.exists())
            result = original(path, value, *args, **kwargs)
            original(tmp_path / "worker-ack", json.dumps({"nonce": value, "pid": 17}),
                     encoding="utf-8")
            return result
        return original(path, value, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", write)
    assert witness.challenge(tmp_path, "worker", .025) == 17
    assert exposed == [False]
    assert len(challenge.read_text(encoding="utf-8")) == 32


def test_payload_waits_for_readable_challenge_before_acknowledging(monkeypatch, tmp_path, clock):
    challenge = tmp_path / "worker-challenge"
    challenge.write_text("expected", encoding="utf-8")
    original = Path.read_text
    reads = []

    def read(path, *args, **kwargs):
        if path == challenge:
            reads.append(clock.now)
            if len(reads) == 1:
                raise PermissionError(13, "busy")
        return original(path, *args, **kwargs)

    def sleep(seconds):
        clock.now += seconds
        if (tmp_path / "worker-ack").exists():
            (tmp_path / "worker-stop").touch()

    monkeypatch.setattr(Path, "read_text", read)
    monkeypatch.setattr(payload, "os", SimpleNamespace(getpid=lambda: 17))
    monkeypatch.setattr(payload.time, "sleep", sleep)
    payload.hold(tmp_path, .05, "worker")
    assert json.loads((tmp_path / "worker-ack").read_text(encoding="utf-8")) == {
        "nonce": "expected", "pid": 17,
    }
