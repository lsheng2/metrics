"""A missing or replaced command cannot certify producer shutdown."""
import pytest

from ai_host import _producer_fence as subject


@pytest.fixture
def registry(monkeypatch):
    monkeypatch.setattr(subject, "_active_fence", None, raising=False)
    monkeypatch.setattr(subject, "_deadline_reader", None, raising=False)
    return subject


def test_missing_command_and_budget_are_not_admitted(registry):
    with pytest.raises(RuntimeError):
        registry.current_fence()
    with pytest.raises(RuntimeError):
        registry.current_exit_deadline()
    with pytest.raises(RuntimeError):
        registry.bind_exit_deadline(lambda: 20.0)


def test_second_command_cannot_replace_pending_producers(registry):
    original = registry.begin_command()
    original.begin("runtime")
    with pytest.raises(RuntimeError):
        registry.begin_command()
    assert registry.current_fence() is original
    assert original.snapshot().pending == ("runtime",)


def test_bound_budget_is_read_live_and_cannot_be_replaced(registry):
    registry.begin_command()
    deadline = [20.0]
    registry.bind_exit_deadline(lambda: deadline[0])
    assert registry.current_exit_deadline() == 20.0
    deadline[0] = 12.0
    assert registry.current_exit_deadline() == 12.0
    with pytest.raises(RuntimeError):
        registry.bind_exit_deadline(lambda: 100.0)
    assert registry.current_exit_deadline() == 12.0


@pytest.mark.parametrize("invalid", [True, "20", float("inf"), float("nan")])
def test_unusable_budget_does_not_get_a_new_deadline(registry, invalid):
    registry.begin_command()
    registry.bind_exit_deadline(lambda: invalid)
    with pytest.raises(ValueError):
        registry.current_exit_deadline()


def test_expired_budget_is_preserved_not_extended(registry):
    registry.begin_command()
    registry.bind_exit_deadline(lambda: -1.0)
    assert registry.current_exit_deadline() == -1.0
