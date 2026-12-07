from __future__ import annotations
from scripts.tests.lifecycle_simulation_support import simulation_operations

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from service_lifecycle_engine import LifecycleState, PlatformOperationSet, ServiceExitedBeforeReadyError, ServiceLifecycleEngine, ServiceSpec, is_port_available, process_exists
from service_lifecycle_engine.platform_ops import creation_flags


def test_resolve_port_skips_occupied_port(tmp_path):
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, state_directory=tmp_path / "state")
    occupied = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    occupied.bind(("127.0.0.1", 0))
    occupied.listen(1)
    occupied_port = occupied.getsockname()[1]
    free_port = find_free_port()

    try:
        spec = ServiceSpec.from_values("web", [occupied_port, free_port], [sys.executable, "--version"])
        assert lifecycle.resolve_port(spec) == free_port
    finally:
        occupied.close()


def test_resolve_plan_does_not_assign_same_available_port_twice(tmp_path):
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, state_directory=tmp_path / "state")
    shared_port = find_free_port()
    fallback_port = find_free_port()
    api_spec = ServiceSpec.from_values("api", [shared_port], [sys.executable, "--version"])
    ui_spec = ServiceSpec.from_values("ui", [shared_port, fallback_port], [sys.executable, "--version"])

    assert lifecycle.resolve_plan((api_spec, ui_spec)) == {"api": shared_port, "ui": fallback_port}


def test_waitReadyShouldAcceptHealthyEndpointWhenLauncherExitsCleanly(tmp_path):
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, state_directory=tmp_path / "state")
    port = find_free_port()
    server = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
        cwd=tmp_path,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creation_flags(),
    )

    class HandedOffProcess:
        def poll(self):
            return 0

    try:
        wait_until_listening(port)
        spec = http_server_spec(tmp_path, [port])
        lifecycle.wait_ready(spec, port, HandedOffProcess())
    finally:
        stop_process(server)


def test_stop_process_uses_creator_handle_without_pid_command(tmp_path, monkeypatch):
    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        cwd=tmp_path, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=creation_flags(),
    )

    def forbid_command(*args, **kwargs):
        raise AssertionError("PID command dispatch is forbidden for retained child cleanup")

    monkeypatch.setattr(subprocess, "run", forbid_command)
    try:
        stop_process(process)
        assert process.poll() is not None
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)


def test_waitReadyShouldRejectHealthyEndpointWhenStartedProcessFails(tmp_path):
    probes = []
    lifecycle = ServiceLifecycleEngine(
        "test-project",
        tmp_path,
        state_directory=tmp_path / "state",
        platform_ops=simulation_operations(http_status_ok=lambda url: probes.append(url) or True),
    )

    class FailedProcess:
        def poll(self):
            return 1

    spec = ServiceSpec.from_values("web", [8100], [sys.executable, "-m", "http.server", "{port}"], health_url="http://{host}:{port}/", startup_timeout_seconds=5.0)

    try:
        lifecycle.wait_ready(spec, 8100, FailedProcess())
    except ServiceExitedBeforeReadyError as error:
        assert error.exit_code == 1
    else:
        raise AssertionError("a failed process must not be ready because another listener answers its port")
    assert probes == []


def test_waitReadyShouldRejectTransientHealthWhenWrapperExits(tmp_path):
    health_results = iter((True, False, False))
    lifecycle = ServiceLifecycleEngine(
        "test-project",
        tmp_path,
        state_directory=tmp_path / "state",
        platform_ops=simulation_operations(http_status_ok=lambda url: next(health_results, False)),
    )

    class HandedOffProcess:
        def poll(self):
            return 0

    spec = ServiceSpec.from_values(
        "web",
        [8100],
        [sys.executable, "-m", "http.server", "{port}"],
        health_url="http://{host}:{port}/",
        startup_timeout_seconds=0.5,
    )

    try:
        lifecycle.wait_ready(spec, 8100, HandedOffProcess())
    except ServiceExitedBeforeReadyError as error:
        assert error.exit_code == 0
    else:
        raise AssertionError("transient health response should not mark service ready")


def test_start_and_stop_service_writes_termination_ledger(tmp_path):
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, state_directory=tmp_path / "state")
    port = find_free_port()
    state = lifecycle.start_service(http_server_spec(tmp_path, [port]), port=port)

    result = lifecycle.stop_service("web", graceful_timeout_seconds=0.1)

    assert result.stopped
    assert not process_exists(state.pid)
    ledger_record = json.loads(lifecycle.termination_ledger.read_text(encoding="utf-8").splitlines()[-1])
    assert ledger_record["service"] == "web"
    assert ledger_record["port"] == port


def test_stop_all_recovers_from_pid_file_when_state_is_missing(tmp_path):
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, state_directory=tmp_path / "state")
    port = find_free_port()
    state = lifecycle.start_service(http_server_spec(tmp_path, [port]), port=port)
    lifecycle.state_file.unlink()

    results = lifecycle.stop_all(graceful_timeout_seconds=0.1)

    assert any(result.pid == state.pid and result.stopped for result in results)
    assert not process_exists(state.pid)


def test_start_service_writes_launch_authority_with_identity_probe(tmp_path):
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, instance_name="instance-a", state_directory=tmp_path / "state")
    port = find_free_port()

    state = lifecycle.start_service(http_server_spec(tmp_path, [port], listener_identity_url="http://{host}:{port}/"), port=port)
    try:
        authority = json.loads(Path(state.launch_authority_file).read_text(encoding="utf-8"))
        assert authority["service"] == "web"
        assert authority["listener_identity_probe"]["reachable"] is True
        assert str(port) in authority["command"]
        assert "{port}" not in authority["command"]
        assert state.listener_identity_fingerprint
    finally:
        lifecycle.stop_service("web", graceful_timeout_seconds=0.1)


def test_start_service_emits_aborted_event_when_process_exits_before_readiness(tmp_path):
    events = []
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, state_directory=tmp_path / "state", event_handler=events.append)
    port = find_free_port()
    spec = ServiceSpec.from_values(
        name="web",
        preferred_ports=[port],
        command=[sys.executable, "-c", "raise SystemExit(3)"],
        health_url="http://{host}:{port}/",
        startup_timeout_seconds=5.0,
    )

    try:
        lifecycle.start_service(spec, port=port)
    except ServiceExitedBeforeReadyError as error:
        assert error.exit_code == 3
    else:
        raise AssertionError("start_service should fail when child exits before readiness")

    assert [(event.service_name, event.state, event.reason) for event in events] == [
        ("web", LifecycleState.ABORTED, "failed:ServiceExitedBeforeReadyError"),
    ]
    assert events[0].provenance.wrapper_pid is not None
    ledger_record = json.loads(lifecycle.termination_ledger.read_text(encoding="utf-8").splitlines()[-1])
    assert ledger_record["reason"].startswith("startup_aborted:")
    assert ledger_record["provenance"]["wrapper_pid"] == events[0].provenance.wrapper_pid


def test_prepare_startup_does_not_force_stop_unowned_ports_by_default(tmp_path):
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, state_directory=tmp_path / "state")
    port = find_free_port()
    process = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
        cwd=tmp_path,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creation_flags(),
    )
    try:
        wait_until_listening(port)
        spec = ServiceSpec.from_values("web", [port], [])
        results = lifecycle.prepare_startup((spec,), graceful_timeout_seconds=0.1, port_process_resolver=lambda host, candidate: [process.pid])
        assert results == []
        assert process_exists(process.pid)
    finally:
        stop_process(process)


def test_prepare_startup_force_stops_unowned_ports_when_requested(tmp_path):
    lifecycle = ServiceLifecycleEngine("test-project", tmp_path, state_directory=tmp_path / "state")
    port = find_free_port()
    process = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
        cwd=tmp_path,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creation_flags(),
    )
    try:
        wait_until_listening(port)
        spec = ServiceSpec.from_values("web", [port], [])
        results = lifecycle.prepare_startup((spec,), graceful_timeout_seconds=0.1, force_by_port=True, port_process_resolver=lambda host, candidate: [process.pid])
        assert len(results) == 1
        assert results[0].stopped
        assert results[0].force_requested
        assert not process_exists(process.pid)
    finally:
        stop_process(process)


def http_server_spec(tmp_path: Path, ports: list[int], listener_identity_url: str | None = None) -> ServiceSpec:
    return ServiceSpec.from_values(
        name="web",
        preferred_ports=ports,
        command=[sys.executable, "-m", "http.server", "{port}", "--bind", "{host}"],
        cwd=tmp_path,
        health_url="http://{host}:{port}/",
        listener_identity_url=listener_identity_url,
        startup_timeout_seconds=10.0,
    )


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until_listening(port: int) -> None:
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        if not is_port_available("127.0.0.1", port):
            return
        time.sleep(0.05)
    raise AssertionError(f"port did not start listening: {port}")


def stop_process(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is None:
        process.kill()
    process.wait(timeout=5)
