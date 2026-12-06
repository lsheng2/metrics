"""Pending host-coordinator oracles; no pipe, ACL, native or lifecycle qualification."""
import base64
import ctypes
from importlib import import_module
import os
import subprocess

import pytest


@pytest.fixture(autouse=True)
def reject_native_io(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Host proposal tests do not authorize native IO")

    class ForbiddenLibraries:
        def __getattr__(self, name):
            return forbidden(name)

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    monkeypatch.setattr(ctypes, "windll", ForbiddenLibraries())
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(import_module("_winapi"), "CreateProcess", forbidden)
    monkeypatch.setattr(os, "kill", forbidden)


class Owner:
    def __init__(self):
        self.close_calls = 0
        self.failure = None

    def close(self, *, deadline):
        assert deadline == 15.0
        self.close_calls += 1
        if self.failure is not None and self.close_calls == 1:
            raise self.failure
        return ()


class Transport:
    def __init__(self):
        self.events = []
        self.held = False
        self.binding = None
        self.publish_failure = None
        self.retire_failure = None

    def acquire_first_instance(self, pipe_name, *, deadline):
        assert deadline == 15.0 and not self.held
        self.events.append("acquire")
        self.held = True

    def publish_binding(self, binding, *, deadline):
        assert self.held and deadline == 15.0
        self.events.append("publish")
        self.binding = binding
        if self.publish_failure is not None:
            raise self.publish_failure

    def accept(self, *, deadline):
        self.events.append("accept")
        raise AssertionError("No connection is admitted by these lifetime witnesses")

    def stop_accepting(self):
        self.events.append("stop_accepting")

    def retire_binding(self, binding, *, deadline):
        assert self.held and deadline == 15.0
        assert binding == self.binding
        self.events.append("retire")
        if self.retire_failure is not None:
            raise self.retire_failure

    def release_first_instance(self):
        assert self.held
        self.events.append("release")
        self.held = False


def make_host(tmp_path):
    from service_lifecycle_engine import ForegroundHostedServiceHost, OwnerNamespace

    owner = Owner()
    transport = Transport()
    host = ForegroundHostedServiceHost(
        namespace=OwnerNamespace("workspace-a", "instance-a", "epoch-a"),
        owner=owner,
        protected_discovery_dir=str(tmp_path),
        transport=transport,
        current_user_sid="S-1-5-21-1-2-3-1001",
        server_instance_id="synthetic-server-instance",
        epoch_secret=base64.urlsafe_b64encode(b"synthetic-owner-host-secret-00001").decode("ascii"),
        clock=lambda: 10.0,
    )
    return host, owner, transport


@pytest.mark.xfail(reason="OWNER-HOST-LIFE-1 pending exact CP1")
def test_host_cannot_accept_before_binding_publication(tmp_path):
    from service_lifecycle_engine import ScopeStateError

    host, owner, transport = make_host(tmp_path)
    with pytest.raises(ScopeStateError):
        host.serve_one(deadline=15.0)
    assert transport.events == []
    binding = host.open(deadline=15.0)
    assert binding == transport.binding
    assert transport.events == ["acquire", "publish"]
    assert transport.held and owner.close_calls == 0


@pytest.mark.xfail(reason="OWNER-HOST-LIFE-2 pending exact CP1")
def test_failed_publication_retires_own_binding_before_release(tmp_path):
    from service_lifecycle_engine import ScopeStateError

    host, owner, transport = make_host(tmp_path)
    failure = RuntimeError("synthetic publication failure")
    transport.publish_failure = failure
    with pytest.raises(RuntimeError) as caught:
        host.open(deadline=15.0)
    assert caught.value is failure
    assert transport.events == ["acquire", "publish", "retire", "release"]
    assert not transport.held and owner.close_calls == 0
    with pytest.raises(ScopeStateError):
        host.serve_one(deadline=15.0)
    assert "accept" not in transport.events


@pytest.mark.xfail(reason="OWNER-HOST-LIFE-2 pending exact CP1")
def test_failed_publication_and_retirement_preserve_exclusivity(tmp_path):
    from service_lifecycle_engine import ScopeStateError

    host, _, transport = make_host(tmp_path)
    publication = RuntimeError("synthetic publication failure")
    retirement = PermissionError("synthetic retirement failure")
    transport.publish_failure = publication
    transport.retire_failure = retirement
    with pytest.raises(BaseExceptionGroup) as caught:
        host.open(deadline=15.0)
    assert caught.value.exceptions == (publication, retirement)
    assert transport.events == ["acquire", "publish", "retire"]
    assert transport.held
    with pytest.raises(ScopeStateError):
        host.serve_one(deadline=15.0)
    assert "accept" not in transport.events


@pytest.mark.xfail(reason="OWNER-HOST-LIFE-3 pending exact CP1")
def test_owner_close_failure_cannot_be_erased_by_successful_retry(tmp_path):
    from service_lifecycle_engine import ScopeStateError

    host, owner, transport = make_host(tmp_path)
    host.open(deadline=15.0)
    failure = RuntimeError("synthetic owner cleanup failure")
    owner.failure = failure
    for _ in range(2):
        with pytest.raises(RuntimeError) as caught:
            host.close(deadline=15.0)
        assert caught.value is failure
    assert owner.close_calls == 1
    assert transport.held
    assert "retire" not in transport.events and "release" not in transport.events
    with pytest.raises(ScopeStateError):
        host.serve_one(deadline=15.0)
    assert "accept" not in transport.events


@pytest.mark.xfail(reason="OWNER-HOST-LIFE-4 pending exact CP1")
def test_retirement_retry_never_recloses_successfully_closed_owner(tmp_path):
    host, owner, transport = make_host(tmp_path)
    host.open(deadline=15.0)
    failure = PermissionError("synthetic retirement failure")
    transport.retire_failure = failure
    with pytest.raises(PermissionError) as caught:
        host.close(deadline=15.0)
    assert caught.value is failure
    assert owner.close_calls == 1 and transport.held
    assert transport.events == ["acquire", "publish", "stop_accepting", "retire"]
    transport.retire_failure = None
    assert host.close(deadline=15.0) == ()
    assert owner.close_calls == 1 and not transport.held
    assert transport.events == [
        "acquire", "publish", "stop_accepting", "retire", "retire", "release",
    ]
