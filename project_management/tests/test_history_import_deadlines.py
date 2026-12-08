from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.api import ProjectError
from project_management.app.api import history_import as api
from project_management.models import ProjectHistoryImportCommand
from project_management.storage.objects import ObjectStore
from project_management.tests.history_import_proposal_support import (
    target, prepare, service, preview, apply, unchanged,
)


pytestmark = pytest.mark.django_db


class ClockType(type):
    def __instancecheck__(cls, value):
        return isinstance(value, datetime)


class Clock(datetime, metaclass=ClockType):
    value = None

    @classmethod
    def now(cls, tz=None):
        return cls.value


def install_clock(monkeypatch, instant):
    from project_management.history_import import service as owner_module, source_io
    Clock.value = instant
    monkeypatch.setattr(owner_module, 'datetime', Clock)
    monkeypatch.setattr(source_io, 'datetime', Clock)


def repository(s):
    return s.pipeline_value.archive.repository_factory.open(
        s.pipeline_value.archive.config, s.project, s.stage, s.actor.subject)


def test_racing_acceptance_keeps_first_deadline_before_any_publication(target, monkeypatch):
    """Two request observations before acceptance must still share the first budget."""
    s = prepare(target)
    owner = service(api, s)
    plan = preview(api, s, owner)
    head = repository(s).head()
    accepted = owner.repository.accept
    original_deadlines = []

    def competing_accept(actor, plan, key, command_hash, import_id, now, deadline):
        # Inject the first writer at the real ORM admission SPI, after this
        # caller inspected the source but before its stale acceptance arrives.
        original_deadline = datetime.now(UTC) + timedelta(seconds=1)
        first = accepted(actor, plan, key, command_hash, import_id, now, original_deadline)
        original_deadlines.append(first.deadline_at)
        install_clock(monkeypatch, original_deadline + timedelta(seconds=1))
        return accepted(actor, plan, key, command_hash, import_id, now, deadline)

    monkeypatch.setattr(owner.repository, 'accept', competing_accept)
    with pytest.raises(ProjectError, match='IMPORT_LIMIT'):
        apply(s, owner, plan, request_id='racing-original-key')
    row = ProjectHistoryImportCommand.objects.get(request_id='racing-original-key')
    assert row.deadline_at == original_deadlines[0] and row.commit_id is None
    assert repository(s).head() == head
    assert owner.list(s.actor, s.project.id, s.stage.id).items == ()
    unchanged(s)


def test_expiry_retry_and_mid_copy_deadline_never_renew_budget(target, monkeypatch):
    s = prepare(target)
    owner = service(api, s)
    instant = datetime.now(UTC)
    install_clock(monkeypatch, instant - timedelta(seconds=590))
    plan = preview(api, s, owner)
    head = repository(s).head()
    Clock.value = instant + timedelta(seconds=11)
    with pytest.raises(ProjectError, match='IMPORT_PLAN_EXPIRED'):
        apply(s, owner, plan, request_id='never-accepted')
    assert not ProjectHistoryImportCommand.objects.exists()
    Clock.value = instant
    original_put = ObjectStore.put
    deadline = instant + timedelta(seconds=120)
    with monkeypatch.context() as patch:
        def exhaust_during_copy(store, *args, **kwargs):
            reference = original_put(store, *args, **kwargs)
            Clock.value = deadline
            return reference
        patch.setattr(ObjectStore, 'put', exhaust_during_copy)
        with pytest.raises(ProjectError, match='IMPORT_LIMIT'):
            owner.apply(s.actor, s.project.id, s.stage.id, plan.plan_id,
                        expected_plan_hash=plan.plan_hash, request_id='original-key', deadline_at=deadline)
    row = ProjectHistoryImportCommand.objects.get(request_id='original-key')
    assert row.deadline_at == deadline and row.accepted_at == instant
    assert repository(s).head() == head
    with pytest.raises(ProjectError, match='IMPORT_LIMIT'):
        owner.apply(s.actor, s.project.id, s.stage.id, plan.plan_id,
                    expected_plan_hash=plan.plan_hash, request_id='original-key',
                    deadline_at=Clock.value + timedelta(seconds=120))
    row.refresh_from_db()
    assert row.deadline_at == deadline and row.commit_id is None
    assert repository(s).head() == head
    unchanged(s)


def test_committed_offline_replay_after_expiry_keeps_original_receipt_and_budget(target, monkeypatch):
    from project_management.tests.history_import_proposal_support import authoritative
    from project_management.tests.history_import_source_support import tree

    s = prepare(target)
    owner = service(api, s)
    plan = preview(api, s, owner)
    receipt = apply(s, owner, plan, request_id='committed-original')
    row = ProjectHistoryImportCommand.objects.get(request_id='committed-original')
    original = row.accepted_at, row.deadline_at, row.commit_id
    s.donor.root.rename(s.donor.root.with_name('offline-original'))
    before = tree(s.archive_root)
    install_clock(monkeypatch, datetime.fromisoformat(plan.expires_at) + timedelta(days=1))
    fresh = service(api, s, with_source=False)
    replay = fresh.apply(
        s.actor, s.project.id, s.stage.id, plan.plan_id,
        expected_plan_hash=plan.plan_hash, request_id='committed-original',
        deadline_at=Clock.value + timedelta(seconds=120),
    )
    assert replay == receipt
    row.refresh_from_db()
    assert (row.accepted_at, row.deadline_at, row.commit_id) == original
    assert tree(s.archive_root) == before and repository(s).head() == receipt.commit_id
    assert authoritative(s) == s.before and s.transport.requests == s.provider_before
