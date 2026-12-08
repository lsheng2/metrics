"""Pending implementation qualification, not a new business acceptance feature."""

from dataclasses import replace
import threading
import time

from django.test import override_settings
import pytest

from project_management.app.api.ai_profiles import load_task_contract
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.supplemental_ai_schema_support import baseline_contract


def completed(port, principal, request):
    snapshot = port.start(principal, request, timeout=5)
    deadline = time.monotonic() + 20
    while snapshot.status in {'queued', 'running'}:
        assert time.monotonic() < deadline
        time.sleep(0.01)
        snapshot = port.get(principal, request, snapshot.run_id, timeout=2)
    assert snapshot.status == 'succeeded'
    return snapshot, port.result(principal, request, snapshot.run_id, timeout=2)


def drain(handle):
    operations = handle.blocking.operations
    operations.pause_admission(timeout=2)
    deadline = time.monotonic() + 5
    while True:
        inventory = operations.outstanding_work(timeout=2)
        if not (inventory.task_run_ids or inventory.chat_run_ids or inventory.exposed_run_ids
                or inventory.admissions_in_flight or inventory.pending_cleanup):
            return
        assert time.monotonic() < deadline
        time.sleep(0.01)


@pytest.mark.django_db(transaction=True)
@pytest.mark.xfail(reason='INPUT-G profile-upgrade installed-host qualification pending', strict=False)
def test_same_store_upgrade_dispatches_default_v4_and_observes_original_v3(tmp_path):
    current = load_task_contract('metrics.project_summary')
    assert current.profile_ref == 'metrics.project_summary@4'  # Before any runtime/endpoint.
    from ai_base_runtime import start_blocking
    from ai_base_runtime.apps import TaskProfile
    from ai_base_runtime.testkit import scripted_model_endpoint
    from ai_host.admission import admit_runtime_candidate
    from ai_host.host import MetricsHost
    from ai_host.package import METRICS_APP
    from ai_host.settings import build_runtime_settings
    from ai_host.task_runs import RuntimeTaskRunPort, admission_metadata_from_host_config
    from ai_host.tests.output_schema_wire import assert_output_schema_delivered
    from ai_host.tests.test_summary_runtime_join import completion
    from project_management.app.domain.task_runs import TaskRunError

    record = admit_runtime_candidate()
    declared = [p for p in METRICS_APP.task_profiles if p.id == current.profile.id]
    assert len(declared) == 1
    assert (declared[0].version, declared[0].definition_digest) == ('4', current.definition_hash)
    scenario = SummaryScenario()
    scenario.setUp()
    new_attempt = scenario.attempt()
    scenario.contract = baseline_contract()
    old_attempt = scenario.attempt()
    old = scenario.contract.profile
    historical_package = replace(
        METRICS_APP, task_profiles=tuple(p for p in METRICS_APP.task_profiles if p.id != old.id) + (
            TaskProfile(id=old.id, version=old.version, instructions=old.instructions,
                        input_schema=old.input_schema, output_schema=old.output_schema,
                        definition_digest=old.definition_sha256, limits=old.limits),
        ),
    )
    threads = {t.ident for t in threading.enumerate()}
    # Only the model endpoint is scripted; current App/default host/installed store are real.
    with scripted_model_endpoint([
        completion(scenario.output(old_attempt.prepared)),
        completion(scenario.output(new_attempt.prepared)),
    ]) as endpoint, override_settings(
        METRICS_STATE_DIR=str(tmp_path), METRICS_AI_MODEL_BASE_URL=endpoint.model.base_url,
        METRICS_AI_MODEL_NAME=endpoint.model.name,
        METRICS_AI_MODEL_API_KEY=endpoint.model.api_key.get_secret_value(),
        METRICS_AI_MODEL_CA_BUNDLE='', METRICS_BASIC_AUTH_USERS=None,
    ):
        host = MetricsHost()
        host.config.state_dir.mkdir(parents=True, exist_ok=True)
        metadata = admission_metadata_from_host_config(host.config, record['version'])
        with start_blocking(build_runtime_settings(), host, (historical_package,),
                            start_timeout=20) as before:
            port = RuntimeTaskRunPort(before.blocking.task_runs, admission_metadata=metadata)
            previous, previous_result = completed(port, scenario.principal(), old_attempt.request)
            scenario.contract.validate_result(old_attempt.prepared, old_attempt.request, previous, previous_result)
            drain(before)
        assert before.stop_result.completed and before.stop_result.persistent_state_flushed
        assert not before.stop_result.unclosed_resources
        # Same state path/App ID. No SQL edits, deletion, rebinding or retry key.
        with start_blocking(build_runtime_settings(), MetricsHost(), (METRICS_APP,),
                            start_timeout=20) as after:
            port = RuntimeTaskRunPort(after.blocking.task_runs, admission_metadata=metadata)
            replay = port.lookup(scenario.principal(), old_attempt.request, timeout=2)
            assert replay.run_id == previous.run_id
            assert port.result(scenario.principal(), old_attempt.request, replay.run_id,
                               timeout=2) == previous_result
            assert len(endpoint.requests) == 1
            # A changed profile cannot replace the old key. This is not retried.
            with pytest.raises(TaskRunError) as conflict:
                port.start(scenario.principal(), replace(
                    new_attempt.request, client_run_key=old_attempt.request.client_run_key,
                ), timeout=2)
            assert conflict.value.runtime_code == 'idempotency_conflict'
            selected, result = completed(port, scenario.principal(), new_attempt.request)
            current.validate_result(new_attempt.prepared, new_attempt.request, selected, result)
            assert selected.profile_version == '4' and len(endpoint.requests) == 2
            assert_output_schema_delivered(endpoint.requests[1], current.profile.output_schema)
            drain(after)
        assert after.stop_result.completed and after.stop_result.persistent_state_flushed
        assert not after.stop_result.unclosed_resources
    assert not [t.name for t in threading.enumerate() if t.ident not in threads]
