"""Test-only probe safety guards, not ownership acceptance or native execution."""
from types import SimpleNamespace

import pytest

from service_lifecycle_engine.tests.test_owned_native_proposal import cleanup


@pytest.mark.parametrize("failure", ["exception", "incomplete"])
def test_probe_releases_its_owned_boundary_even_when_abort_fails(failure):
    closed = []
    native_error = OSError("synthetic-owned-abort-failure")

    def abort(reason, *, deadline):
        assert reason == "test-finally" and deadline == 25
        if failure == "exception":
            raise native_error
        return SimpleNamespace(cleanup_complete=False)

    scope = SimpleNamespace(abort=abort, close=lambda: closed.append(True))
    expected_error = OSError if failure == "exception" else AssertionError
    with pytest.raises(expected_error) as raised:
        cleanup(scope, 25)
    assert closed == [True]
    if failure == "exception":
        assert raised.value is native_error
