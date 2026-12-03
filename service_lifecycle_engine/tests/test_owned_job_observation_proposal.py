"""Pending deterministic Job-query contract; no native workload is launched."""
from importlib import import_module
import pytest


pending = pytest.mark.xfail(reason='OWN-02/12 complete Job observation is not implemented')


def wire_query(monkeypatch, pages, active_counts, *, page_elapsed=0, accounting_elapsed=0):
    subject = import_module('service_lifecycle_engine._windows_job_snapshot')
    token = object()
    calls = []
    clock = [10.0]
    attempts = []

    def query_page(handle, capacity):
        assert handle is token
        assert len(attempts) < 3, 'An unstable Job query exceeded its three-attempt budget'
        assert type(capacity) is int and capacity > 0
        attempts.append(capacity)
        calls.append(('members', capacity))
        clock[0] += page_elapsed
        page = pages[min(len(attempts) - 1, len(pages) - 1)]
        if isinstance(page, Exception):
            raise page
        return page

    def query_active_count(handle):
        assert handle is token
        calls.append(('accounting', None))
        clock[0] += accounting_elapsed
        value = active_counts[min(len(attempts) - 1, len(active_counts) - 1)]
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(subject, '_query_page', query_page)
    monkeypatch.setattr(subject, '_query_active_count', query_active_count)
    monkeypatch.setattr(subject, '_monotonic', lambda: clock[0])

    def observe(*, role='workload', self_pid=None, deadline=None):
        return subject.read_job_snapshot(
            token, role=role, self_pid=self_pid,
            deadline=20.0 if deadline is None else deadline,
        )

    return observe, calls


@pending
@pytest.mark.parametrize('page,active', [
    ((0, 0, ()), 0),
    ((2, 2, (101, 102)), 2),
])
def test_complete_workload_observation_preserves_members(monkeypatch, page, active):
    observe, _ = wire_query(monkeypatch, [page], [active])
    result = observe()
    assert result.state == ('complete-empty' if active == 0 else 'complete-nonempty')
    assert result.complete is True
    assert result.member_pids == page[2]
    assert result.errors == ()


@pending
def test_query_denial_is_unknown_not_empty(monkeypatch):
    observe, _ = wire_query(monkeypatch, [PermissionError('synthetic-owned-query')], [0])
    result = observe()
    assert result.state == 'unknown'
    assert result.complete is False
    assert result.errors


@pending
@pytest.mark.parametrize('page,active', [
    ((1, 0, ()), 1),
    ((0, 0, ()), 1),
    ((1, 1, (101,)), 0),
    ((2, 2, (101,)), 2),
    ((2, 2, (101, 101)), 2),
])
def test_partial_inconsistent_or_duplicate_members_never_mean_empty(monkeypatch, page, active):
    observe, calls = wire_query(monkeypatch, [page], [active])
    result = observe()
    assert result.state == 'unknown'
    assert result.complete is False
    assert result.errors
    assert 1 <= sum(kind == 'members' for kind, _ in calls) <= 3


@pending
def test_growing_buffer_can_complete_within_three_attempts(monkeypatch):
    observe, calls = wire_query(
        monkeypatch, [BufferError('more-data'), BufferError('more-data'), (3, 3, (101, 102, 103))],
        [2, 3, 3],
    )
    result = observe()
    assert result.state == 'complete-nonempty'
    assert result.complete is True
    assert result.member_pids == (101, 102, 103)
    assert result.errors == ()
    capacities = [value for kind, value in calls if kind == 'members']
    assert len(capacities) == 3
    assert capacities[0] < capacities[1] < capacities[2]


@pending
def test_perpetually_growing_query_stops_without_false_completeness(monkeypatch):
    observe, calls = wire_query(
        monkeypatch, [BufferError('more-data')], [0],
    )
    result = observe()
    assert result.state == 'unknown'
    assert result.complete is False
    assert result.errors
    assert sum(kind == 'members' for kind, _ in calls) == 3


@pending
def test_expired_observation_does_not_start_a_native_query(monkeypatch):
    observe, calls = wire_query(monkeypatch, [(0, 0, ())], [0])
    result = observe(deadline=9.0)
    assert result.state == 'unknown'
    assert result.complete is False
    assert result.errors
    assert calls == []


@pending
def test_accounting_denial_is_unknown_even_after_a_complete_empty_page(monkeypatch):
    observe, _ = wire_query(monkeypatch, [(0, 0, ())], [PermissionError('accounting-denied')])
    result = observe()
    assert result.state == 'unknown'
    assert result.complete is False
    assert result.errors


@pending
def test_count_mismatch_retries_the_entire_observation(monkeypatch):
    observe, calls = wire_query(
        monkeypatch, [(0, 0, ()), (1, 1, (102,))], [1, 1],
    )
    result = observe()
    assert result.state == 'complete-nonempty'
    assert result.member_pids == (102,)
    assert result.complete is True
    assert result.errors == ()
    assert [kind for kind, _ in calls] == ['members', 'accounting', 'members', 'accounting']


@pending
@pytest.mark.parametrize('page_elapsed,accounting_elapsed,expected_calls', [
    (10, 0, ['members']),
    (0, 10, ['members', 'accounting']),
])
def test_deadline_expiry_during_query_cannot_produce_complete_empty(
    monkeypatch, page_elapsed, accounting_elapsed, expected_calls,
):
    observe, calls = wire_query(
        monkeypatch, [(0, 0, ())], [0],
        page_elapsed=page_elapsed, accounting_elapsed=accounting_elapsed,
    )
    result = observe()
    assert result.state == 'unknown'
    assert result.complete is False
    assert result.errors
    assert [kind for kind, _ in calls] == expected_calls


@pending
def test_host_self_is_preserved_in_audit_but_not_reported_as_a_child(monkeypatch):
    observe, _ = wire_query(monkeypatch, [(1, 1, (101,))], [1])
    result = observe(role='host', self_pid=101)
    assert result.state == 'complete-empty'
    assert result.complete is True
    assert result.member_pids == (101,)
    assert result.errors == ()


@pending
@pytest.mark.parametrize('page,active', [((0, 0, ()), 0), ((1, 1, (102,)), 1)])
def test_missing_live_self_invalidates_host_membership(monkeypatch, page, active):
    observe, _ = wire_query(monkeypatch, [page], [active])
    result = observe(role='host', self_pid=101)
    assert result.state == 'unknown'
    assert result.complete is False
    assert result.errors


@pending
def test_host_descendant_prevents_empty_verdict(monkeypatch):
    observe, _ = wire_query(monkeypatch, [(2, 2, (101, 102))], [2])
    result = observe(role='host', self_pid=101)
    assert result.state == 'complete-nonempty'
    assert result.complete is True
    assert result.member_pids == (101, 102)
    assert result.errors == ()
