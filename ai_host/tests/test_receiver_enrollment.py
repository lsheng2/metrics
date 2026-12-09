"""Explicit old-store enrollment from genuine preserved prior-owner evidence."""

from dataclasses import asdict, replace
from hashlib import sha256
from io import StringIO
import json
import os
import shutil
import uuid

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
import pytest


def test_receiver_command_syntax_never_echoes_unrecognized_secret_values(tmp_path):
    with pytest.raises(CommandError) as denied:
        call_command(
            'receiver_maintenance', 'enroll',
            '--prior-launch', str(tmp_path / 'launch.json'), '--prior-launch-sha256', 'a' * 64,
            '--prior-stop', str(tmp_path / 'stop.json'), '--prior-stop-sha256', 'b' * 64,
            '--backup-root', str(tmp_path / 'backup'), '--unknown-token', 'DO-NOT-ECHO-THIS',
            stdout=StringIO(),
        )
    assert 'DO-NOT-ECHO-THIS' not in str(denied.value)
    assert json.loads(str(denied.value))['error']['code'] == 'RECEIVER_CONFIG_INVALID'


@pytest.mark.django_db(transaction=True)
def test_prior_receipts_and_backup_bind_enrollment_before_original_profile_drain(tmp_path):
    from ai_host.receiver_enrollment import enroll_receiver_binding, inventory, previous_configuration
    from ai_base_runtime import start_blocking
    from ai_base_runtime.apps import TaskProfile
    from ai_base_runtime.testkit import scripted_model_endpoint
    from ai_host.admission import admit_runtime_candidate
    from ai_host.host import MetricsHost
    from ai_host.package import METRICS_APP
    from ai_host.receiver_binding import ReceiverBindingError, _digest, _identity, guarded_runtime
    from ai_host.settings import build_runtime_settings
    from ai_host.task_runs import RuntimeTaskRunPort, admission_metadata_from_host_config
    from ai_host.tests.test_supplemental_ai_profile_upgrade_proposal import completed
    from ai_host.tests.test_summary_runtime_join import completion
    from project_management.tests.summary_fixtures import SummaryScenario
    from project_management.tests.supplemental_ai_schema_support import baseline_contract

    def save(path, value):
        path.write_text(json.dumps(value, sort_keys=True), encoding='utf-8')
        return sha256(path.read_bytes()).hexdigest()

    scenario = SummaryScenario()
    scenario.setUp()
    scenario.contract = baseline_contract()
    old_attempt = scenario.attempt()
    old = scenario.contract.profile
    historical = replace(METRICS_APP, task_profiles=tuple(
        p for p in METRICS_APP.task_profiles if p.id != old.id
    ) + (TaskProfile(
        id=old.id, version=old.version, instructions=old.instructions,
        input_schema=old.input_schema, output_schema=old.output_schema,
        definition_digest=old.definition_sha256, limits=old.limits,
    ),))
    with scripted_model_endpoint([completion(scenario.output(old_attempt.prepared))]) as endpoint, override_settings(
        METRICS_STATE_DIR=str(tmp_path / 'installation'), METRICS_AI_MODEL_BASE_URL=endpoint.model.base_url,
        METRICS_AI_MODEL_NAME=endpoint.model.name, METRICS_AI_MODEL_API_KEY='scripted-test-key',
        METRICS_AI_MODEL_CA_BUNDLE='', METRICS_BASIC_AUTH_USERS=None,
    ):
        record = admit_runtime_candidate()
        host = MetricsHost()
        host.config.state_dir.mkdir(parents=True)
        receiver, profiles = _identity(host, (historical,))
        launch = {
            'schema_version': 1, 'kind': 'metrics.receiver.prior-launch', 'app_id': 'metrics',
            'launch_id': str(uuid.uuid4()), 'root_sha256': _digest(str(host.config.state_dir.resolve()).casefold()),
            'receiver_sha256': receiver, 'profiles_sha256': profiles, 'runtime_version': record['version'],
            'profiles': [{'id': p.id, 'version': p.version, 'definition_sha256': p.definition_digest}
                         for p in historical.task_profiles],
        }
        launch_path = tmp_path / 'prior-launch.json'
        launch_hash = save(launch_path, launch)  # Recorded before the old owner's actual initialize.
        metadata = admission_metadata_from_host_config(host.config, record['version'])
        with start_blocking(build_runtime_settings(), host, (historical,), start_timeout=20) as prior:
            port = RuntimeTaskRunPort(prior.blocking.task_runs, admission_metadata=metadata)
            old_snapshot, old_result = completed(port, scenario.principal(), old_attempt.request)
        assert prior.stop_result.completed and prior.stop_result.persistent_state_flushed
        before = inventory(host.config.state_dir)
        backup = tmp_path / 'preserved-backup'
        shutil.copytree(host.config.state_dir, backup)
        stop_path = tmp_path / 'prior-stop.json'
        stop_hash = save(stop_path, {
            'schema_version': 1, 'kind': 'metrics.receiver.prior-stop',
            'launch_id': launch['launch_id'], 'launch_sha256': launch_hash,
            'root_sha256': launch['root_sha256'], 'stop_result': asdict(prior.stop_result),
            'inventory': before,
        })
        apps, evidence = previous_configuration(host, launch_path, launch_hash, runtime_version=record['version'])
        with override_settings(METRICS_AI_MODEL_BASE_URL='http://127.0.0.1:19009/v1'):
            with pytest.raises(ReceiverBindingError):
                previous_configuration(MetricsHost(), launch_path, launch_hash, runtime_version=record['version'])
        for fault in ('boolean-only', 'wrong-launch', 'wrong-inventory'):
            altered = json.loads(stop_path.read_text())
            if fault == 'boolean-only':
                altered['stop_result'] = {'completed': True}
            elif fault == 'wrong-launch':
                altered['launch_sha256'] = 'f' * 64
            else:
                altered['inventory'][next(iter(before))]['sha256'] = 'f' * 64
            bad_path = tmp_path / (fault + '.json')
            bad_hash = save(bad_path, altered)
            with pytest.raises(ReceiverBindingError):
                enroll_receiver_binding(host, apps, evidence, launch_hash, bad_path, bad_hash, backup)
        wrong = tmp_path / 'wrong-backup'
        wrong.mkdir()
        with pytest.raises(ReceiverBindingError):
            enroll_receiver_binding(host, apps, evidence, launch_hash, stop_path, stop_hash, wrong)
        linked = tmp_path / 'hardlinked-backup'
        linked.mkdir()
        for relative in before:
            target = linked / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(host.config.state_dir / relative, target)
        with pytest.raises(ReceiverBindingError):
            enroll_receiver_binding(host, apps, evidence, launch_hash, stop_path, stop_hash, linked)
        assert not (host.config.state_dir / 'receiver-binding.json').exists()
        assert inventory(host.config.state_dir) == before and len(endpoint.requests) == 1

        def command(operation, *args):
            output = StringIO()
            call_command('receiver_maintenance', operation, '--prior-launch', str(launch_path),
                         '--prior-launch-sha256', launch_hash, *args, stdout=output)
            value = json.loads(output.getvalue())
            assert value['error'] is None
            return value['result']

        enrolled = command('enroll', '--prior-stop', str(stop_path), '--prior-stop-sha256', stop_hash,
                           '--backup-root', str(backup))
        assert enrolled['state'] == 'active_dirty' and len(endpoint.requests) == 1
        with pytest.raises(ReceiverBindingError) as changed_profile:
            with guarded_runtime(build_runtime_settings(), host, (METRICS_APP,), start_timeout=20):
                pytest.fail('Enrollment alone authorized current profile promotion')
        assert changed_profile.value.code == 'RECEIVER_TRANSITION_REQUIRED'
        drained = command('drain', '--timeout-seconds', '5')
        assert drained['state'] == 'safe_transition'
        with guarded_runtime(build_runtime_settings(), host, (METRICS_APP,), start_timeout=20) as current:
            port = RuntimeTaskRunPort(current.blocking.task_runs, admission_metadata=metadata)
            assert port.lookup(scenario.principal(), old_attempt.request, timeout=2).run_id == old_snapshot.run_id
            assert port.result(scenario.principal(), old_attempt.request, old_snapshot.run_id, timeout=2) == old_result
        assert current.stop_result.completed and current.stop_result.persistent_state_flushed
        assert len(endpoint.requests) == 1 and inventory(backup) == before
        assert sha256(launch_path.read_bytes()).hexdigest() == launch_hash
        assert sha256(stop_path.read_bytes()).hexdigest() == stop_hash
