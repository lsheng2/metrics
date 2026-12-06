"""Proposed policy witnesses: real owned primitives, raw kernel boundary only."""
import ctypes
from importlib import import_module
import os
from pathlib import Path
import subprocess

from service_lifecycle_engine.tests.test_control_session import Kernel as ControlKernel


def make_owner(monkeypatch, tmp_path, *, capacity=8, readiness_error=False):
    def forbidden(*args, **kwargs):
        raise AssertionError("Native IO is not authorized by policy proposal tests")

    class ForbiddenLibraries:
        def __getattr__(self, name):
            raise AssertionError(f"Native library lookup forbidden: {name}")

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    monkeypatch.setattr(ctypes, "windll", ForbiddenLibraries())
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(import_module("_winapi"), "CreateProcess", forbidden)
    monkeypatch.setattr(os, "kill", forbidden)
    from service_lifecycle_engine import (
        HostedServiceOwner, LaunchSpec, OwnerNamespace, RegisteredWorkloadPlan, StdioSpec, StopFile,
    )
    native = import_module("service_lifecycle_engine._owned_win32")
    state = import_module("service_lifecycle_engine._control_state")
    clock = [10.0]
    paths = []

    class Kernel(ControlKernel):
        query_error = False
        stop_outcome = "normal"

        def WaitForSingleObject(self, handle, milliseconds):
            if milliseconds and paths and paths[-1].exists():
                self.wait_status = 0
                self.exit_code = 3 if self.stop_outcome == "nonzero" else 0
                self.members = (222,) if self.stop_outcome == "remaining-member" else ()
            return super().WaitForSingleObject(handle, milliseconds)

        def TerminateJobObject(self, handle, code):
            result = super().TerminateJobObject(handle, code)
            if result:
                self.wait_status, self.exit_code, self.members = 0, 1, ()
            return result

    kernel = Kernel(native)
    kernel.wait_status = 258
    monkeypatch.setattr(native, "_kernel", lambda: kernel)
    monkeypatch.setattr(state, "active", None)
    monkeypatch.setattr(state, "attempted", False)
    for name in ("_ownership", "_windows_job", "_windows_job_snapshot"):
        monkeypatch.setattr(import_module("service_lifecycle_engine." + name),
                            "_monotonic", lambda: clock[0])
    query = import_module("service_lifecycle_engine._windows_job_snapshot")

    def page(handle, size):
        kernel.events.append(("query-page", handle, size))
        if kernel.query_error:
            raise PermissionError("synthetic denied observation")
        return len(kernel.members), len(kernel.members), kernel.members

    def active_count(handle):
        kernel.events.append(("query-active", handle))
        return len(kernel.members)

    monkeypatch.setattr(query, "_query_page", page)
    monkeypatch.setattr(query, "_query_active_count", active_count)

    def build(generation_id):
        directory = tmp_path / generation_id
        directory.mkdir()
        path = directory / "stop"
        paths.append(path)
        return LaunchSpec(("worker",), Path("C:\\owned"), (), StdioSpec(),
                          stop=StopFile(path))

    def ready(root, deadline):
        if readiness_error:
            raise RuntimeError("synthetic readiness failure")
        assert root.poll().state == "running"
        return True

    namespace = OwnerNamespace("workspace-a", "instance-a", "epoch-a")
    plan = RegisteredWorkloadPlan("a" * 64, build, ready,
                                 {"start": 30.0, "status": 1.0, "stop": 15.0})
    owner = HostedServiceOwner(namespace, "synthetic-principal", {"api": plan},
                               capacity, lambda: clock[0], 5.0)
    return owner, kernel, clock, paths


def request(sequence, operation="start", generation_id=None, **changes):
    return {
        "schema_version": 1, "workspace_key": "workspace-a",
        "instance_key": "instance-a", "epoch_id": "epoch-a",
        "sequence": sequence, "operation": operation, "service_name": "api",
        "plan_digest": "a" * 64, "generation_id": generation_id,
        "deadline": 11.0, **changes,
    }


def dispatch(owner, payload, principal="synthetic-principal"):
    return owner.dispatch(payload, peer_principal=principal)


def close_owner(owner, kernel):
    kernel.query_error = False
    kernel.stop_outcome = "normal"
    kernel.failure = None
    kernel.wait_status, kernel.exit_code, kernel.members = 0, 0, ()
    owner.close(deadline=15.0)
