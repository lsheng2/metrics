import pytest

from scripts.tests.lifecycle_simulation_support import no_native_process_io


@pytest.mark.parametrize("operation,args", [
    ("start_process", (("python", "never-run.py"),)),
    ("process_command_line", (12345,)),
    ("observe_process_exit", (12345,)),
])
def test_unmodeled_operations_fail_before_raw_io(no_native_process_io, operation, args):
    from scripts.tests.lifecycle_simulation_support import simulation_operations

    operations = simulation_operations()
    with pytest.raises(pytest.fail.Exception, match=f"Unmodeled simulation operation: {operation}"):
        getattr(operations, operation)(*args)


def test_explicit_models_drive_real_engine_without_default_fallback(tmp_path, no_native_process_io):
    from scripts.tests.lifecycle_simulation_support import simulation_operations
    from service_lifecycle_engine import ServiceLifecycleEngine, ServiceSpec

    operations = simulation_operations(
        process_exists=lambda pid: True,
        get_listening_process_ids=lambda host, port: (12345,),
    )
    engine = ServiceLifecycleEngine("simulation", tmp_path, platform_ops=operations)
    engine.write_state({"api": {"pid": 12345, "port": 8100, "lifecycle_state": "ready"}})
    result = engine.diagnose_services((ServiceSpec.from_values("api", [8100], ["python", "api.py"]),))
    assert result[0]["status"] == "identity_unknown"
    assert result[0]["command_matches"] is None
    assert result[0]["listener_pids_by_port"] == {"8100": [12345]}
